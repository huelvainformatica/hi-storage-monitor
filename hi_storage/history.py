"""Repositorio privado. Cada hilo abre su propia conexión."""
import csv
from datetime import datetime
import json
import os
from pathlib import Path
import sqlite3
import time

from .alerts import DEFAULT, silent, transition, notify
from .trends import DAY, trend

FIELDS = ("total","used","available","percent","drive","trash")
MIGRATIONS = [
    """CREATE TABLE samples(unit TEXT,ts INTEGER,status TEXT,total INTEGER,used INTEGER,
       available INTEGER,percent REAL,drive INTEGER,trash INTEGER,step INTEGER DEFAULT 900,
       PRIMARY KEY(unit,ts)) WITHOUT ROWID;
       CREATE INDEX age ON samples(ts);
       CREATE TABLE settings(unit TEXT PRIMARY KEY, data TEXT);
       CREATE TABLE states(unit TEXT PRIMARY KEY, data TEXT);
       CREATE TABLE events(unit TEXT,ts INTEGER,kind TEXT,detail TEXT,muted INTEGER);
       CREATE INDEX timeline ON events(unit,ts);""",
    """CREATE TABLE maintenance(day INTEGER);
       INSERT INTO maintenance VALUES(-1);"""
]


def location():
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home()/".local/state")
    if (not base.is_absolute() or base.resolve().is_relative_to(Path(__file__).resolve().parents[1])
            or base.resolve().is_relative_to((Path.home()/"sincronizacion").resolve())):
        raise ValueError("Directorio de estado inválido")
    return base/"hi-storage-monitor"/"history.sqlite3"


class History:
    def __init__(self, path=None):
        path = path or location()
        path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError("Ruta no privada")
        if path.parent.name == "hi-storage-monitor":
            path.parent.chmod(0o700)
        if not path.exists():
            path.touch(mode=0o600, exist_ok=True)
        if path.stat().st_mode & 0o077:
            path.chmod(0o600)
        self.db = sqlite3.connect(path,timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA busy_timeout=5000")
        with self.db:
            version = self.db.execute("PRAGMA user_version").fetchone()[0]
            if version > len(MIGRATIONS):
                raise ValueError("Versión de histórico más reciente")
            if version < len(MIGRATIONS):
                self.db.execute("BEGIN IMMEDIATE")
                version = self.db.execute("PRAGMA user_version").fetchone()[0]
                for i, sql in enumerate(MIGRATIONS[version:],version+1):
                    for statement in sql.split(";"):
                        if statement.strip():
                            self.db.execute(statement)
                    self.db.execute(f"PRAGMA user_version={i}")

    def read(self, table, key):
        row = self.db.execute(f"SELECT data FROM {table} WHERE unit=?", (key,)).fetchone()
        return json.loads(row[0]) if row else {}

    def config(self, key):
        return DEFAULT | self.read("settings",key)

    def save(self,key,cfg):
        if not (1 <= cfg["low"] < cfg["high"] < cfg["critical"] <= 100 and
                7 <= cfg["keep"] <= 3650 and cfg["sensitivity"] in (1,2,3)):
            raise ValueError("Umbrales o retención inválidos")
        with self.db:
            self.db.execute("REPLACE INTO settings VALUES(?,?)",(key,json.dumps(cfg)))

    def series(self,key,days,now):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM samples WHERE unit=? AND ts BETWEEN ? AND ? ORDER BY ts",
            (key,now-days*DAY,now))]

    def events(self,key):
        return self.db.execute("SELECT * FROM events WHERE unit=? ORDER BY ts DESC LIMIT 200",
                               (key,)).fetchall()

    def clear(self,key):
        with self.db:
            for table in ("samples","events"):
                self.db.execute(f"DELETE FROM {table} WHERE unit=?", (key,))

    def export(self,key,path):
        with open(path,"x",encoding="utf-8",newline="",opener=lambda p,f: os.open(p,f,0o600)) as stream:
            writer = csv.writer(stream)
            rows = self.db.execute("SELECT * FROM samples WHERE unit=? ORDER BY ts",(key,))
            writer.writerow([d[0] for d in rows.description])
            writer.writerows(rows)

    def maintain(self,now):
        day = now//DAY
        if self.db.execute("SELECT day FROM maintenance").fetchone()[0] == day:
            return
        with self.db:
            for key, in self.db.execute("SELECT unit FROM samples UNION SELECT unit FROM events").fetchall():
                cutoff = now-self.config(key)["keep"]*DAY
                for table in ("samples","events"):
                    self.db.execute(f"DELETE FROM {table} WHERE unit=? AND ts<?",(key,cutoff))
            # Conservar cierres horarios reales, extremos y todas las interrupciones.
            stop = (day-31)*DAY
            self.db.execute("""WITH ranked AS MATERIALIZED (
              SELECT unit,ts,used,
                row_number() OVER (PARTITION BY unit,ts/3600 ORDER BY ts DESC) AS closing,
                row_number() OVER (PARTITION BY unit,ts/3600 ORDER BY used,ts) AS lowest,
                row_number() OVER (PARTITION BY unit,ts/3600 ORDER BY used DESC,ts) AS highest,
                count(used) OVER (PARTITION BY unit,ts/3600) AS coverage,
                max(trash) OVER (PARTITION BY unit,ts/3600) AS top_trash,
                min(trash) OVER (PARTITION BY unit,ts/3600) AS low_trash, trash
              FROM samples WHERE step=900 AND ts<?)
              DELETE FROM samples WHERE (unit,ts) IN (
                SELECT unit,ts FROM ranked WHERE coverage=4 AND used IS NOT NULL
                  AND closing>1 AND lowest>1 AND highest>1
                  AND (trash IS NULL OR top_trash=low_trash OR trash NOT IN (top_trash,low_trash)))""", (stop,))
            self.db.execute("""UPDATE samples SET step=3600 WHERE step=900 AND ts<?
                AND (unit,ts/3600) IN (SELECT unit,ts/3600 FROM samples WHERE step=900 AND ts<?
                GROUP BY unit,ts/3600 HAVING count(used)>=2 AND count(used)=count(*))""",(stop,stop))
            self.db.execute("UPDATE maintenance SET day=?",(day,))

    def record(self,rows,now=None,send=notify,reset=False):
        now = int(time.time()) if now is None else now
        self.maintain(now)
        pending = []
        with self.db:
            if reset:
                self.db.execute("UPDATE states SET data=json_remove(data,'$.lost') WHERE json_type(data,'$.lost') IS NOT NULL")
            for r in rows:
                if r["status"] == "updating":
                    continue
                key = r["key"]
                cfg = self.config(key)
                old = self.read("states",key)
                state = old.copy()
                ok = r["status"]=="ok"
                ts = int(datetime.fromisoformat(r["last"]).timestamp()) if ok and r.get("last") else now
                if ok and (r.get("stale") or ts>now+5):
                    continue
                previous = self.db.execute("SELECT ts,status FROM samples WHERE unit=? ORDER BY ts DESC LIMIT 1",
                                           (key,)).fetchone()
                stats = None
                if not previous or (ts>previous[0] and (ts//900 != previous[0]//900 or previous[1]!=r["status"])):
                    values = [r.get(k) if ok else None for k in FIELDS]
                    self.db.execute("INSERT INTO samples VALUES(?,?,?,?,?,?,?,?,?,900)",
                                    (key,ts,r["status"],*values))
                    if ok and previous and cfg["enabled"]:
                        stats = trend(self.series(key,31,ts),cfg["sensitivity"])
                for event,detail in transition(state,r,stats,cfg,now):
                    muted = silent(cfg,now)
                    self.db.execute("INSERT INTO events VALUES(?,?,?,?,?)",(key,now,event,detail,muted))
                    if not muted:
                        pending.append((r["name"],event,detail))
                if state != old:
                    self.db.execute("REPLACE INTO states VALUES(?,?)",(key,json.dumps(state)))
        for args in pending:
            send(*args)
