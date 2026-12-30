"""Verificar el retorno OAuth local con navegador y proveedor simulados."""
import base64
import hashlib
from http.client import HTTPConnection
from threading import Thread
from urllib.parse import parse_qs, urlencode, urlsplit
from unittest.mock import patch
from gi.repository import Gio
from hi_storage.providers import google_drive as drive

params = {}
responses = []


def simulate():
    url = urlsplit(params["redirect_uri"][0])
    assert url.hostname == "127.0.0.1"
    for state in ("wrong", params["state"][0]):
        conn = HTTPConnection(url.hostname, url.port, timeout=3)
        conn.request("GET", "/?" + urlencode(dict(code="test", state=state)))
        responses.append(conn.getresponse().status)
        conn.close()


def browser(url):
    params.update(parse_qs(urlsplit(url).query))
    assert params["scope"] == [drive.SCOPE]
    assert "client_secret" not in params
    global worker
    worker = Thread(target=simulate, daemon=True)
    worker.start()
    return True


def token(url, cancel, form):
    assert url == drive.TOKEN
    digest = hashlib.sha256(form["code_verifier"].encode()).digest()
    assert base64.urlsafe_b64encode(digest).decode().rstrip("=") == params["code_challenge"][0]
    return {"access_token": "simulation", "refresh_token": "simulation"}


with patch.object(drive, "request", token):
    drive.authorize("test", "simulation", Gio.Cancellable(), browser)
worker.join(4)
assert responses == [400, 200]
print("OK OAuth local simulado, rechazo de state incorrecto y verificación de PKCE")
