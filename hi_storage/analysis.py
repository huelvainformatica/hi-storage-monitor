"""Centro de monitorización. La ventana no accede a proveedores ni a la cartera."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import sys
import time

from PySide6.QtCore import QUrl, Signal, QTimer, QSize
from PySide6.QtGui import QDesktopServices, QColor
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6 import QtWidgets as W

from .manager import ASSETS, STYLE, bus, button, icon, label, quantity, row
from .alerts import DEFAULT, LABELS
from .history import History
from .trends import DAY, GB, trend

THEME = STYLE + """
QTabWidget::pane {border:0; padding-top:6px;}
QTabBar::tab {color:#CAD4DF; padding:10px 12px; border-bottom:1px solid #455666;}
QTabBar::tab:selected {color:#FFD34D; border-bottom:2px solid #FFD34D;}
QLabel#metric {background:#162431; border:1px solid #3B5063; border-radius:9px;
               padding:10px; font-size:15px; color:#E6EFF7;}
QLabel#result {background:#12232B; border-left:3px solid #61DFAC; padding:10px; color:#E2F8EC;}
QListWidget {background:#111D28; border:1px solid #435361; border-radius:10px; padding:5px;}
QListWidget::item {padding:10px; border-bottom:1px solid #2A3A46;}
QListWidget::item:selected {background:#293D50;}
"""


def graph_data(rows, field, now, days):
    points = [[r["ts"], None if r[field] is None else r[field]/(1 if field=="percent" else GB),
               r["step"]] for r in rows if now-days*DAY <= r["ts"] <= now]
    values = [p[1] for p in points if p[1] is not None]
    low, high = (min(values),max(values)) if values else (0,0)
    margin = max(.01,(high-low)*.12)
    return dict(points=points,low=max(0,low-margin),high=high+margin,
                min=low,max=high,begin=now-days*DAY,end=now,
                unit="%" if field=="percent" else "GB",count=len(values))


def query(db,key,days,field,now):
    rows = db.series(key,max(days,31),now)
    cfg = db.config(key)
    history = [f'{datetime.fromtimestamp(e["ts"]):%d/%m/%Y · %H:%M}    {LABELS[e["kind"]]}'
               + ("   ·   Silenciado" if e["muted"] else "") + "\n" + e["detail"]
               for e in db.events(key)]
    stats = trend([r for r in rows if r["ts"]>=now-31*DAY],cfg["sensitivity"])
    return cfg,graph_data(rows,field,now,days),stats,history


def unit_icon(r):
    medium = r["medium"]
    return icon({"Google Drive":"drive.png","Hetzner Storage Box":"hetzner.png",
                 "USB":"usb.svg","NVMe":"nvme.svg","SSD":"ssd.svg"}.get(medium,"hdd.svg"))


class Center(W.QMainWindow):
    ready = Signal(object,object)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("HI Storage Monitor · Monitorización")
        self.setWindowIcon(icon("hi.png"))
        self.resize(790,min(740,self.screen().availableGeometry().height()-80))
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.ready.connect(self.deliver)
        self.serial = 0
        self.units = {}
        self.current = None
        self.store = None
        self.polling = False
        container = W.QWidget()
        self.setCentralWidget(container)
        outer = W.QVBoxLayout(container)
        outer.setContentsMargins(21,17,21,17)
        outer.setSpacing(10)
        logo = W.QLabel()
        logo.setFixedSize(44,44)
        logo.setPixmap(icon("hi.png").pixmap(QSize(44,44),self.devicePixelRatioF()))
        self.selector = W.QComboBox()
        self.selector.setIconSize(QSize(26,26))
        self.selector.setMinimumWidth(300)
        self.selector.setSizeAdjustPolicy(W.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.selector.currentIndexChanged.connect(self.change_unit)
        outer.addLayout(row(logo,label("HI Storage Monitor","brand"),self.selector))
        self.tabs = W.QTabWidget()
        outer.addWidget(self.tabs)
        self.page = W.QWidget()
        self.tabs.addTab(self.page,"Evolución")
        layout = W.QVBoxLayout(self.page)
        layout.setContentsMargins(0,6,0,0)
        layout.setSpacing(10)
        self.metrics = [label("","metric") for _ in range(4)]
        layout.addLayout(row(*self.metrics))
        self.periods = W.QButtonGroup(self)
        controls = W.QHBoxLayout()
        self.mode = W.QComboBox()
        self.mode.addItem("Ocupado · GB","used")
        self.mode.addItem("Ocupación · %","percent")
        self.mode.currentIndexChanged.connect(self.reload)
        controls.addWidget(self.mode)
        controls.addStretch()
        for d,title in zip((7,30,90,365),("7D","30D","90D","1A")):
            b = W.QPushButton(title)
            b.setCheckable(True)
            b.setChecked(d==7)
            b.setStyleSheet("QPushButton:checked {color:#FFD34D; border-color:#D7B200;}")
            self.periods.addButton(b,d)
            controls.addWidget(b)
        self.periods.idClicked.connect(self.reload)
        layout.addLayout(controls)
        self.chart = QQuickWidget()
        self.chart.setClearColor(QColor("#0C1620"))
        self.chart.setResizeMode(QQuickWidget.SizeRootObjectToView)
        self.chart.setSource(QUrl.fromLocalFile(str(ASSETS.parent/"ui/HistoryChart.qml")))
        self.chart.setMinimumHeight(190)
        layout.addWidget(self.chart,1)
        self.delta = label("","muted")
        self.prediction = label("","result")
        self.trash = button("Abrir papelera de Google Drive",lambda:
                            QDesktopServices.openUrl(QUrl("https://drive.google.com/drive/trash")))
        for w in (self.delta,self.prediction,self.trash):
            layout.addWidget(w)
        self.events = W.QListWidget()
        self.events.setWordWrap(True)
        self.tabs.addTab(self.events,"Historial de alertas")
        self.fields = {}
        self.config_page("Alertas", [
            ("enabled","Activar notificaciones"),("low","Informativa · %",1,98),
            ("high","Importante · %",2,99),("critical","Crítica · %",3,100),
            ("free","Disponible inferior a · GB",0,1000000),
            ("trash","Papelera superior a · GB",0,1000000),
            ("offline","Sin conexión · minutos",1,1440),
            ("sensitivity","Sensibilidad · 1 baja, 3 alta",1,3),
            ("quietStart","Silencio desde · hora",0,23),("quietEnd","Hasta · hora",0,23)],
            "Cero GB desactiva ese límite. Horas iguales desactivan el silencio. Se respeta No molestar.")
        self.config_page("Histórico",[("keep","Retención · días",7,3650)],
                         "Lecturas cada 15 minutos. A partir de 31 días se conservan cierres y extremos horarios. "
                         "La limpieza diaria aplica la retención de esta unidad.")
        self.config_page("Predicciones",[("forecast","Activar predicciones y avisos a 30 y 7 días")],
                         "Se requieren al menos siete días con cobertura suficiente. Los cambios de cuota, "
                         "las liberaciones y las rotaciones pueden suspender la estimación.")
        self.notice = label("","muted")
        outer.addWidget(self.notice)
        self.pause = button("Posponer 2 h",self.snooze)
        self.apply = button("Guardar ajustes",self.save,True)
        self.reset = button("Restaurar ajustes",lambda:self.save(DEFAULT.copy()))
        outer.addLayout(row(self.pause,self.reset,self.apply,button("Cerrar",self.close)))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.next_read = 0

    def config_page(self,title,specs,note):
        scroll = W.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(W.QFrame.NoFrame)
        body = W.QWidget()
        form = W.QFormLayout(body)
        form.setVerticalSpacing(9)
        form.addRow(label(title+" · Por unidad","title"))
        form.addRow(label(note,"muted"))
        for key,text,*limits in specs:
            if limits:
                field = W.QSpinBox()
                field.setRange(*limits)
                form.addRow(text,field)
            else:
                field = W.QCheckBox(text)
                form.addRow(field)
            self.fields[key] = field
        if title=="Histórico":
            form.addRow(button("Exportar histórico a CSV",self.export))
            form.addRow(button("Borrar histórico local…",self.erase))
        scroll.setWidget(body)
        self.tabs.addTab(scroll,title)

    def repository(self):
        if self.store is None:
            self.store = History()
        return self.store

    def shutdown(self):
        self.timer.stop()
        self.pool.submit(lambda: self.store and self.store.db.close())
        self.pool.shutdown()

    def run(self,work,done):
        def task():
            try:
                result = work()
            except Exception:
                result = None
            self.ready.emit(done,result)
        self.pool.submit(task)

    def deliver(self,done,result):
        if result is None:
            self.notice.setText("Operación no completada. Comprueba el histórico y el destino.")
        done(result)

    def poll(self):
        if self.polling:
            return
        self.polling = True
        def read():
            target = bus("AnalysisTarget")[0]
            if target or time.monotonic() >= self.next_read:
                return target,json.loads(bus("GetSnapshot")[0])["rows"]
            return "",None
        def finish(result):
            self.polling = False
            if result and result[1] is not None:
                self.next_read = time.monotonic()+60
                self.select(*result)
        self.run(read,finish)

    def select(self,target,rows):
        key = json.loads(target)[0] if target else self.selector.currentData()
        self.units = {r["key"]:r for r in rows}
        self.selector.blockSignals(True)
        self.selector.clear()
        for r in sorted(rows,key=lambda x:x["hidden"]):
            self.selector.addItem(unit_icon(r),r["name"],r["key"])
        self.selector.setCurrentIndex(max(0,self.selector.findData(key)))
        self.selector.blockSignals(False)
        if target:
            self.tabs.setCurrentIndex(0 if key else 1)
            self.showNormal()
            self.raise_()
            self.activateWindow()
        self.change_unit()

    def change_unit(self):
        key = self.selector.currentData()
        self.tabs.setEnabled(bool(key))
        for b in (self.pause,self.reset,self.apply):
            b.setEnabled(False)
        if not key:
            self.serial += 1
            self.notice.setText("Esperando unidades…")
            return
        r = self.units[key]
        google = r["medium"]=="Google Drive"
        if key != self.current:
            self.current = key
            self.cfg = None
            self.mode.blockSignals(True)
            self.mode.setCurrentIndex(0)
            if self.mode.count()>2:
                self.mode.removeItem(2)
            if google:
                self.mode.addItem("Papelera · GB","trash")
            self.mode.blockSignals(False)
        self.trash.setVisible(google)
        field = self.fields["trash"]
        field.parentWidget().layout().setRowVisible(field,google)
        pct = r["percent"]
        for w,k,value in zip(self.metrics,("Total","Ocupado global" if google else "Ocupado","Disponible","Ocupación"),
                [quantity(r[f]) for f in ("total","used","available")]+[f"{pct:.1f} %" if pct is not None else "—"]):
            w.setText(k+"\n"+value)
        self.reload()

    def reload(self):
        key = self.selector.currentData()
        if not key:
            return
        self.serial += 1
        self.apply.setEnabled(False)
        serial = self.serial
        days = self.periods.checkedId()
        field = self.mode.currentData()
        def render(result):
            if serial!=self.serial or not result:
                return
            cfg,graph,stats,events = result
            if self.cfg is None:
                self.cfg = cfg
                for name,w in self.fields.items():
                    if isinstance(w,W.QCheckBox):
                        w.setChecked(cfg[name])
                    else:
                        w.setValue(cfg[name])
            for b in (self.pause,self.reset,self.apply):
                b.setEnabled(True)
            self.chart.rootObject().setProperty("series",graph)
            self.events.clear()
            self.events.addItems(events or ["Aún no hay alertas para esta unidad."])
            r = self.units[key]
            self.delta.setText("    ·    ".join(f"{n}   "+(f"{v/GB:+.2f} GB" if v is not None else "—")
                for n,v in zip(("24 h","7 días","30 días"),stats["delta"] or [None]*3)))
            rate = stats["rate"]
            desc = stats["reason"]
            if rate is not None:
                desc += f'\n{rate/GB:+.3f} GB/día   ·   {stats["span"]} días   ·   Fiabilidad {stats["confidence"]}   {stats["date"]}'
            if stats["spike"]:
                desc += f'\nAumento inusual de {stats["spike"]/GB:.2f} GB en unas dos horas.'
            if not cfg["forecast"]:
                desc = "Predicciones desactivadas"
            if r["status"]!="ok" or r.get("stale"):
                desc = "Sin lectura actual. Los valores disponibles son anteriores."
            if r["medium"]=="Google Drive":
                share = f' ({100*r["trash"]/r["used"]:.1f} % del uso global)' if r["used"] and r["trash"] is not None else ""
                desc += f'\nDrive {quantity(r["drive"])}   ·   Papelera {quantity(r["trash"])}{share}'
                desc += "\nRecuperable como máximo "+quantity(r["trash"])+". Ya incluido en el uso global."
            self.prediction.setText(desc)
            left = cfg["snooze"]-int(time.time())
            self.pause.setText("Reanudar avisos" if left>0 else "Posponer 2 h")
            self.notice.setText("Avisos pospuestos" if left>0 else "Los ajustes se aplican solo a la unidad seleccionada.")
        self.run(lambda:query(self.repository(),key,days,field,int(time.time())),render)

    def snooze(self):
        cfg = self.cfg.copy()
        cfg["snooze"] = 0 if cfg["snooze"]>time.time() else int(time.time())+7200
        self.save(cfg)

    def save(self,cfg=None):
        if cfg is None:
            cfg = self.cfg.copy()
            for k,w in self.fields.items():
                cfg[k] = w.isChecked() if isinstance(w,W.QCheckBox) else w.value()
        if not cfg["low"]<cfg["high"]<cfg["critical"]:
            self.notice.setText("Usa tres porcentajes en orden creciente.")
            return
        key = self.current
        def saved(ok):
            if ok and key==self.current:
                self.cfg = None
                for widget in (self.pause,self.reset,self.apply):
                    widget.setEnabled(False)
                self.reload()
        self.run(lambda:self.repository().save(key,cfg) or True,saved)

    def erase(self):
        key = self.current
        if W.QMessageBox.question(self,"Borrar histórico","¿Borrar mediciones y avisos de esta unidad? "
                "La cuenta se conservará.",W.QMessageBox.Yes|W.QMessageBox.No,W.QMessageBox.No)==W.QMessageBox.Yes:
            self.run(lambda:self.repository().clear(key) or True,lambda ok:self.reload() if ok else None)

    def export(self):
        key = self.current
        path,_ = W.QFileDialog.getSaveFileName(self,"Crear CSV nuevo","historico.csv","CSV (*.csv)")
        if path:
            self.run(lambda:self.repository().export(key,path) or True,
                     lambda ok:self.notice.setText("CSV creado.") if ok else None)


def main():
    app = W.QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setStyleSheet(THEME)
    window = Center()
    window.poll()
    window.timer.start(1000)
    window.show()
    app.exec()
    window.shutdown()


if __name__=="__main__":
    main()
