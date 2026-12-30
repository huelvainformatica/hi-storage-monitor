"""Receptor aislado del protocolo de notificaciones. No emite avisos en Plasma."""
from pathlib import Path
from gi.repository import Gio, GLib
from hi_storage.alerts import notify

if not (Path.home()/".hi-private-test").exists():
    raise SystemExit("Ejecutar mediante tools/isolated.sh")
name = "org.freedesktop.Notifications"
args = "".join(f'<arg type="{t}" direction="in"/>' for t in
               ("s","u","s","s","s","as","a{sv}","i"))
xml = f'''<node><interface name="{name}"><method name="Notify">
{args}<arg type="u" direction="out"/></method></interface></node>'''
loop = GLib.MainLoop()
received = []


def receive(bus,sender,path,iface,method,params,invocation):
    received.append(params.unpack())
    invocation.return_value(GLib.Variant("(u)",(1,)))
    loop.quit()


def register(bus, service):
    info = Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0]
    bus.register_object("/org/freedesktop/Notifications",info,receive,None,None)


def acquired(bus,service):
    notify("Unidad de prueba","level","Importante · 85 %")


owner = Gio.bus_own_name(Gio.BusType.SESSION,name,Gio.BusNameOwnerFlags.DO_NOT_QUEUE,
                         register,acquired,lambda *_:loop.quit())
GLib.timeout_add_seconds(4,loop.quit)
loop.run()
Gio.bus_unown_name(owner)
msg, = received
assert msg[0]=="HI Storage Monitor" and "85 %" in msg[4] and msg[6]["urgency"]==1
print("OK Notify recibido en bus privado con urgencia normal")
