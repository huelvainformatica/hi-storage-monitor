"""Transporte acotado y errores sin contenido de peticiones ni respuestas."""
import json
from urllib.parse import urlencode

from gi.repository import GLib

MESSAGES = {
    "offline": "Sin conexión. Comprueba la red y vuelve a intentarlo.",
    "invalid": "Credenciales incorrectas. Revisa el token o el cliente OAuth.",
    "denied": "Sin permiso. Revisa el proyecto, la API habilitada y los permisos de lectura.",
    "expired": "Autorización caducada o revocada. Vuelve a conectar la cuenta.",
    "missing": "No hay cajas accesibles. Comprueba el proyecto y el producto.",
    "pending": "El proveedor todavía está preparando el almacenamiento.",
    "incomplete": "El proveedor no ha devuelto una cuota válida.",
    "limited": "Límite de peticiones alcanzado. Espera antes de reintentar.",
    "wallet": "KWallet bloqueado o no disponible. Desbloquéalo y vuelve a intentar.",
    "cancelled": "Operación cancelada.",
    "timeout": "Tiempo de espera agotado.",
    "settings": "No se han podido guardar los ajustes locales.",
    "failed": "No se ha podido completar la operación.",
    "disabled": "Desactivada",
    "updating": "Actualizando…",
    "ok": "Conectado",
}


class Failure(Exception):
    def __init__(self, code, retry=0):
        self.code, self.retry = code, retry
        super().__init__(MESSAGES[code])


def decode(status, raw, retry=""):
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeError):
        data = None
    error = data.get("error") if isinstance(data, dict) else None
    if error == "invalid_grant":
        raise Failure("expired")
    if status == 429 or (status == 403 and isinstance(error, dict) and
                         ("rateLimitExceeded" in str(error) or "userRateLimitExceeded" in str(error))):
        raise Failure("limited", int(retry) if retry and retry.isdecimal() else 300)
    if status in (400, 401):
        raise Failure("invalid")
    if status == 403:
        raise Failure("denied")
    if status == 404:
        raise Failure("missing")
    if status >= 500:
        raise Failure("offline")
    if status != 200 or not isinstance(data, dict):
        raise Failure("incomplete")
    return data


def request(url, cancel, *, bearer=None, form=None):
    import gi
    gi.require_version("Soup", "3.0")
    from gi.repository import Soup
    if cancel.is_cancelled():
        raise Failure("cancelled")
    session = Soup.Session(timeout=15)
    message = Soup.Message.new("POST" if form else "GET", url)
    message.add_flags(Soup.MessageFlags.NO_REDIRECT)
    if bearer:
        if any(c.isspace() or not c.isprintable() for c in bearer):
            raise Failure("invalid")
        message.get_request_headers().replace("Authorization", "Bearer " + bearer)
    if form:
        message.set_request_body_from_bytes("application/x-www-form-urlencoded",
                                            GLib.Bytes.new(urlencode(form).encode()))
    try:
        stream = session.send(message, cancel)
        raw = bytearray()
        while len(raw) <= 2**21:
            chunk = stream.read_bytes(65536, cancel).get_data()
            if not chunk:
                return decode(int(message.get_status()), raw,
                              message.get_response_headers().get_one("Retry-After"))
            raw.extend(chunk)
        raise Failure("incomplete")
    except GLib.Error:
        raise Failure("cancelled" if cancel.is_cancelled() else "offline") from None
    finally:
        session.abort()
