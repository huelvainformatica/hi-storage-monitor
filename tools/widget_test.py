"""Renderizado del Dashboard distribuible en Qt Quick con datos sintéticos."""
from pathlib import Path
import sys
from PySide6.QtCore import QObject, QPointF, QUrl, Qt, Slot
from PySide6.QtQml import QQmlComponent
from PySide6.QtQuick import QQuickView
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PySide6.QtGui import QDesktopServices, QColor

if not (Path.home()/".hi-private-test").exists():
    sys.exit("Usar tools/isolated.sh")

app = QApplication([])
class WebProbe(QObject):
    count=0

    @Slot(QUrl)
    def intercept(self,url):
        assert url.toString()=="https://huelvainformatica.com/"
        self.count+=1


probe=WebProbe()
QDesktopServices.setUrlHandler("https",probe,"intercept")
view = QQuickView()
view.setColor(Qt.transparent)
engine = view.engine()
src = Path("plasmoid/contents/ui/Dashboard.qml").resolve()
url = QUrl.fromLocalFile(str(src))
component = QQmlComponent(engine, url)
fake = QQmlComponent(engine)
fake.setData(b'''import QtQuick
QtObject {
    property var snapshot: ({rows:[],busy:false})
    property bool online: true
    property string problem: ""
    property string action: ""
    property int glassOpacity: 90
    property bool reduceMotion: false
    function request(method, args) {action=method+":"+JSON.stringify(args || [])}
}''',QUrl())
client = fake.create()
panel = component.createWithInitialProperties({"sourceClient": client, "preferences":client})
if not panel:
    sys.exit(component.errorString())
view.setResizeMode(QQuickView.SizeRootObjectToView)
view.setContent(url,component,panel)
view.resize(412,605)
view.show()
QTest.qWait(170)
scale = round(view.devicePixelRatio()*100)
print("Escala",scale,flush=True)


def sample(i,name,kind,total,percent,remote=False,status="ok"):
    used = total*percent/100 if percent is not None else None
    return dict(key=f"sample-{i}",name=name,medium=kind,external=kind=="USB",remote=remote,hidden=False,
                alias="",order=100,physical=total,percent=percent,used=used,available=total-used if used is not None else None,
                total=total if used is not None else None,stale=status!="ok",status=status,
                label="Conectado" if status=="ok" else "Sin conexión",drive=4.8e9,trash=.2e9,
                last="2026-12-29T17:42:08Z" if used is not None else "",encrypted=not remote,model="Modelo de prueba",
                filesystem="btrfs" if i==0 else "ext4" if i==1 else "")


rows=[sample(0,"Sistema","NVMe",500e9,56.3), sample(1,"Disco SSD · P1","SSD",250e9,32.1),
      sample(2,"Unidad USB","USB",16e9,None,False,"locked"),
      sample(3,"Copias de prueba","Hetzner Storage Box",1.1e12,39.2,True),
      sample(4,"Drive de prueba","Google Drive",2.2e12,71.6,True)]


def update(data,busy=False):
    client.setProperty("snapshot",{"rows":data,"busy":busy})
    QTest.qWait(370)
    actual=panel.property("visibleRows").toVariant()
    assert [a["key"] for a in actual]==[a["key"] for a in data if not a["hidden"]]


def check_view(name, width=412, height=0):
    view.resize(width, height or int(panel.implicitHeight()))
    QTest.qWait(380)
    if not height:
        view.resize(width,int(panel.implicitHeight()))
    QTest.qWait(360)
    assert view.isExposed() and view.width() == width, name
    assert panel.width() == width and panel.height() > 0, name


def visual(key,root=panel):
    for obj in root.childItems():
        if obj.objectName()==key:
            return obj
        found=visual(key,obj)
        if found is not None:
            return found
    return None


def locate(key):
    item=visual(key)
    assert item is not None,key
    return item.mapToScene(QPointF(item.width()/2,item.height()/2)).toPoint()


def click(key):
    QTest.mouseClick(view,Qt.LeftButton,Qt.NoModifier,locate(key))
    QTest.mouseMove(view,QPointF(3,3).toPoint())
    QTest.qWait(130)


update(rows)
check_view("compacto-"+str(scale))
assert panel.property("glass")==90
for theme,color in (("claro","#FAFAFA"),("oscuro","#0B0B11")):
    view.setColor(QColor(color))
    check_view(theme+str(scale))
view.setColor(Qt.transparent)
assert len(panel.property("visibleRows").toVariant())==5
if scale==100:
    QTest.mouseMove(view,QPointF(170,134).toPoint())
    check_view("hover")
    QTest.mouseMove(view,QPointF(2,2).toPoint())
    assert not visual("gauge-sample-2").isVisible()
    assert abs(visual("gauge-sample-0").property("progress")-.563)<.0001
    assert probe.count==0
    click("card-sample-0")
    assert client.property("action")=='Analyze:["sample-0"]'
    click("company")
    assert probe.count==1
    click("refresh")
    assert client.property("action").startswith("Refresh")
    update(rows,True)
    update(rows)
    click("expand")
    assert panel.property("expanded")
    check_view("ampliado",450,910)
    click("expand")
    click("add")
    assert client.property("action")=='Manage:["add"]'
    click("manage")
    assert client.property("action")=='Manage:["list"]'
    click("settings")
    check_view("preferencias",426,855)
    click("monitoring")
    assert client.property("action")=='Analyze:[""]'
    click("save-sample-0")
    assert client.property("action").startswith("Configure")
    click("opacity")
    assert client.property("glassOpacity") < 90
    click("reduce")
    assert client.property("reduceMotion")
    click("reduce")
    click("manage")
    check_view("acerca",426,558)
    assert not visual("manage").isVisible()
    click("aboutLink")
    assert probe.count==2
    newpanel=component.createWithInitialProperties({"sourceClient":client,"preferences":client})
    assert newpanel.property("glass")==client.property("glassOpacity")
    newpanel.deleteLater()
    panel.setProperty("glass",90)
    click("settings")
    click("settings")
    update(rows[:1])
    check_view("una",398)
    many=rows[:3]+[sample(i,"Archivo "+str(i),"HDD",2e12,70+i) for i in range(5,14)]+rows[3:]
    update(many)
    check_view("muchas",336,492)
    units=panel.findChild(QObject,"units")
    assert units.property("contentHeight")>units.height()
    units.setProperty("contentY",units.property("contentHeight")-units.height())
    QTest.qWait(380)
    check_view("desplazado",336,492)
    units.setProperty("contentY",0)
    warnings=[sample(0,"Sistema","NVMe",1e12,69.9), sample(1,"Archivos de otras oficinas con un nombre muy largo","SSD",2e12,70),
        sample(2,"Disco mecánico","HDD",4e12,85),sample(3,"Copias empresariales","Hetzner Storage Box",1e12,95,True),
        sample(4,"Personal","Google Drive",15e9,63.4,True,"offline")]
    update(warnings)
    check_view("avisos",426)
    for i,expected in enumerate(["#59d9a5","#ffd044","#ff943d","#ff5252","#8998a7"]):
        assert visual(f"card-sample-{i}").property("ink").name()==expected
    click("expand")
    check_view("estrecho",320,490)
    click("expand")
    update(rows[3:])
    check_view("nube",412)
    update(rows)
    QTest.qWait(650)
    frames=[]
    view.frameSwapped.connect(lambda:frames.append(1))
    QTest.qWait(1800)
    print("Fotogramas en reposo",len(frames))
    assert len(frames)<3
else:
    click("expand")
    check_view("ampliado-"+str(scale),450,910)
view.close()
