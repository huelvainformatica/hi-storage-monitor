"""Prueba de interfaz sin tocar la cartera ni la red de proveedores."""
from pathlib import Path
import time
from unittest.mock import patch
from hi_storage import manager as gui
from hi_storage.model import Usage
from hi_storage.accounts import Catalog

if not (Path.home() / ".hi-private-test").is_file():
    raise SystemExit("Ejecutar mediante tools/isolated.sh")
app = gui.W.QApplication([])
app.setStyle("Fusion")
app.setStyleSheet(gui.STYLE)
window = gui.Manager("add")
window.show()


def wait():
    deadline = time.monotonic() + 4
    while window.pending and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(.01)
    app.processEvents()
    for _ in range(8):
        app.processEvents()
    assert not window.area.verticalScrollBar().maximum() or window.height() >= app.primaryScreen().availableGeometry().height() - 90
    assert not window.pending


with patch("hi_storage.accounts.Wallet") as wallet, patch.object(gui,"bus"), \
     patch.object(gui.hetzner, "boxes", return_value={1:"A",2:"B"}), \
     patch.object(gui.hetzner,"quota",return_value=Usage(100,50,50)), \
     patch.object(gui.google_drive,"authorize",return_value={"access":"simulation"}), \
     patch.object(gui.google_drive,"quota",return_value=Usage(None,20,None,12,2)):
    wait()
    first_height = window.height()
    window.provider.setCurrentIndex(1)
    wait()
    google_height = window.height()
    assert google_height > first_height
    window.check()
    wait()
    assert window.message.isVisible() and window.height() > google_height
    window.provider.setCurrentIndex(0)
    window.check()
    wait()
    window.name.setText("Simulación 1")
    window.token.setText("simulation")
    window.check()
    wait()
    assert window.box.count()==3
    window.box.setCurrentIndex(2)
    wait()
    assert window.auth["box"]==2
    window.back.click()
    wait()
    assert not wallet.called and not Catalog().read()
    window.form()
    window.provider.setCurrentIndex(1)
    window.name.setText("Simulación 2")
    window.client.setText("test.apps.googleusercontent.com")
    window.secret.setText("simulation")
    window.check()
    wait()
    assert "Sin límite" in window.message.text()
    assert window.confirm.isVisible() and window.height() > google_height
    window.save(True)
    wait()
    assert wallet.return_value.write.called
    a, = Catalog().read().values()
    assert a.provider=="google"
    window.status[a.key].setText("Sin conexión · Simulación")
    wait()
    window.form(a)
    wait()
    window.name.setText("Simulación 3")
    window.save(False)
    wait()
    assert Catalog().read()[a.key].name=="Simulación 3"
    window.form(Catalog().read()[a.key])
    def cancel_dialog():
        box = app.activeModalWidget()
        box.reject()
    gui.QTimer.singleShot(200,cancel_dialog)
    window.disconnect_account(True)
    assert Catalog().read()
    with patch.object(window, "confirm_disconnect", return_value=True):
        window.disconnect_account(True)
        wait()
    assert not Catalog().read() and wallet.return_value.clear.called
print("OK selección, cancelación, comprobación, alta, cambio y baja en Qt con dobles")
