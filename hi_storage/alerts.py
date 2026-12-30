"""Transiciones por unidad. Los mensajes nunca se guardan con nombres de cuentas."""
from datetime import datetime
from html import escape
from .trends import GB

DEFAULT = dict(enabled=True, forecast=True, low=70, high=85, critical=95,
               free=0, trash=0, sensitivity=2, quietStart=0, quietEnd=0,
               snooze=0, keep=365, offline=30)
LABELS = dict(level="Ocupación elevada", free="Poco espacio disponible",
              trash="Papelera de Drive", forecast="Agotamiento previsto",
              spike="Crecimiento inusual", connection="Sin conexión prolongada",
              auth="Revisa la autorización", normal="Nivel normal recuperado",
              online="Conexión recuperada")


def silent(cfg, now):
    hour = datetime.fromtimestamp(now).hour
    a,b = cfg["quietStart"],cfg["quietEnd"]
    quiet = a <= hour < b if a <= b else hour >= a or hour < b
    return not cfg["enabled"] or now < cfg["snooze"] or quiet


def transition(state, r, stats, cfg, now):
    events = []
    def set_level(key, value, detail="", recovery="normal"):
        old = state.get(key, 0)
        if old == value:
            return
        state[key] = value
        if value > old:
            events.append((key, detail))
        elif not value and recovery:
            events.append((recovery, LABELS[key]))

    status = r["status"]
    if status != "ok":
        if not r.get("remote") or status in ("disabled","updating","cancelled"):
            return events
        if status in ("expired","invalid","denied"):
            set_level("auth", 1, "Credenciales caducadas o sin permiso")
        elif now-state.setdefault("lost",now) >= cfg["offline"]*60:
            set_level("connection", 1)
        return events
    state.pop("lost", None)
    if state.pop("auth",0) or state.get("connection"):
        state.pop("connection",None)
        events.append(("online",""))
    free = r["available"]
    percent = r["percent"]
    if percent is not None:
        limits = [cfg[k] for k in ("low","high","critical")]
        level = sum(percent >= threshold-(2 if state.get("level",0)>i else 0)
                    for i,threshold in enumerate(limits))
        severity = ("Normal","Informativa","Importante","Crítica")[level]
        msg = f"{severity} · {percent:.1f} % de ocupación"
        if free is not None:
            msg += f" · {free/GB:.1f} GB disponibles"
        set_level("level",level,msg)
    for field,value,direction in (("free",free,-1),("trash",r.get("trash"),1)):
        if not cfg[field]:
            state.pop(field,None)
        elif value is not None:
            margin = -.05*cfg[field] if state.get(field) else 0
            set_level(field,int(direction*(value/GB-cfg[field])>margin),f"{value/GB:.2f} GB")
    if stats is not None:
        days = stats["days"]
        if cfg["forecast"] and days is not None:
            level = sum(days < limit+(2 if state.get("forecast",0)>i else 0)
                        for i,limit in enumerate((30,7)))
            set_level("forecast",level,f"En unos {days} días",None)
        else:
            state.pop("forecast",None)
        jump = stats["spike"]
        if jump and now >= state.get("nextSpike",0):
            events.append(("spike",f"+{jump/GB:.1f} GB en unas dos horas"))
            state["nextSpike"] = now+86400
    return events


def notify(name, event, detail):
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    # Urgencia normal para que Plasma aplique No molestar incluso al 95 %.
    body = escape(name + (" · "+detail if detail else ""))
    args = GLib.Variant("(susssasa{sv}i)", ("HI Storage Monitor",0,"drive-harddisk",
                        LABELS[event],body,[],{"urgency":GLib.Variant("y",1)},-1))
    bus.call("org.freedesktop.Notifications","/org/freedesktop/Notifications",
             "org.freedesktop.Notifications","Notify",args,None,
             Gio.DBusCallFlags.NONE,4000,None,None)
