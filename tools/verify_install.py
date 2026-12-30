"""Verificación local sin mostrar ventanas ni imprimir unidades o identificadores."""
import json
from pathlib import Path
import sys

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtQml import QQmlEngine, QQmlComponent
from gi.repository import Gio, GLib

from manage import APP, WIDGET

sys.path.insert(0, str(APP))
from hi_storage import __version__
from hi_storage.service import NAME, PATH

app = QApplication([])
engine = QQmlEngine()
component = QQmlComponent(engine)
component.setData(b"""
import QtQuick
import org.kde.plasma.private.shell
WidgetExplorer {}
""", QUrl())
explorer = component.create()
if not explorer:
    raise SystemExit("Modelo de Plasma no disponible")
model = explorer.property("widgetsModel")
ui = QQmlComponent(engine, QUrl.fromLocalFile(str(WIDGET / "contents/ui/Dashboard.qml")))
panel = ui.create()
if not panel:
    raise SystemExit("No se pudo cargar el panel")
bus = Gio.bus_get_sync(Gio.BusType.SESSION)


def inspect_panel():
    matches = 0
    roles = {bytes(name): role for role, name in model.roleNames().items()}
    for i in range(model.rowCount()):
        index = model.index(i, 0)
        if model.data(index, roles[b"pluginName"]) == "es.huelvainformatica.storagemonitor":
            matches += 1
            print("Selector de Plasma:", model.data(index, roles[b"name"]),
                  model.data(index, roles[b"version"]), "compatible:", model.data(index,roles[b"isSupported"]))
    state = json.loads(bus.call_sync(NAME, PATH, NAME, "GetSnapshot", None, None,
                                    Gio.DBusCallFlags.NONE, 5000, None).unpack()[0])
    rows = panel.property("visibleRows").toVariant()
    print("Qt", app.platformName(), "versión", __version__, "motor", state.get("version","anterior"), "activo", bool(state["updated"]),
          "panel con datos", bool(rows), "error", bool(state["error"]))
    app.exit(0 if matches == 1 and state.get("version")==__version__ and state["updated"] and rows and not state["error"] else 1)


def verify():
    try:
        inspect_panel()
    except Exception:
        print("No se pudo verificar el servicio o el panel")
        app.exit(1)


QTimer.singleShot(2300, verify)
raise SystemExit(app.exec())
