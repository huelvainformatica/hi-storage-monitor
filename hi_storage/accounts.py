"""El catálogo persiste solo metadatos. Cada cuenta tiene una clave aleatoria."""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import fcntl
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import uuid

from .settings import config_path
from .providers import hetzner, google_drive
from .providers.transport import Failure
from .wallet import Wallet

# Serializar solo el acceso inicial a Secret Service, nunca las consultas HTTP.
_wallet_read = threading.Lock()

PROVIDERS = {"hetzner": ("Hetzner Storage Box", 600, hetzner.quota),
             "google": ("Google Drive", 300, google_drive.quota)}


@dataclass(frozen=True)
class Account:
    key: str
    provider: str
    name: str
    interval: int
    order: int = 100
    hidden: bool = False
    enabled: bool = True
    signed: bool = True
    generation: int = 1

    def __post_init__(self):
        if not (re.fullmatch("[a-f0-9]{32}", self.key) and self.provider in PROVIDERS
                and isinstance(self.name, str) and 0 < len(self.name.strip()) <= 64
                and type(self.interval) is int and PROVIDERS[self.provider][1] <= self.interval <= 86400
                and type(self.order) is int and 0 <= self.order <= 9999
                and type(self.generation) is int and self.generation > 0
                and all(type(x) is bool for x in (self.enabled, self.hidden, self.signed))):
            raise ValueError("Cuenta inválida")

    @classmethod
    def new(cls, provider, name):
        return cls(uuid.uuid4().hex, provider, name, PROVIDERS[provider][1])


class Catalog:
    def __init__(self, path=None):
        self.path = path or config_path().with_name("accounts.json")

    def read(self):
        try:
            items = json.loads(self.path.read_text())
        except FileNotFoundError:
            return {}
        rows = [Account(**item) for item in items]
        if len({a.key for a in rows}) != len(rows):
            raise ValueError("Identificador duplicado")
        return {a.key: a for a in rows}

    @contextmanager
    def lock(self):
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        with self.path.with_suffix(".lock").open("a") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            yield

    def commit(self, account, cancel, *, auth=None, remove=False, logout=False):
        with self.lock():
            accounts = self.read()
            old = accounts.get(account.key)
            if old and old.provider != account.provider:
                raise Failure("settings")
            if not old and auth is None:
                raise Failure("settings")
            if remove:
                accounts.pop(account.key, None)
            else:
                accounts[account.key] = account
            with tempfile.NamedTemporaryFile("w", dir=self.path.parent, delete=False) as tmp:
                try:
                    json.dump([asdict(a) for a in accounts.values()], tmp)
                    tmp.close()
                    if auth is not None or ((remove or logout) and old and old.signed):
                        wallet = Wallet(account.key, cancel, interactive=True)
                        if auth is not None:
                            wallet.write(auth)
                        else:
                            wallet.clear()
                    try:
                        os.replace(tmp.name, self.path)
                    except OSError:
                        if not old and auth is not None:
                            wallet.clear()
                        raise
                finally:
                    Path(tmp.name).unlink(missing_ok=True)
            if remove:
                self.path.with_name("." + account.key + ".lock").unlink(missing_ok=True)

    def query(self, account, cancel):
        # Excluir pruebas simultáneas del gestor y renovaciones del motor.
        with self.path.with_name("." + account.key + ".lock").open("a+") as stream:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Failure("updating") from None
            if self.read().get(account.key) != account:
                raise Failure("cancelled")
            return self._query(account, cancel)

    def _query(self, account, cancel):
        with _wallet_read:
            wallet = Wallet(account.key, cancel)
            auth = wallet.read()

        def persist(updated):
            with self.lock():
                if self.read().get(account.key) != account or cancel.is_cancelled():
                    raise Failure("cancelled")
                wallet.write(updated)

        query = PROVIDERS[account.provider][2]
        return query(auth, cancel, persist) if account.provider == "google" else query(auth, cancel)
