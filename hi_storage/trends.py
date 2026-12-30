"""Estadísticas robustas sobre observaciones reales en UTC."""
from collections import defaultdict
from datetime import datetime
from math import ceil
from statistics import median

DAY = 86400
GB = 10**9


def dispersion(values):
    center = median(values)
    return 1.4826 * median(abs(x-center) for x in values)


def trend(rows, sensitivity=2):
    out = dict(days=None, date="", rate=None, confidence="Insuficiente", span=0,
               delta=[], spike=None, reason="Recopilando datos para mostrar la evolución")
    if not rows or rows[-1]["used"] is None:
        return out
    last = rows[-1]
    total = last["total"]
    end = last["ts"]
    valid = []
    for r in reversed(rows):
        if r["used"] is None:
            continue
        if r["total"] != total and (not total or not r["total"] or abs(r["total"]/total-1) > .02):
            out["reason"] = "La capacidad ha cambiado. Recopilando una nueva serie."
            break
        valid.append(r)
    valid.reverse()
    for days in (1, 7, 30):
        ref = min(valid, key=lambda x: abs(end-days*DAY-x["ts"]))
        out["delta"].append(last["used"]-ref["used"] if abs(end-days*DAY-ref["ts"]) <= 1800 else None)

    # Ventanas completas de 24 horas ancladas en la última lectura.
    groups = defaultdict(list)
    for r in valid:
        groups[(end-r["ts"])//DAY].append(r)
    y = []
    for i in range(30):
        if len({r["ts"]//900 for r in groups[i]}) < 64:
            break
        y.append(median(r["used"] for r in groups[i]))
    n = len(y)
    out["span"] = n
    if n < 7 or end-valid[0]["ts"] < 7*DAY:
        return out
    y.reverse()
    steps = [b-a for a,b in zip(y,y[1:])]
    # Compara dos horas contra ventanas históricas del mismo tamaño.
    changes = []
    start = 0
    for b in valid:
        while valid[start]["ts"] < b["ts"]-7800:
            start += 1
        a = valid[start]
        if 6600 <= b["ts"]-a["ts"] <= 7800:
            if b is last:
                jump = b["used"]-a["used"]
                if len(changes) >= 96:
                    factor = {1:1.6, 2:1, 3:.6}[sensitivity]
                    top = sorted(changes)[int(.98*len(changes))]
                    limit = max(GB, .01*(total or last["used"]), top*1.25,
                                median(changes)+6*dispersion(changes))
                    if jump > max(factor*limit, top*1.05):
                        out["spike"] = jump
            elif b["ts"] < end-7800:
                changes.append(b["used"]-a["used"])
    slope = median((y[j]-y[i])/(j-i) for i in range(n) for j in range(i+1,n))
    out["rate"] = slope
    noise = dispersion([v-i*slope for i,v in enumerate(y)])
    if not total or last["available"] is None:
        out["reason"] = "Sin límite de capacidad definido"
    elif out["spike"] or last["used"]-y[-1] > max(total*.03, 3*abs(slope)):
        out["reason"] = "Cambio reciente pendiente de confirmación"
    elif min(steps) < -max(total*.03, abs(slope)*4) or min(steps[-3:]) < -total*.03:
        out["reason"] = "Liberación importante o rotación reciente"
    elif slope <= max(1e6, total*.00001):
        out["reason"] = "Consumo estable o decreciente"
    elif (sum(d > 0 for d in steps) < .7*len(steps) or
          noise > slope*n*.18 or median(steps[-3:]) <= 0 or
          last["used"] < y[-1]-max(total*.01, 2*slope)):
        out["reason"] = "Crecimiento irregular o cíclico"
    else:
        days = ceil(last["available"]/slope)
        if days > 3650:
            out["reason"] = "Horizonte superior a diez años"
            return out
        out.update(days=days, date=datetime.fromtimestamp(end+DAY*days).strftime("%d/%m/%Y"),
                   confidence="Alta" if n >= 21 and noise < slope*2 else "Media",
                   reason="Al ritmo actual, podrías agotar el espacio en aproximadamente "
                          f"{days} días.")
    return out
