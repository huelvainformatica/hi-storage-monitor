"""Todas las escrituras y excepciones se ensayan en directorios efímeros."""
import csv
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

from hi_storage.alerts import DEFAULT, silent, transition, notify
from hi_storage.history import History, MIGRATIONS
from hi_storage.trends import trend, GB, DAY
from hi_storage.analysis import graph_data

NOW = 20000*DAY


def reading(used=50, key="a", total=100, status="ok"):
    return dict(key=key,name="Ejemplo",total=total*GB if total else None,
                used=int(used*GB),percent=100*used/total if total else None,
                available=int((total-used)*GB) if total else None,drive=2*GB,trash=GB,
                remote=True,status=status)


def sequence(fn=lambda t: 60+t, days=14):
    return [dict(reading(fn(i/96)),ts=NOW+i*900,step=900)
            for i in range(-days*96,1)]


class Model(unittest.TestCase):
    def test_linear(self):
        a = trend(sequence())
        self.assertAlmostEqual(a["rate"],GB)
        self.assertEqual(a["days"],40)
        self.assertEqual(a["delta"][:2],[GB,7*GB])
        self.assertEqual(trend(sequence(days=7))["days"],40)

    def test_short_and_sparse(self):
        for rows in ([],sequence(days=6),sequence()[::2],sequence()[:-96*10]):
            self.assertIsNone(trend(rows)["days"])

    def test_flat_or_declining(self):
        for speed in (0,-1):
            self.assertIsNone(trend(sequence(lambda t:50+speed*t))["days"])

    def test_rotation(self):
        for period in (2,7):
            self.assertIsNone(trend(sequence(lambda t:50+4*(t%period),30))["days"])

    def test_irregular(self):
        self.assertIsNone(trend(sequence(lambda t:50+t+15*(int(t)%2)))["days"])

    def test_outlier(self):
        rows = sequence()
        rows[-50]["used"] = 97*GB
        self.assertEqual(trend(rows)["days"],40)

    def test_release(self):
        self.assertIsNone(trend(sequence(lambda t:60+t-25*(t>-2)))["days"])

    def test_new_quota(self):
        rows = sequence()
        rows[-1].update(reading(50,total=200))
        self.assertIsNone(trend(rows)["days"])

    def test_no_quota(self):
        rows = sequence()
        for r in rows:
            r.update(total=None,available=None,percent=None)
        self.assertIsNone(trend(rows)["days"])
        self.assertEqual(graph_data(rows,"percent",NOW,7)["count"],0)

    def test_anomaly(self):
        rows = sequence()
        rows[-1]["used"] += 12*GB
        self.assertGreater(trend(rows)["spike"],10*GB)
        self.assertIsNone(trend(sequence(lambda t:50+4*(t%1)))["spike"])

    def test_graph_scale(self):
        g = graph_data(sequence(lambda t:15),"used",NOW,7)
        self.assertLess(g["low"],15)
        self.assertGreater(g["high"],15)
        self.assertEqual(g["count"],673)


class Store(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"hi-storage-monitor/history.sqlite3"
        self.h = History(self.path)
        self.addCleanup(lambda:self.h.db.close())
        self.sent = Mock()

    def put(self,r,ts=NOW,reset=False):
        self.h.record([r],ts,self.sent,reset)

    def test_private(self):
        self.assertEqual(self.path.stat().st_mode & 0o777,0o600)
        self.assertEqual(self.path.parent.stat().st_mode & 0o777,0o700)

    def test_no_rewrites(self):
        self.put(reading())
        count = self.h.db.total_changes
        for t in range(60,900,60):
            self.put(reading(),NOW+t)
        self.assertEqual(self.h.db.total_changes,count)
        self.put(reading(),NOW+900)
        self.assertEqual(self.h.db.total_changes,count+1)

    def test_persistence(self):
        self.put(reading(96))
        self.h.db.close()
        self.h = History(self.path)
        self.put(reading(96),NOW+900)
        self.assertEqual(self.sent.call_count,1)
        self.assertEqual(len(self.h.events("a")),1)

    def test_accounts(self):
        self.h.save("b",DEFAULT|dict(enabled=False))
        self.h.record([reading(75),reading(91,"b")],NOW,self.sent)
        self.assertEqual(self.sent.call_count,1)
        self.assertEqual(self.h.events("b")[0]["muted"],1)
        self.assertEqual(self.h.series("b",7,NOW)[0]["used"],91*GB)

    def test_hysteresis(self):
        for i,v in enumerate((70,69,70,85,95,94,95,67)):
            self.put(reading(v),NOW+i*60)
        self.assertEqual(self.sent.call_count,4)
        self.assertEqual(self.sent.call_args.args[1],"normal")

    def test_silence(self):
        cfg = DEFAULT|dict(quietStart=22,quietEnd=7)
        for hour in (23,4,14):
            self.assertEqual(silent(cfg,datetime(2026,1,1,hour).timestamp()),hour!=14)
        self.assertTrue(silent(DEFAULT|dict(snooze=NOW+60),NOW))

    def test_offline_resume(self):
        r = reading(status="offline")
        self.put(r)
        self.put(r,NOW+3600,True)
        self.sent.assert_not_called()
        self.put(r,NOW+5400)
        self.assertEqual(self.sent.call_args.args[1],"connection")
        self.put(reading(),NOW+5500)
        self.assertEqual(self.sent.call_args.args[1],"online")
        self.assertIsNone(self.h.series("a",7,NOW)[0]["used"])

    def test_usb(self):
        self.put(reading(status="locked")|dict(remote=False))
        self.h.record([],NOW+5000,self.sent)
        self.sent.assert_not_called()

    def test_expired(self):
        self.put(reading(status="expired"))
        self.assertEqual(self.sent.call_args.args[1],"auth")

    def test_limits(self):
        self.h.save("a",DEFAULT|dict(free=60,trash=2))
        self.put(reading()|dict(trash=3*GB))
        self.assertEqual({a.args[1] for a in self.sent.call_args_list},{"free","trash"})

    def test_forecast(self):
        state = {}
        for days,want in [(29,1),(29,0),(6,1),(5,0)]:
            events = transition(state,reading(),dict(days=days,spike=None),DEFAULT,NOW)
            self.assertEqual(len(events),want)

    def test_notification_protocol(self):
        with patch("gi.repository.Gio.bus_get_sync") as session:
            notify("<Unidad>","auth","")
            args = session.return_value.call.call_args.args
            self.assertEqual(args[3],"Notify")
            self.assertIn("&lt;Unidad&gt;",args[4].unpack()[4])
            self.assertEqual(args[4].unpack()[6]["urgency"],1)

    def test_backward_time(self):
        self.put(reading())
        self.put(reading(),NOW-3600)
        self.assertEqual(len(self.h.series("a",7,NOW)),1)

    def test_no_fabricated_rows(self):
        self.put(reading())
        self.put(reading(),NOW+DAY)
        self.assertEqual(len(self.h.series("a",7,NOW+DAY)),2)

    def test_export_clear(self):
        self.put(reading(80))
        path = self.path.with_suffix(".csv")
        self.h.export("a",path)
        with path.open() as f:
            a, = csv.DictReader(f)
        self.assertEqual(int(a["trash"]),GB)
        self.assertNotIn("name",a)
        self.h.clear("a")
        self.assertFalse(self.h.events("a"))
        self.assertFalse(self.h.series("a",7,NOW))

    def test_annual_retention(self):
        with self.h.db:
            self.h.db.executemany("INSERT INTO samples(unit,ts,used,status) VALUES('a',?,?,'ok')",
                                  ((NOW-i*900,i) for i in range(365*96)))
        self.h.maintain(NOW)
        count = self.h.db.execute("SELECT COUNT(*) FROM samples").fetchone()[0]
        self.assertLess(count,25000)
        self.h.save("a",DEFAULT|dict(keep=7))
        self.h.maintain(NOW+DAY)
        self.assertEqual(len(self.h.series("a",365,NOW)),577)

    def test_migration(self):
        self.h.db.execute("DROP TABLE maintenance")
        self.h.db.execute("PRAGMA user_version=1")
        self.h.db.close()
        self.h = History(self.path)
        self.assertEqual(self.h.db.execute("PRAGMA user_version").fetchone()[0],len(MIGRATIONS))

    def test_interruption(self):
        self.put(reading(71))
        self.h.db.execute("DELETE FROM samples")
        self.h.db.close()
        self.h = History(self.path)
        self.assertEqual(len(self.h.series("a",7,NOW)),1)
        self.assertEqual(self.h.db.execute("PRAGMA integrity_check").fetchone()[0],"ok")


class Startup(unittest.TestCase):
    @patch("hi_storage.wallet.time.sleep")
    def test_empty_collection_retry(self, sleep):
        from hi_storage.wallet import Wallet
        w = Wallet.__new__(Wallet)
        w.cancel = Mock()
        w.cancel.is_cancelled.return_value = False
        item = Mock()
        item.get_secret.return_value.get_text.return_value = "{}"
        w.items = Mock(side_effect=[[],[item]])
        self.assertEqual(w.read(),{})
        self.assertEqual(w.items.call_count,2)
        sleep.assert_called_once()

    @patch("hi_storage.wallet.time.sleep")
    def test_empty_collection_not_expired(self,sleep):
        from hi_storage.wallet import Wallet,Failure
        w = Wallet.__new__(Wallet)
        w.cancel = Mock()
        w.cancel.is_cancelled.return_value = False
        w.items = Mock(return_value=[])
        with self.assertRaises(Failure) as err:
            w.read()
        self.assertEqual(err.exception.code,"wallet")
        self.assertEqual(w.items.call_count,3)

    def test_simultaneous_startup(self):
        from concurrent.futures import ThreadPoolExecutor
        import time
        import threading
        from hi_storage.accounts import Catalog
        guard = threading.Lock()
        both = threading.Barrier(2,timeout=2)
        def read():
            self.assertTrue(guard.acquire(blocking=False))
            time.sleep(.025)
            guard.release()
            return {}
        def quota(*args):
            both.wait()
            return True
        with tempfile.TemporaryDirectory() as folder, patch("hi_storage.accounts.Wallet") as wallet, \
                patch.dict("hi_storage.accounts.PROVIDERS",{"google":("Drive",300,quota)}):
            catalog = Catalog(Path(folder)/"dummy")
            wallet.return_value.read.side_effect = read
            with ThreadPoolExecutor(max_workers=2) as pool:
                tasks = [pool.submit(catalog._query,Mock(key=k,provider="google"),Mock()) for k in ("a","b")]
                self.assertTrue(all(t.result() for t in tasks))
