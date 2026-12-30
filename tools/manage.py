"""Instalación XDG por usuario. Instalación nativa mediante KPackage."""
import os
from pathlib import Path
import shutil
import sys
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
APP = DATA / "hi-storage-monitor"
WIDGET = DATA / "plasma/plasmoids/es.huelvainformatica.storagemonitor"
SERVICE = DATA / "dbus-1/services/es.huelvainformatica.StorageMonitor.service"
MARK = ".hi-storage-managed"


def install(native=False):
    for target in (APP, WIDGET):
        if target.is_symlink() or (target.exists() and not (target / MARK).is_file()):
            raise SystemExit("Destino ajeno al instalador")
    if SERVICE.is_symlink() or (SERVICE.exists() and not (APP / MARK).is_file()):
        raise SystemExit("Servicio preexistente sin gestionar")
    if native:
        subprocess.run(["kpackagetool6", "-t", "Plasma/Applet",
                        "-u" if WIDGET.exists() else "-i", str(ROOT / "plasmoid")],
                       check=True)
        (WIDGET / MARK).touch()
    for target, source in ((APP, "hi_storage"), (WIDGET, "plasmoid")):
        if native and target == WIDGET:
            continue
        if target.exists() and not (target / MARK).is_file():
            raise SystemExit("Destino ajeno al instalador")
        target.mkdir(parents=True, exist_ok=True)
        (target / MARK).touch()
        shutil.copytree(ROOT / source, target / source if target == APP else target,
                        dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "README.md"))
    SERVICE.parent.mkdir(parents=True, exist_ok=True)
    launcher = APP / "run.py"
    launcher.write_text("from hi_storage.service import main\nmain()\n")
    SERVICE.write_text('[D-BUS Service]\nName=es.huelvainformatica.StorageMonitor\n'
                       f'Exec=/usr/bin/python -B "{launcher}"\n')


def refresh_services():
    if os.environ.get("DBUS_SESSION_BUS_ADDRESS") and shutil.which("busctl"):
        subprocess.run(["busctl", "--user", "call", "org.freedesktop.DBus",
                        "/org/freedesktop/DBus", "org.freedesktop.DBus", "ReloadConfig"],
                       check=False)


def uninstall(purge):
    if purge:
        sys.path.insert(0, str(ROOT))
        from hi_storage.accounts import Catalog
        from hi_storage.settings import config_path
        if Catalog().read():
            raise SystemExit("Elimina primero las conexiones desde Almacenamientos para limpiar KWallet.")
    if (APP / MARK).is_file():
        SERVICE.unlink(missing_ok=True)
    for target in (APP, WIDGET):
        if (target / MARK).is_file():
            shutil.rmtree(target)
    if purge:
        config_path().unlink(missing_ok=True)
        Catalog().path.unlink(missing_ok=True)
        Catalog().path.with_suffix(".lock").unlink(missing_ok=True)


if __name__ == "__main__":
    if sys.argv[1:] in (["install"], ["update"], ["update", "--native"], ["install", "--native"]):
        install("--native" in sys.argv)
        if "--native" in sys.argv:
            refresh_services()
    elif sys.argv[1:] in (["uninstall"], ["uninstall", "--purge"]):
        uninstall("--purge" in sys.argv)
    else:
        sys.exit("manage.py install [--native] | update [--native] | uninstall [--purge]")
