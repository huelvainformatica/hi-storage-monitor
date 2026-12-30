"""Prueba de navegación y ajustes con datos ficticios en un HOME efímero."""
from pathlib import Path
import math
import tempfile
import os
import time
from PySide6.QtTest import QTest
from PySide6.QtCore import QPoint
from hi_storage.analysis import Center, W, THEME
from hi_storage.history import History
from hi_storage.trends import DAY,GB

if not (Path.home()/".hi-private-test").exists():
    raise SystemExit("Usar tools/isolated.sh")
demo=tempfile.TemporaryDirectory()
os.environ["XDG_STATE_HOME"]=demo.name
app=W.QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(THEME)
now=int(time.time())
db=History()
key="demo"
def sample(i):
    used=round((700+i/96*1.35+2*math.sin(i/15))*GB)
    return (key,now+i*900,"ok",800*GB,used,800*GB-used,used/(8*GB),used//2,
            int((12+math.sin(i/21)+i/5000)*GB),900)
with db.db:
    db.db.executemany("INSERT INTO samples VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (sample(i) for i in range(-365*96+1,1) if not -170<i<-150))
    db.db.executemany("INSERT INTO events VALUES(?,?,?,?,?)",[
        (key,now-300,"level","87,5 % de ocupación · 100 GB disponibles",0),
        (key,now-6000,"online","",0),(key,now-10000,"connection","",1)])
    db.db.execute("UPDATE maintenance SET day=-1")
db.maintain(now)
assert db.db.execute("SELECT COUNT(*) FROM samples").fetchone()[0] < 365*96
db.db.close()
window=Center()
window.show()
r=dict(key=key,name="Drive · Demostración",medium="Google Drive",used=700*GB,total=800*GB,
       available=100*GB,percent=87.5,drive=350*GB,trash=12*GB,status="ok",hidden=False)
empty=dict(r,key="empty",name="SSD · Demostración",medium="SSD")
window.select("",[r,empty])
def wait(ms):
    deadline=time.monotonic()+ms/1000
    while time.monotonic()<deadline:
        app.processEvents()
        time.sleep(.01)
    app.processEvents()

def check_page(name):
    wait(550)
    for _ in range(60):
        if window.cfg and window.apply.isEnabled():
            break
        app.processEvents()
        time.sleep(.025)
    assert window.chart.rootObject() and window.cfg, (window.chart.errors(),window.notice.text())
    wait(150)
    assert window.tabs.currentWidget().isVisible(), name
    if window.tabs.currentIndex() == 0:
        data = window.chart.rootObject().property("series")
        if hasattr(data, "toVariant"):
            data = data.toVariant()
        assert (data["count"] == 0) == (name == "vacio"), name
        assert data["unit"] == ("%" if name == "porcentaje" else "GB"), name
        assert data["end"]-data["begin"] == DAY*window.periods.checkedId()
check_page("evolucion")
QTest.mouseMove(window.chart,QPoint(440,125))
check_page("cursor")
window.mode.setCurrentIndex(1)
window.periods.button(30).click()
check_page("porcentaje")
window.mode.setCurrentIndex(2)
window.periods.button(90).click()
check_page("papelera")
window.mode.setCurrentIndex(0)
window.periods.button(365).click()
check_page("anual")
for i,name in enumerate(("avisos","alertas","historico","predicciones"),1):
    window.tabs.setCurrentIndex(i)
    check_page(name)
window.pause.click()
wait(500)
assert window.cfg["snooze"]>now
window.pause.click()
wait(500)
assert not window.cfg["snooze"]
window.fields["low"].setValue(61)
window.apply.click()
wait(500)
assert window.cfg["low"]==61
window.reset.click()
wait(500)
assert window.cfg["low"]==70
window.tabs.setCurrentIndex(0)
window.selector.setCurrentIndex(1)
check_page("vacio")
window.close()
window.shutdown()
demo.cleanup()
