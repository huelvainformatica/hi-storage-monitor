"""Planificador por cuenta. Solo el bucle GLib publica cambios de estado."""
from dataclasses import dataclass
from datetime import datetime, timezone
import threading
import time

from gi.repository import Gio, GLib

from .accounts import Catalog, PROVIDERS
from .model import Sample
from .providers.transport import Failure, MESSAGES


@dataclass
class State:
    status: str = "updating"
    last: datetime | None = None
    usage: object = None
    due: float = 0
    blocked: float = 0
    failures: int = 0
    task: object = None


class Remotes:
    def __init__(self, publish, catalog=None):
        self.publish = publish
        self.catalog = catalog or Catalog()
        self.accounts = {}
        self.states = {}
        self.error = ""

    def reload(self):
        try:
            new = self.catalog.read()
        except (ValueError, TypeError, OSError, KeyError):
            self.error = "No se puede leer el catálogo remoto"
            return
        self.error = ""
        for key, old in self.accounts.items():
            if new.get(key) != old:
                self.cancel(key)
                if key not in new or new[key].generation != old.generation:
                    self.states.pop(key)
        for key, account in new.items():
            state = self.states.setdefault(key, State())
            if not account.signed or not account.enabled:
                state.status = "disabled" if account.signed else "expired"
            elif self.accounts.get(key) != account:
                state.due = 0
        self.accounts = new
        self.refresh()
        self.publish()

    def cancel(self, key):
        state = self.states.get(key)
        if state and state.task:
            state.task.cancel()
            state.task = None
            state.status = "cancelled"
            state.due = time.monotonic() + self.accounts[key].interval

    def refresh(self, key=None, manual=False):
        now = time.monotonic()
        changed = False
        for ident, account in self.accounts.items():
            state = self.states[ident]
            if ((key and key != ident) or not account.enabled or not account.signed or state.task
                    or now < state.blocked or (not manual and now < state.due)):
                continue
            state.task = Gio.Cancellable()
            state.status = "updating"
            changed = True
            GLib.timeout_add_seconds(30, self.deadline, ident, state.task)
            threading.Thread(target=self.worker, args=(account, state.task), daemon=True).start()
        if changed:
            self.publish()
        return True

    def worker(self, account, task):
        try:
            usage = self.catalog.query(account, task)
            result = ("ok", usage, 0)
        except Failure as exc:
            result = (exc.code, None, exc.retry)
        except Exception:
            result = ("failed", None, 0)
        GLib.idle_add(self.finish, account.key, task, *result)

    def deadline(self, key, task):
        if key in self.states and self.states[key].task is task:
            task.cancel()
            self.finish(key, task, "timeout", None, 0)
        return False

    def finish(self, key, task, status, usage, retry):
        state = self.states.get(key)
        if not state or state.task is not task:
            return False
        state.task = None
        state.status = status
        account = self.accounts[key]
        now = time.monotonic()
        if usage is not None:
            state.usage = usage
            state.last = datetime.now(timezone.utc)
            state.failures = 0
            state.due = now + account.interval
            state.blocked = now + 10
        else:
            state.failures = min(state.failures + 1, 8)
            delay = min(3600, 30 * 2 ** (state.failures - 1))
            if status in ("invalid", "denied", "expired", "missing"):
                delay = float("inf")
            if status == "limited":
                state.blocked = now + max(retry, account.interval, delay)
            state.due = max(now + delay, state.blocked)
        self.publish()
        return False

    def rows(self):
        now = datetime.now(timezone.utc)
        for key, a in self.accounts.items():
            s = self.states[key]
            u = s.usage
            sample = Sample(key, s.status, u, last_success=s.last)
            yield dict(key=key, remote=True, name=a.name, medium=PROVIDERS[a.provider][0],
                       order=a.order, hidden=a.hidden, status=s.status, label=MESSAGES[s.status],
                       color=sample.color(), stale=sample.stale(now, a.interval),
                       last=s.last.isoformat() if s.last else "", total=u.total if u else None,
                       used=u.used if u else None, available=u.available if u else None,
                       percent=u.percent if u else None, drive=u.drive if u else None,
                       trash=u.trash if u else None, model="", filesystem="", encrypted=False)
