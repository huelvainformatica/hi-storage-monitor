"""Ventana Qt de cuentas. El plasmoide solo solicita abrirla y recibe métricas."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import threading

from gi.repository import Gio, GLib
from PySide6 import QtWidgets as W
from PySide6.QtCore import Qt, Signal, QTimer, QSize, QEvent
from PySide6.QtGui import QIcon

from .accounts import Account, Catalog, PROVIDERS
from .providers import google_drive, hetzner
from .providers.transport import Failure, MESSAGES
from .service import NAME, PATH
from .wallet import Wallet


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "plasmoid/contents/images"
if not ASSETS.is_dir():
    ASSETS = ROOT.parent / "plasma/plasmoids/es.huelvainformatica.storagemonitor/contents/images"


def icon(name):
    return QIcon(str(ASSETS / name))


def bus(method, *args):
    connection = Gio.bus_get_sync(Gio.BusType.SESSION)
    return connection.call_sync(NAME, PATH, NAME, method,
                                GLib.Variant("(" + "s" * len(args) + ")", args) if args else None,
                                None, Gio.DBusCallFlags.NONE, 5000, None).unpack()


def quantity(n):
    if n is None:
        return "—"
    return f"{n / 1e9:.2f} GB".replace(".", ",")


def summary(u):
    total = "Sin límite definido" if u.total is None else quantity(u.total)
    text = f"Total: {total}     Usado: {quantity(u.used)}\nDisponible: {quantity(u.available)}"
    if u.percent is not None:
        text += f"     Ocupación: {u.percent:.1f} %"
    if u.drive is not None or u.trash is not None:
        text += f"\nDrive: {quantity(u.drive)}     Papelera: {quantity(u.trash)}"
    return text


def label(text, style=""):
    widget = W.QLabel()
    widget.setTextFormat(Qt.PlainText)
    widget.setWordWrap(True)
    widget.setText(text)
    widget.setObjectName(style)
    return widget


def button(text, fn, primary=False):
    widget = W.QPushButton(text)
    glyph = {"Cancelar":"back", "Cerrar":"close", "Actualizar":"refresh", "Editar":"edit",
             "Eliminar":"close", "Guardar preferencias":"save", "Confirmar y guardar en KWallet":"save",
             "+ Añadir almacenamiento":"plus", "Buscar Storage Boxes":"cloud"}.get(text)
    if glyph:
        widget.setIcon(icon(glyph + ".svg"))
        if text.startswith("+ "):
            widget.setText(text[2:])
    widget.setCursor(Qt.PointingHandCursor)
    if primary:
        widget.setObjectName("primary")
    widget.clicked.connect(lambda: fn())
    return widget


def entry(hint, secret=False):
    widget = W.QLineEdit()
    widget.setPlaceholderText(hint)
    widget.setMaxLength(2048 if secret else 64)
    if secret:
        widget.setEchoMode(W.QLineEdit.Password)
        widget.setInputMethodHints(Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhHiddenText)
    return widget


def row(*items):
    layout = W.QHBoxLayout()
    for item in items:
        layout.addWidget(item)
    return layout


class Notice(W.QLabel):
    def __init__(self):
        super().__init__()
        self.setObjectName("notice")
        self.setTextFormat(Qt.PlainText)
        self.setWordWrap(True)
        self.hide()

    def setText(self, text):
        super().setText(text)
        self.setVisible(bool(text))

    def clear(self):
        self.setText("")


class Manager(W.QMainWindow):
    done = Signal(int, object, str)

    def __init__(self, mode):
        super().__init__()
        self.setWindowTitle("HI Storage Monitor · Almacenamientos")
        self.setWindowIcon(icon("hi.png"))
        self.setMinimumSize(450, 280)
        self.resize(548, 400)
        self.fit_timer = QTimer(self)
        self.fit_timer.setSingleShot(True)
        self.fit_timer.timeout.connect(self.fit_form)
        self.catalog = Catalog()
        self.pending = None
        self.serial = 0
        self.committing = False
        self.done.connect(self.finish)
        self.timer = QTimer(self)
        self.timer.setInterval(5000)
        self.timer.timeout.connect(self.poll)
        if mode == "add":
            self.form()
        else:
            self.listing()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.LayoutRequest:
            self.fit_timer.start(0)
        return super().eventFilter(obj, event)

    def fit_form(self):
        if self.isMaximized() or self.isFullScreen():
            return
        outer = self.centralWidget().layout()
        width = self.centralWidget().width()
        height = outer.totalHeightForWidth(width)
        body_height = self.layout_.totalHeightForWidth(self.area.width())
        if body_height < 0:
            body_height = self.layout_.sizeHint().height()
        target = height - self.area.sizeHint().height() + body_height
        limit = super().screen().availableGeometry().height() - 90
        self.resize(self.width(), min(target, limit))

    def screen(self, title, caption):
        self.timer.stop()
        for field in ("client", "secret", "token"):
            widget = getattr(self, field, None)
            if widget is not None:
                widget.clear()
                setattr(self, field, None)
        self.serial += 1
        if self.pending:
            self.pending.cancel()
        self.pending = self.after = self.auth = None
        self.committing = False
        container = W.QWidget()
        outer = W.QVBoxLayout(container)
        outer.setContentsMargins(24, 22, 24, 20)
        outer.setSpacing(10)
        logo = W.QLabel()
        logo.setFixedSize(44, 44)
        logo.setPixmap(icon("hi.png").pixmap(QSize(44, 44), self.devicePixelRatioF()))
        logo.setScaledContents(True)
        brand = label("HI Storage Monitor", "brand")
        brand.setSizePolicy(W.QSizePolicy.Expanding, W.QSizePolicy.Preferred)
        outer.addLayout(row(logo, brand))
        divider = W.QFrame()
        divider.setObjectName("metal")
        divider.setFixedHeight(1)
        outer.addWidget(divider)
        outer.addWidget(label(title, "title"))
        outer.addWidget(label(caption, "muted"))
        self.area = area = W.QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(W.QFrame.NoFrame)
        self.body = W.QWidget()
        self.layout_ = W.QVBoxLayout(self.body)
        self.layout_.setContentsMargins(0, 4, 0, 4)
        self.layout_.setSpacing(10)
        self.layout_.setAlignment(Qt.AlignTop)
        area.setWidget(self.body)
        outer.addWidget(area)
        self.message = Notice()
        self.message.setAccessibleName("Estado de la operación")
        outer.addWidget(self.message)
        self.back = button("Cancelar", self.listing)
        outer.addWidget(self.back)
        self.setCentralWidget(container)
        self.body.installEventFilter(self)
        container.installEventFilter(self)
        self.fit_timer.start(0)

    def run(self, work, after, message="Comprobando…", commit=False):
        if self.pending:
            return
        self.serial += 1
        serial = self.serial
        cancel = self.pending = Gio.Cancellable()
        self.after = after
        self.committing = commit
        self.body.setEnabled(False)
        self.back.setEnabled(not commit)
        self.message.setText(message)

        def worker():
            try:
                result, error = work(cancel), ""
            except Failure as exc:
                result, error = None, str(exc)
            except Exception:
                result, error = None, MESSAGES["settings" if commit else "failed"]
            self.done.emit(serial, result, error)

        threading.Thread(target=worker, daemon=True).start()

    def finish(self, serial, result, error):
        if serial != self.serial:
            return
        self.pending = None
        self.committing = False
        self.body.setEnabled(True)
        self.back.setEnabled(True)
        self.message.setStyleSheet("color:#FFAF88" if error else "")
        self.message.setText(error)
        callback, self.after = self.after, None
        if not error:
            callback(result)

    def closeEvent(self, event):
        if self.committing:
            event.ignore()
            return
        if self.pending:
            self.pending.cancel()
        self.auth = None
        super().closeEvent(event)

    def listing(self):
        self.screen("Almacenamientos", "Las unidades locales se detectan automáticamente.")
        self.back.setText("Cerrar")
        self.back.setIcon(icon("close.svg"))
        self.back.clicked.disconnect()
        self.back.clicked.connect(self.close)
        self.layout_.addWidget(button("+ Añadir almacenamiento", self.form, True))
        self.status = {}
        try:
            accounts = self.catalog.read()
        except Exception:
            self.message.setText("No se puede leer el catálogo de cuentas.")
            return
        if not accounts:
            self.layout_.addWidget(label("Aún no hay cuentas remotas. Puedes usar solo los discos locales.", "muted"))
            return
        for a in sorted(accounts.values(), key=lambda x: x.order):
            identity = W.QLabel()
            identity.setFixedSize(26,26)
            identity.setPixmap(icon("drive.png" if a.provider == "google" else "hetzner.png")
                               .pixmap(QSize(26,26), self.devicePixelRatioF()))
            identity.setScaledContents(True)
            title = label(a.name + "  ·  " + PROVIDERS[a.provider][0], "heading")
            title.setSizePolicy(W.QSizePolicy.Expanding, W.QSizePolicy.Preferred)
            self.layout_.addLayout(row(identity,title))
            self.status[a.key] = label("Consultando estado…", "muted")
            self.layout_.addWidget(self.status[a.key])
            self.layout_.addLayout(row(button("Editar", lambda a=a: self.form(a)),
                                       button("Actualizar", lambda a=a: self.action(a, "refresh")),
                                       button("Cancelar consulta", lambda a=a: self.action(a, "cancel"))))
        self.timer.start()
        self.poll()

    def poll(self):
        serial = self.serial
        def display(connection, result):
            if serial != self.serial:
                return
            try:
                data = json.loads(connection.call_finish(result).unpack()[0])
                for item in data["rows"]:
                    if item["key"] in self.status:
                        self.status[item["key"]].setText(item["label"] +
                            ("  ·  " + quantity(item["used"]) + " usados" if item["used"] is not None else ""))
            except Exception:
                self.message.setText("Motor no disponible. Reintentando…")
        try:
            Gio.bus_get_sync(Gio.BusType.SESSION).call(NAME, PATH, NAME, "GetSnapshot", None,
                None, Gio.DBusCallFlags.NONE, 3000, None, display)
        except GLib.Error:
            self.message.setText("Bus de sesión no disponible.")

    def action(self, account, action):
        self.run(lambda c: bus("RemoteAction", account.key, action), lambda _: self.poll())

    def form(self, existing=None):
        self.screen("Editar almacenamiento" if existing else "Añadir almacenamiento",
                    "Elige un proveedor y comprueba la cuota antes de guardar.")
        self.old = existing
        self.provider = W.QComboBox()
        for key, (title, _, _) in PROVIDERS.items():
            self.provider.addItem(icon("drive.png" if key == "google" else "hetzner.png"),
                                  title + ("™" if key == "google" else ""), key)
        self.provider.setIconSize(QSize(22,22))
        self.name = entry("Nombre personalizado")
        self.interval, self.order = W.QSpinBox(), W.QSpinBox()
        self.interval.setSuffix(" min")
        self.order.setRange(0, 9999)
        self.order.setValue(100)
        self.hidden = W.QCheckBox("Ocultar en el widget")
        self.active = W.QCheckBox("Activa")
        self.active.setChecked(True)
        if existing:
            self.provider.setCurrentIndex(self.provider.findData(existing.provider))
            self.provider.setEnabled(False)
            self.name.setText(existing.name)
            self.order.setValue(existing.order)
            self.hidden.setChecked(existing.hidden)
            self.active.setChecked(existing.enabled or not existing.signed)
        self.layout_.addWidget(self.provider)
        self.layout_.addWidget(self.name)
        self.layout_.addLayout(row(label("Intervalo"), self.interval, label("Orden"), self.order))
        self.layout_.addLayout(row(self.active, self.hidden))
        if existing:
            self.layout_.addWidget(button("Guardar preferencias", lambda: self.save(False)))
            self.layout_.addLayout(row(button("Probar conexión", self.test_saved),
                                       button("Cerrar sesión", lambda: self.disconnect_account(False)),
                                       button("Eliminar", lambda: self.disconnect_account(True))))
            self.layout_.addWidget(label("Reconectar o cambiar credenciales", "heading"))
        self.help = label("", "muted")
        self.token = entry("Token de API de solo lectura", True)
        self.client = entry("ID de cliente de escritorio", True)
        self.secret = entry("Secreto del cliente de escritorio", True)
        self.verify = button("Comprobar conexión", self.check, True)
        self.box = W.QComboBox()
        self.box.setVisible(False)
        self.confirm = button("Confirmar y guardar en KWallet", lambda: self.save(True), True)
        self.confirm.setVisible(False)
        for widget in (self.help, self.token, self.client, self.secret, self.verify, self.box, self.confirm):
            self.layout_.addWidget(widget)
        self.provider.currentIndexChanged.connect(self.choose)
        self.box.currentIndexChanged.connect(self.select_box)
        for widget in (self.token, self.client, self.secret):
            widget.textEdited.connect(self.reset_test)
        self.choose()
        if existing:
            self.interval.setValue(existing.interval // 60)

    def reset_test(self):
        self.auth = None
        self.confirm.hide()
        self.box.hide()
        self.message.clear()

    def choose(self):
        self.reset_test()
        for widget in (self.token, self.client, self.secret):
            widget.clear()
        key = self.provider.currentData()
        google = key == "google"
        self.interval.setRange(PROVIDERS[key][1] // 60, 1440)
        self.interval.setValue(self.interval.minimum())
        self.token.setVisible(not google)
        self.client.setVisible(google)
        self.secret.setVisible(google)
        self.verify.setText("Autorizar con Google" if google else "Buscar Storage Boxes")
        self.verify.setIcon(icon("drive.png" if google else "cloud.svg"))
        self.help.setText("Usa tu cliente OAuth de Google Cloud. Se abrirá el navegador. "
                          "La cuota global puede ser compartida por la organización. No introduzcas tu contraseña."
                          if google else "Hetzner Console · Seguridad → Tokens de API → Read. "
                          "Las estadísticas pueden tardar unos diez minutos en cambiar.")

    def check(self):
        self.reset_test()
        if not self.name.text().strip():
            self.message.setText("Escribe un nombre para esta conexión.")
            return
        if self.provider.currentData() == "hetzner":
            token = self.token.text().strip()
            if not token:
                self.message.setText("Introduce el token de lectura.")
                return
            self.run(lambda c: hetzner.boxes(token, c), self.found)
        else:
            client, secret = self.client.text().strip(), self.secret.text().strip()
            if not client.endswith(".apps.googleusercontent.com") or not secret:
                self.message.setText("Revisa el ID y el secreto del cliente OAuth de escritorio.")
                return
            def connect(cancel):
                auth = google_drive.authorize(client, secret, cancel,
                    lambda url: Gio.AppInfo.launch_default_for_uri(url, None))
                return auth, google_drive.quota(auth, cancel)
            self.run(connect, self.checked, "Completa la autorización en el navegador (3 minutos).")

    def found(self, boxes):
        self.box.blockSignals(True)
        self.box.clear()
        self.box.addItem("Selecciona una Storage Box", None)
        for key, name in boxes.items():
            self.box.addItem(name, key)
        self.box.blockSignals(False)
        self.box.show()
        self.box.setFocus()
        if len(boxes) == 1:
            self.box.setCurrentIndex(1)

    def select_box(self):
        self.confirm.hide()
        self.message.clear()
        self.auth = None
        if self.box.currentData() is not None:
            auth = dict(token=self.token.text().strip(), box=self.box.currentData())
            self.run(lambda c: (auth, hetzner.quota(auth, c)), self.checked)

    def checked(self, result):
        self.auth, usage = result
        self.message.setText("Conexión comprobada\n" + summary(usage))
        self.confirm.show()
        self.confirm.setFocus()

    def test_saved(self):
        a = self.old
        self.reset_test()
        def work(cancel):
            Wallet(a.key, cancel, interactive=True)
            return self.catalog.query(a, cancel)
        self.run(work, lambda usage: self.message.setText(summary(usage)))

    def save(self, credentials):
        name = self.name.text().strip()
        if not credentials and self.old and not self.old.signed and self.active.isChecked():
            self.message.setText("Vuelve a conectar la cuenta antes de activarla.")
            return
        if not name or (credentials and not self.auth):
            self.message.setText("Revisa el nombre y la conexión.")
            return
        base = self.old or Account.new(self.provider.currentData(), name)
        changed = replace(base, name=name, order=self.order.value(), hidden=self.hidden.isChecked(),
                          enabled=self.active.isChecked(), interval=self.interval.value()*60,
                          signed=credentials or base.signed, generation=base.generation + int(credentials))
        self.commit(changed, auth=self.auth if credentials else None)

    def confirm_disconnect(self, remove):
        dialog = W.QMessageBox(self)
        dialog.setWindowTitle("HI Storage Monitor")
        dialog.setIconPixmap(icon("hi.png").pixmap(44,44))
        title = "Eliminar conexión" if remove else "Cerrar sesión"
        dialog.setText(title)
        dialog.setInformativeText("¿Borrar los datos de acceso locales" +
                                  (" y la configuración" if remove else "") +
                                  "? Los archivos remotos se conservarán.")
        accept = dialog.addButton(title, W.QMessageBox.AcceptRole)
        reject = dialog.addButton("Cancelar", W.QMessageBox.RejectRole)
        dialog.setDefaultButton(reject)
        dialog.setEscapeButton(reject)
        dialog.exec()
        return dialog.clickedButton() is accept

    def disconnect_account(self, remove):
        if self.confirm_disconnect(remove):
            self.commit(replace(self.old, signed=False, enabled=False, generation=self.old.generation+1),
                        remove=remove, logout=True)

    def commit(self, account, **kwargs):
        def work(cancel):
            self.catalog.commit(account, cancel, **kwargs)
            try:
                bus("AccountsChanged")
                return True
            except GLib.Error:
                return False
        def saved(notified):
            self.listing()
            self.message.setText("Cambios guardados." if notified else
                                 "Guardado. El motor lo leerá al reiniciarse.")
        self.run(work, saved, "Guardando…", True)


STYLE = """
QMainWindow, QMessageBox {background: #0B141E;}
QWidget {background:transparent; color:#F5F7FA; font-size:14px;}
QMainWindow > QWidget {border:1px solid #728494; background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #1C2A36,stop:0.23 #101A24,stop:1 #080F16);}
QLabel#brand {color:#F5F7FA; font-weight:600; font-size:20px; margin-left:7px; padding-left:15px; border-left:1px solid #536274;}
QFrame#metal {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #344454,stop:0.45 #748799,stop:1 #243545);}
QLabel#title {font-size:22px; font-weight:600; color:#FFD34D; padding-top:5px;}
QLabel#heading {font-size:15px; font-weight:600; padding:6px; color:#F5F7FA;}
QLabel#muted {color:#C6CFD9;font-size:15px;}
QLabel#notice {color:#FFD34D; font-weight:500; padding:9px; background:#15212B; border:1px solid #475866; border-radius:9px;}
QPushButton, QLineEdit, QComboBox, QSpinBox {
 background:#14212D; border:1px solid #425365; border-radius:9px; padding:9px; min-height:20px;
 selection-background-color:#405673; selection-color:white;}
QLineEdit {background:#0D1822; padding-left:12px;}
QPushButton {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #1C2D3C,stop:1 #101B26);font-weight:500;}
QPushButton:hover, QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPushButton:focus {border-color:#D7B200;}
QPushButton#primary {color:#FFD34D;border-color:#D7B200; font-weight:600;min-height:24px;}
QPushButton#primary:hover {background:#2B2C23; border-color:#FFD34D;}
QPushButton:pressed {background:#3C3930;}
QComboBox {padding-left:12px;}
QComboBox QAbstractItemView {background:#14212D; border:1px solid #526579; selection-background-color:#273C50;}
QComboBox::drop-down {width:34px;border:none;}
QComboBox::down-arrow {image:url("@/down.svg");width:18px;height:18px;}
QSpinBox {padding-right:26px;}
QSpinBox::up-button, QSpinBox::down-button {width:24px; border:none;}
QSpinBox::up-arrow {image:url("@/up.svg");width:14px;height:14px;}
QSpinBox::down-arrow {image:url("@/down.svg");width:14px;height:14px;}
QCheckBox {spacing:8px; padding:3px;}
QCheckBox::indicator {width:18px; height:18px; border:1px solid #6B8194; border-radius:5px; background:#0D1822;}
QCheckBox::indicator:checked {border-color:#D7B200; image:url("@/save.svg");}
QScrollBar:vertical {width:7px; background:transparent;}
QScrollBar::handle:vertical {background:#516173; border-radius:3px;min-height:26px;}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0;}
QWidget:disabled {color:#899BAC;}
""".replace("@/", ASSETS.as_posix() + "/")


def main():
    app = W.QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window = Manager(sys.argv[1] if len(sys.argv) > 1 else "list")
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
