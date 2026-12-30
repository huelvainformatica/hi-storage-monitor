"""Prueba de integración. Solo para tools/isolated.sh con un bus privado."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from gi.repository import Gio, GLib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hi_storage.service import NAME, PATH

if not (Path.home() / ".hi-private-test").exists() or not str(Path.home()).startswith("/tmp/"):
    sys.exit("Usar tools/isolated.sh")
bus = Gio.bus_get_sync(Gio.BusType.SESSION)


def call(method, arg=None, activate=True):
    flags = Gio.DBusCallFlags.NONE if activate else Gio.DBusCallFlags.NO_AUTO_START
    return bus.call_sync(NAME, PATH, NAME, method,
                         GLib.Variant("(s)", (arg,)) if arg else None,
                         None, flags, 3000, None).unpack()


def snapshot(after=None):
    for _ in range(50):
        state = json.loads(call("GetSnapshot")[0])
        if state["rows"] and not state["busy"] and state["updated"] != after:
            return state
        time.sleep(.1)
    raise AssertionError("Sin lectura")


def owner():
    return bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                         "org.freedesktop.DBus", "GetNameOwner",
                         GLib.Variant("(s)", (NAME,)), None,
                         Gio.DBusCallFlags.NONE, 2000, None).unpack()[0]


try:
    call("GetSnapshot", activate=False)
except GLib.Error:
    print("OK ausencia de servicio")
else:
    raise AssertionError("Se esperaba un bus vacío")
os.environ["DBUS_SYSTEM_BUS_ADDRESS"] = os.environ["DBUS_SESSION_BUS_ADDRESS"]
for simulated in ("org.freedesktop.UDisks2", "org.freedesktop.login1"):
    bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                  "RequestName", GLib.Variant("(su)", (simulated, 4)), None,
                  Gio.DBusCallFlags.NONE, 2000, None)
engine = subprocess.Popen([sys.executable, "-B", "-m", "hi_storage.service"])
try:
    time.sleep(.6)
    initial = snapshot()
    first = owner()
    subprocess.run([sys.executable, "-B", "-m", "hi_storage.service"], timeout=4, check=True)
    assert owner() == first
    print("OK instancia única")
    call("Refresh")
    state = snapshot(initial["updated"])
    print("OK actualización manual")
    bus.emit_signal(None, "/org/freedesktop/UDisks2/block_devices/test",
                    "org.freedesktop.DBus.Properties", "PropertiesChanged",
                    GLib.Variant("(sa{sv}as)", ("org.freedesktop.UDisks2.Filesystem", {}, [])))
    state = snapshot(state["updated"])
    print("OK señal UDisks2 simulada")
    bus.emit_signal(None, "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
                    "PrepareForSleep", GLib.Variant("(b)", (False,)))
    state = snapshot(state["updated"])
    print("OK reanudación simulada")
    key = state["rows"][0]["key"]
    call("Configure", json.dumps(dict(key=key, alias="Prueba", order=0, hidden=True)))
    assert snapshot()["rows"][0]["name"] == "Prueba"
    try:
        call("Configure", "{}")
    except GLib.Error:
        print("OK rechazo de preferencias inválidas")
    else:
        raise AssertionError
finally:
    engine.terminate()
    engine.wait(timeout=3)
time.sleep(.2)
result = snapshot()
assert owner() != first and result["rows"][0]["hidden"] and result["rows"][0]["name"] == "Prueba"
print("OK reactivación D-Bus y preferencias tras reiniciar")
