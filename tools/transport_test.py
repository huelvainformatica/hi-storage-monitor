"""Simulación HTTP en bucle local para verificar el transporte libsoup."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from unittest.mock import patch
from gi.repository import Gio
from hi_storage.providers import hetzner, google_drive
from hi_storage.providers.transport import Failure, request


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body, status=200):
        self.send_response(status)
        if status == 302:
            self.send_header("Location", "/blocked")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/redirect":
            self.send(b"",302)
        elif self.path == "/boxes/1":
            self.send(b'{"storage_box":{"status":"active","storage_box_type":{"size":100},"stats":{"size":60}}}')
        elif self.path == "/about":
            self.send(b'{"storageQuota":{"limit":"10","usage":"3","usageInDrive":"2"}}')
        else:
            self.send(b"{}", 404)

    def do_POST(self):
        assert self.path == "/token"
        assert b"grant_type=refresh_token" in self.rfile.read(int(self.headers["Content-Length"]))
        self.send(b'{"access_token":"simulation","expires_in":3600}')


with HTTPServer(("127.0.0.1", 0), Stub) as server:
    base = f"http://127.0.0.1:{server.server_port}"
    Thread(target=server.serve_forever,daemon=True).start()
    c = Gio.Cancellable()
    with patch.object(hetzner, "BASE", base + "/boxes"):
        assert hetzner.quota(dict(box=1,token="simulation"),c).percent == 60
    with patch.object(google_drive,"ABOUT",base+"/about"), patch.object(google_drive,"TOKEN",base+"/token"):
        assert google_drive.quota(dict(client_id="test",client_secret="test",refresh="simulation"),c).percent == 30
    try:
        request(base+"/redirect", c)
    except Failure as exc:
        assert exc.code == "incomplete"
    else:
        raise AssertionError("Redirección inesperada")
    server.shutdown()
print("OK libsoup local: cuotas, renovación y bloqueo de redirección")
