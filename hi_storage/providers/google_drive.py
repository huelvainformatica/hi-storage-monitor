"""Google Drive v3. Cuota global y desgloses, sin consultas de archivos."""
import base64
import hashlib
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

from .transport import Failure, request

from ..model import Sample, Usage


def parse_quota(quota):
    def number(key):
        value = quota.get(key)
        if value is None:
            return None
        if not isinstance(value, str) or not value.isascii() or not value.isdecimal():
            raise ValueError("Cuota inválida")
        return int(value)

    total, used = number("limit"), number("usage")
    if used is None:
        raise ValueError("Falta el consumo global")
    return Usage(total, used, max(0, total - used) if total is not None else None,
                 number("usageInDrive"), number("usageInDriveTrash"))


class GoogleDrive:
    interval = 300

    def read(self):
        return [Sample("google", "sin_configurar")]


SCOPE = "https://www.googleapis.com/auth/drive.metadata.readonly"
TOKEN = "https://oauth2.googleapis.com/token"
ABOUT = "https://www.googleapis.com/drive/v3/about?fields=storageQuota(limit,usage,usageInDrive,usageInDriveTrash)"


def authorize(client_id, client_secret, cancel, launch):
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    answer = []

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def setup(self):
            self.request.settimeout(2)
            super().setup()

        def do_GET(self):
            parsed = urlsplit(self.path)
            query = parse_qs(parsed.query)
            if (self.headers.get("Host") != address or parsed.path != "/" or
                    query.get("state") != [state]):
                self.send_error(400)
                return
            answer.append(query.get("code", [None])[0])
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(b"HI Storage Monitor. Vuelve a la aplicacion.")

    class Receiver(HTTPServer):
        def handle_error(self, *args):
            pass

    with Receiver(("127.0.0.1", 0), Callback) as server:
        server.timeout = .25
        address = f"127.0.0.1:{server.server_port}"
        redirect = f"http://{address}/"
        params = dict(client_id=client_id, redirect_uri=redirect, response_type="code",
                      scope=SCOPE, state=state, access_type="offline", prompt="consent select_account",
                      code_challenge_method="S256", code_challenge=challenge)
        if not launch("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)):
            raise Failure("failed")
        deadline = time.monotonic() + 180
        while not answer:
            if cancel.is_cancelled():
                raise Failure("cancelled")
            if time.monotonic() >= deadline:
                raise Failure("timeout")
            server.handle_request()
    if not answer[0]:
        raise Failure("denied")
    auth = dict(client_id=client_id, client_secret=client_secret)
    renew(auth, cancel, grant_type="authorization_code", code=answer[0],
          redirect_uri=redirect, code_verifier=verifier)
    return auth


def renew(auth, cancel, **grant):
    form = dict(client_id=auth["client_id"], client_secret=auth["client_secret"])
    form.update(grant or dict(grant_type="refresh_token", refresh_token=auth["refresh"]))
    reply = request(TOKEN, cancel, form=form)
    refresh = reply.get("refresh_token") or auth.get("refresh")
    if not refresh or not reply.get("access_token"):
        raise Failure("expired")
    if SCOPE not in reply.get("scope", SCOPE).split():
        raise Failure("denied")
    auth.update(access=reply["access_token"], refresh=refresh,
                expires=time.time() + int(reply.get("expires_in", 3600)))


def quota(auth, cancel, persist=None):
    for attempt in range(2):
        if attempt or auth.get("expires", 0) <= time.time() + 60:
            renew(auth, cancel)
            if persist:
                persist(auth)
        try:
            data = request(ABOUT, cancel, bearer=auth["access"])
            return parse_quota(data["storageQuota"])
        except Failure as exc:
            if exc.code != "invalid":
                raise
            if attempt:
                raise Failure("expired") from None
        except (ValueError, KeyError, AttributeError, TypeError):
            raise Failure("incomplete") from None
