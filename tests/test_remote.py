from dataclasses import replace
import io
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch
from contextlib import redirect_stderr, redirect_stdout

from gi.repository import Gio, GLib

from hi_storage.accounts import Account, Catalog
from hi_storage.model import Usage
from hi_storage.remote import Remotes, State
from hi_storage.providers import hetzner as hz, google_drive as gd
from hi_storage.providers.transport import Failure, decode


class FakeVault:
    items = {}

    def __init__(self, key, cancel, **kw):
        self.key = key

    def write(self, data):
        self.items[self.key] = dict(data)

    def read(self):
        return dict(self.items[self.key])

    def clear(self):
        self.items.pop(self.key, None)


class Accounts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.catalog = Catalog(Path(tmp.name) / "accounts.json")
        self.cancel = Gio.Cancellable()
        self.a = Account.new("google", "Personal")
        self.b = Account.new("hetzner", "Copias")
        self.vault = patch("hi_storage.accounts.Wallet", FakeVault)
        self.vault.start()
        self.addCleanup(self.vault.stop)
        FakeVault.items.clear()

    def save(self, account):
        self.catalog.commit(account, self.cancel, auth={"token": "SYNTHETIC_ONLY", "box": 7})

    def test_create_persist_change_remove(self):
        self.save(self.a)
        self.save(self.b)
        renamed = replace(self.a, name="Otra", hidden=True, order=4, enabled=False)
        self.catalog.commit(renamed, self.cancel)
        self.assertEqual(Catalog(self.catalog.path).read()[self.a.key], renamed)
        self.assertEqual(self.catalog.path.stat().st_mode & 0o777, 0o600)
        self.catalog.commit(renamed, self.cancel, remove=True)
        self.assertEqual(set(self.catalog.read()), {self.b.key})
        self.assertEqual(set(FakeVault.items), {self.b.key})

    def test_two_google_accounts_logout(self):
        other = Account.new("google", "Trabajo")
        self.save(self.a)
        self.save(other)
        self.catalog.commit(replace(self.a, signed=False, enabled=False), self.cancel, logout=True)
        self.assertFalse(self.catalog.read()[self.a.key].signed)
        self.assertEqual(set(FakeVault.items), {other.key})

    def test_wallet_locked(self):
        with patch("hi_storage.accounts.Wallet", side_effect=Failure("wallet")):
            with self.assertRaises(Failure):
                self.save(self.b)
        self.assertFalse(self.catalog.path.exists())

    def test_rollback_new(self):
        with patch("hi_storage.accounts.os.replace", side_effect=OSError):
            with self.assertRaises(OSError):
                self.save(self.b)
        self.assertEqual(FakeVault.items, {})

    def test_no_secrets_in_metadata_output_or_errors(self):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            self.save(self.b)
            r = Remotes(Mock(), self.catalog)
            r.accounts = self.catalog.read()
            r.states[self.b.key] = State(status="invalid")
            with self.assertRaises(Failure) as raised:
                decode(401, b'{"detail":"SYNTHETIC_ONLY"}')
        for s in (output.getvalue(), str(raised.exception), self.catalog.path.read_text(),
                  json.dumps(list(r.rows()))):
            self.assertNotIn("SYNTHETIC_ONLY", s)

    def test_unknown_properties_rejected(self):
        self.catalog.path.write_text('[{"token":"rejected"}]')
        with self.assertRaises(TypeError):
            self.catalog.read()

    def test_minimum_intervals(self):
        for a in (self.a, self.b):
            with self.assertRaises(ValueError):
                replace(a, interval=a.interval-1)

    def test_simultaneous_independent_restart(self):
        self.save(self.a)
        self.save(self.b)
        gate = threading.Event()
        def query(a, c):
            if a == self.a:
                gate.wait(3)
                raise Failure("wallet")
            return Usage(100, 25, 75)
        r = Remotes(Mock(), self.catalog)
        def until(predicate):
            limit = time.monotonic()+3
            while not predicate() and time.monotonic() < limit:
                GLib.MainContext.default().iteration(False)
                time.sleep(.005)
            self.assertTrue(predicate())
        with patch.object(self.catalog, "query", side_effect=query) as mock:
            r.reload()
            r.refresh(manual=True)
            until(lambda: r.states[self.b.key].status == "ok")
            self.assertEqual(r.states[self.a.key].status, "updating")
            gate.set()
            until(lambda: r.states[self.a.key].status == "wallet")
            self.assertEqual(mock.call_count, 2)
            fresh = Remotes(Mock(), Catalog(self.catalog.path))
            with patch.object(fresh.catalog, "query", return_value=Usage(100, 25, 75)):
                fresh.reload()
                until(lambda: all(s.status == "ok" for s in fresh.states.values()))
            self.assertEqual(len(fresh.accounts), 2)

    def test_outage_and_recovery(self):
        r = Remotes(Mock(), self.catalog)
        k = self.a.key
        r.accounts[k] = self.a
        s = r.states[k] = State()
        for code, usage in [("ok", Usage(100,25,75)), ("offline",None), ("ok",Usage(100,95,5))]:
            s.task = Gio.Cancellable()
            r.finish(k,s.task,code,usage,0)
            row = next(r.rows())
            if code == "offline":
                self.assertEqual(row["used"],25)
                self.assertTrue(row["stale"])
        self.assertFalse(row["stale"])
        self.assertEqual(row["color"], "rojo")

    def test_cancel_late_result(self):
        r = Remotes(Mock(), self.catalog)
        k = self.b.key
        r.accounts[k] = self.b
        s = r.states[k] = State(task=self.cancel)
        r.cancel(k)
        r.finish(k,self.cancel,"ok",Usage(100,1,99),0)
        self.assertTrue(self.cancel.is_cancelled())
        self.assertIsNone(s.usage)

    def test_backoff_limit_and_timeout(self):
        r = Remotes(Mock(), self.catalog)
        k = self.a.key
        r.accounts[k] = self.a
        s = r.states[k] = State(task=self.cancel)
        r.deadline(k,self.cancel)
        first = s.due
        s.task = Gio.Cancellable()
        r.finish(k,s.task,"offline",None,0)
        self.assertGreater(s.due,first)
        s.task = Gio.Cancellable()
        r.finish(k,s.task,"limited",None,700)
        r.refresh(manual=True)
        self.assertIsNone(s.task)
        self.assertGreater(s.blocked,time.monotonic()+699)


class Providers(unittest.TestCase):
    def setUp(self):
        self.c = Gio.Cancellable()

    def test_http_errors(self):
        for status, code in [(401,"invalid"),(403,"denied"),(429,"limited"),(503,"offline")]:
            with self.assertRaises(Failure) as error:
                decode(status, b'{}', "120")
            self.assertEqual(error.exception.code,code)

    def test_revoked(self):
        with self.assertRaises(Failure) as error:
            decode(400,b'{"error":"invalid_grant"}')
        self.assertEqual(error.exception.code,"expired")

    def test_multiple_boxes_and_quota(self):
        pages = [dict(storage_boxes=[dict(id=1)],meta=dict(pagination=dict(next_page=2))),
                 dict(storage_boxes=[dict(id=2)]),
                 dict(storage_box=dict(status="active",storage_box_type=dict(size=100),
                                       stats=dict(size=80,size_snapshots=5)))]
        with patch.object(hz,"request",side_effect=pages):
            self.assertEqual(list(hz.boxes("fake", self.c)),[1,2])
            self.assertEqual(hz.quota(dict(token="fake",box=2),self.c),Usage(100,80,20))

    def test_incomplete(self):
        for provider, auth in [(hz,dict(token="fake",box=1)),
                               (gd,dict(access="fake",expires=time.time()+1800))]:
            with patch.object(provider,"request",return_value={}):
                with self.assertRaises(Failure):
                    provider.quota(auth,self.c)

    def test_expired_access_refresh(self):
        auth = dict(client_id="fake",client_secret="dummy",refresh="before",expires=0)
        saved = Mock()
        replies = [dict(access_token="new",refresh_token="rotated"),
                   dict(storageQuota=dict(usage="50",limit="40",usageInDrive="35",usageInDriveTrash="2"))]
        with patch.object(gd,"request",side_effect=replies):
            self.assertEqual(gd.quota(auth,self.c,saved),Usage(40,50,0,35,2))
            saved.assert_called_once()
            self.assertEqual(auth["refresh"],"rotated")

    def test_unlimited(self):
        with patch.object(gd,"request",return_value=dict(storageQuota=dict(usage="5"))):
            u = gd.quota(dict(expires=time.time()+3600,access="fake"),self.c)
        self.assertIsNone(u.total)
        self.assertIsNone(u.available)
        self.assertIsNone(u.percent)
