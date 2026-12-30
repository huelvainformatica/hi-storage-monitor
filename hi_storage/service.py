"""Motor de sesión. El bucle GLib solo procesa mensajes y coordina las lecturas."""
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from .history import History
from . import __version__
import subprocess
import sys
from pathlib import Path
import time
from datetime import datetime, timezone

from gi.repository import Gio, GLib

from .model import Monitor
from .providers.hardware import Hardware
from .settings import Settings
from .remote import Remotes

NAME = "es.huelvainformatica.StorageMonitor"
PATH = "/es/huelvainformatica/StorageMonitor"
PROPS = "org.freedesktop.DBus.Properties"
XML = f"""<node><interface name="{NAME}">
<method name="GetSnapshot"><arg type="s" direction="out"/></method>
<method name="Refresh"/>
<method name="Analyze"><arg type="s" direction="in"/></method>
<method name="AnalysisTarget"><arg type="s" direction="out"/></method>
<method name="Manage"><arg type="s" direction="in"/></method>
<method name="AccountsChanged"/>
<method name="RemoteAction"><arg type="s" direction="in"/><arg type="s" direction="in"/></method>
<method name="Configure"><arg type="s" direction="in"/></method>
<property name="Snapshot" type="s" access="read"/>
</interface></node>"""


def present(rows, settings):
    now = datetime.now(timezone.utc)
    result = []
    for row in rows:
        opts = settings.get(row.key, {})
        u = row.usage
        result.append(dict(key=row.key, name=opts.get("alias") or row.name,
                           alias=opts.get("alias", ""), order=opts.get("order", 100),
                           hidden=opts.get("hidden", row.hidden), model=row.model,
                           physical=row.physical, status=row.status, medium=row.medium,
                           filesystem=row.filesystem, mounted=row.mounted,
                           encrypted=row.encrypted, external=row.external,
                           total=u.total if u else None, used=u.used if u else None,
                           available=u.available if u else None, percent=u.percent if u else None,
                           color=row.color(), stale=row.stale(now, 60),
                           last=row.last_success.isoformat() if row.last_success else ""))
    return sorted(result, key=lambda x: (x["order"], x["medium"] == "Virtual", x["external"], x["medium"] != "NVMe",
                                         x["name"], x["key"]))


class Engine:
    def __init__(self, loop):
        self.loop = loop
        self.monitor = Monitor(Hardware())
        self.remote = Remotes(self.publish)
        self.manager = self.analysis = self.history = None
        self.target = self.history_error = ""
        self.reset_connection = True
        self.writer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="history")
        self.rows = []
        self.updated = ""
        self.error = ""
        self.busy = self.pending = False
        self.timer = 0
        self.active = time.monotonic()
        try:
            self.settings = Settings()
        except (ValueError, OSError):
            self.settings = None

    def snapshot(self):
        rows = present(self.rows, self.settings.data if self.settings else {})
        rows.extend(self.remote.rows())
        rows.sort(key=lambda r: r["order"])
        return json.dumps(dict(version=__version__, rows=rows, accountError=self.remote.error,
                               updated=self.updated, busy=self.busy,
                               error=self.error or self.history_error or ("" if self.settings else "Ajustes ilegibles")))

    def persist(self, rows, reset):
        try:
            if self.history is None:
                self.history = History()
            self.history.record(rows, reset=reset)
            self.history_error = ""
        except Exception:
            if self.history is not None:
                self.history.db.close()
            self.history = None
            self.history_error = "Histórico local no disponible"

    def publish(self):
        values = {"Snapshot": GLib.Variant("s", self.snapshot())}
        rows = json.loads(values["Snapshot"].unpack())["rows"]
        if rows and not self.busy:
            if self.error:
                rows = [r for r in rows if r.get("remote")]
            rows = [r for r in rows if not r.get("remote") or self.remote.accounts[r["key"]].signed]
            self.writer.submit(self.persist, rows, self.reset_connection)
            self.reset_connection = False
        self.bus.emit_signal(None, PATH, PROPS, "PropertiesChanged",
                             GLib.Variant("(sa{sv}as)", (NAME, values, [])))

    def call(self, bus, sender, path, interface, method, params, invocation):
        self.active = time.monotonic()
        if method == "GetSnapshot":
            invocation.return_value(GLib.Variant("(s)", (self.snapshot(),)))
            return
        if method == "AnalysisTarget":
            invocation.return_value(GLib.Variant("(s)", (self.target,)))
            self.target = ""
            return
        if method == "Analyze":
            key, = params.unpack()
            if key and key not in self.remote.accounts and key not in {r.key for r in self.rows}:
                invocation.return_dbus_error(NAME + ".Invalid", "Unidad inválida")
                return
            self.target = json.dumps([key])
            if self.analysis is None or self.analysis.poll() is not None:
                self.analysis = subprocess.Popen(
                    [sys.executable, "-B", "-m", "hi_storage.analysis"],
                    cwd=Path(__file__).resolve().parents[1], stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL)
        elif method == "Refresh":
            self.schedule()
            self.remote.refresh(manual=True)
        elif method == "Manage":
            mode, = params.unpack()
            if mode not in ("add", "list"):
                invocation.return_dbus_error(NAME + ".Invalid", "Acción inválida")
                return
            if self.manager is None or self.manager.poll() is not None:
                self.manager = subprocess.Popen(
                    [sys.executable, "-B", "-m", "hi_storage.manager", mode],
                    cwd=Path(__file__).resolve().parents[1], stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL)
        elif method == "AccountsChanged":
            self.remote.reload()
        elif method == "RemoteAction":
            key, action = params.unpack()
            if key not in self.remote.accounts or action not in ("refresh", "cancel"):
                invocation.return_dbus_error(NAME + ".Invalid", "Cuenta inválida")
                return
            if action == "cancel":
                self.remote.cancel(key)
                self.publish()
            else:
                self.remote.refresh(key, manual=True)
        elif method == "Configure":
            try:
                item = json.loads(params.unpack()[0])
                key = item.pop("key")
                if not self.settings or key not in {r.key for r in self.rows}:
                    raise ValueError
                self.settings.save(key, item)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                invocation.return_dbus_error(NAME + ".Invalid", "No se pudo guardar")
                return
            self.publish()
        invocation.return_value(None)

    def schedule(self):
        if not self.timer:
            self.timer = GLib.timeout_add(350, self.start)

    def start(self):
        self.timer = 0
        if self.busy:
            self.pending = True
            return False
        self.busy = True
        self.publish()
        self.deadline = GLib.timeout_add_seconds(12, self.timeout)
        threading.Thread(target=self.worker, daemon=True).start()
        return False

    def timeout(self):
        self.deadline = 0
        self.error = "Tiempo de espera agotado"
        self.publish()
        return False

    def worker(self):
        try:
            rows = self.monitor.refresh()
        except Exception:
            rows = None
        GLib.idle_add(self.finish, rows)

    def finish(self, rows):
        if self.deadline:
            GLib.source_remove(self.deadline)
        self.busy = False
        self.error = "Error de inventario" if rows is None else ""
        if rows is not None:
            self.rows = rows
            self.updated = datetime.now(timezone.utc).isoformat()
        self.publish()
        if self.pending:
            self.pending = False
            self.schedule()
        return False

    def event(self, bus, sender, path, interface, signal, params):
        if signal == "PrepareForSleep" and params.unpack()[0]:
            return
        if signal == "PropertiesChanged":
            if "/block_devices/" not in path:
                return
            if params.get_child_value(0).get_string().split(".")[-1] not in (
                    "Block", "Filesystem", "Encrypted", "Partition"):
                return
        if signal == "PrepareForSleep" and hasattr(self, "remote"):
            self.reset_connection = True
            self.remote.refresh(manual=True)
        self.schedule()

    def subscribe(self):
        try:
            self.system = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        except GLib.Error:
            return
        for interface, signal in [("org.freedesktop.DBus.ObjectManager", "InterfacesAdded"),
                                  ("org.freedesktop.DBus.ObjectManager", "InterfacesRemoved"),
                                  (PROPS, "PropertiesChanged"),
                                  ("org.freedesktop.login1.Manager", "PrepareForSleep")]:
            name = "org.freedesktop.login1" if signal == "PrepareForSleep" else "org.freedesktop.UDisks2"
            self.system.signal_subscribe(name, interface, signal, None, None,
                                         Gio.DBusSignalFlags.NONE, self.event)

    def tick(self):
        if time.monotonic() - self.active >= 180:
            self.loop.quit()
            return False
        self.schedule()
        return True

    def register(self, bus, name):
        self.bus = bus
        info = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
        bus.register_object(PATH, info, self.call,
                            lambda *args: GLib.Variant("s", self.snapshot()), None)

    def acquired(self, bus, name):
        self.subscribe()
        self.remote.reload()
        GLib.timeout_add_seconds(15, self.remote.refresh)
        GLib.timeout_add_seconds(60, self.tick)
        self.start()


def main():
    loop = GLib.MainLoop()
    engine = Engine(loop)
    owner = Gio.bus_own_name(Gio.BusType.SESSION, NAME, Gio.BusNameOwnerFlags.DO_NOT_QUEUE,
                             engine.register, engine.acquired, lambda *args: loop.quit())
    try:
        loop.run()
    finally:
        for key in engine.remote.accounts:
            engine.remote.cancel(key)
        engine.writer.submit(lambda: engine.history and engine.history.db.close())
        engine.writer.shutdown()
        Gio.bus_unown_name(owner)


if __name__ == "__main__":
    main()
