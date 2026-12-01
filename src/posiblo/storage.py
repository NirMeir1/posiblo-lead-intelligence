import json
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from .excel_reader import Entry
from .models import now

DDL = """
CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY, created TEXT NOT NULL, updated TEXT NOT NULL,
  input TEXT NOT NULL, mode INTEGER NOT NULL, state TEXT NOT NULL, refresh INTEGER NOT NULL,
  snapshot TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS businesses (
  id INTEGER PRIMARY KEY, identity TEXT NOT NULL UNIQUE, canonical_url TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS aliases (
  url TEXT PRIMARY KEY, business_id INTEGER NOT NULL REFERENCES businesses(id)
);
CREATE TABLE IF NOT EXISTS inputs (
  run_id TEXT NOT NULL REFERENCES runs(id), row_number INTEGER NOT NULL,
  name TEXT NOT NULL, original_url TEXT NOT NULL, url TEXT NOT NULL, error TEXT NOT NULL,
  business_id INTEGER REFERENCES businesses(id), duplicate INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(run_id,row_number)
);
CREATE INDEX IF NOT EXISTS input_identity ON inputs(run_id,business_id,row_number);
CREATE TABLE IF NOT EXISTS results (
  id INTEGER PRIMARY KEY, business_id INTEGER NOT NULL REFERENCES businesses(id),
  stage INTEGER NOT NULL, created TEXT NOT NULL, version TEXT NOT NULL, document TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS results_lookup ON results(business_id,stage,version,id DESC);
CREATE TABLE IF NOT EXISTS checkpoints (
  run_id TEXT NOT NULL, row_number INTEGER NOT NULL, stage INTEGER NOT NULL, state TEXT NOT NULL,
  result_id INTEGER REFERENCES results(id), updated TEXT NOT NULL,
  PRIMARY KEY(run_id,row_number,stage),
  FOREIGN KEY(run_id,row_number) REFERENCES inputs(run_id,row_number)
);
CREATE TABLE IF NOT EXISTS errors (
  id INTEGER PRIMARY KEY, run_id TEXT NOT NULL, row_number INTEGER NOT NULL, stage INTEGER NOT NULL,
  created TEXT NOT NULL, code TEXT NOT NULL, detail TEXT NOT NULL,
  FOREIGN KEY(run_id,row_number) REFERENCES inputs(run_id,row_number)
);
CREATE TABLE IF NOT EXISTS sources (
  id INTEGER PRIMARY KEY, result_id INTEGER NOT NULL REFERENCES results(id),
  source_key TEXT NOT NULL, url TEXT NOT NULL, document TEXT NOT NULL, UNIQUE(result_id,source_key)
);
CREATE TABLE IF NOT EXISTS opportunities (
  id INTEGER PRIMARY KEY, result_id INTEGER NOT NULL REFERENCES results(id),
  opportunity_key TEXT NOT NULL, document TEXT NOT NULL, UNIQUE(result_id,opportunity_key)
);
CREATE TABLE IF NOT EXISTS evidence_references (
  opportunity_id INTEGER NOT NULL REFERENCES opportunities(id),
  source_id INTEGER NOT NULL REFERENCES sources(id), PRIMARY KEY(opportunity_id,source_id)
);
CREATE TABLE IF NOT EXISTS scores (
  result_id INTEGER PRIMARY KEY REFERENCES results(id), document TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS contacts (
  id INTEGER PRIMARY KEY, result_id INTEGER NOT NULL REFERENCES results(id),
  source_id INTEGER NOT NULL REFERENCES sources(id), kind TEXT NOT NULL, value TEXT NOT NULL,
  document TEXT NOT NULL, UNIQUE(result_id,kind,value)
);
CREATE TABLE IF NOT EXISTS cache (
  cache_key TEXT PRIMARY KEY, retrieved_at TEXT NOT NULL, document TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS research (
  run_id TEXT NOT NULL, row_number INTEGER NOT NULL, stage INTEGER NOT NULL,
  created TEXT NOT NULL, document TEXT NOT NULL, PRIMARY KEY(run_id,row_number,stage),
  FOREIGN KEY(run_id,row_number,stage) REFERENCES checkpoints(run_id,row_number,stage)
);
"""


def encode(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def fresh(stamp: str, days: int) -> bool:
    return datetime.fromisoformat(stamp) > datetime.now(timezone.utc) - timedelta(days=days)


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1, 2):
                raise ValueError(f"Unsupported database version {version}")
            if version < 2:
                connection.executescript("BEGIN IMMEDIATE; " + DDL + " PRAGMA user_version=2; COMMIT;")

    @contextmanager
    def db(self):
        with closing(sqlite3.connect(self.path, timeout=20)) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA journal_mode=WAL")
            with connection:
                yield connection

    def create(self, entries: list[Entry], label: str, mode: int, refresh: bool, snapshot: dict) -> str:
        run_id, stamp = uuid4().hex, now()
        with self.db() as connection:
            connection.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?)",
                               (run_id, stamp, stamp, label, mode, "PENDING", refresh, encode(snapshot)))
            for entry in entries:
                connection.execute("""INSERT INTO inputs(run_id,row_number,name,original_url,url,error)
                                      VALUES (:run_id,:row_number,:name,:original_url,:url,:error)""",
                                   {"run_id": run_id, **asdict(entry)})
                if entry.url:
                    connection.execute("INSERT INTO checkpoints VALUES (?,?,?,?,?,?)",
                                       (run_id, entry.row_number, 1, "PENDING", None, stamp))
        return run_id

    def run(self, run_id: str | None = None):
        with self.db() as db:
            if run_id:
                row = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
            else:
                row = db.execute("SELECT * FROM runs ORDER BY created DESC LIMIT 1").fetchone()
            if row is None:
                raise ValueError("Run not found")
            return dict(row)

    def runs(self):
        with self.db() as db:
            return [dict(row) for row in db.execute(
                "SELECT id,created,updated,input,mode,state FROM runs ORDER BY created DESC")]

    def set_run(self, run_id: str, state: str):
        with self.db() as db:
            db.execute("UPDATE runs SET state=?,updated=? WHERE id=?", (state, now(), run_id))

    def rows(self, run_id: str):
        with self.db() as db:
            return [dict(row) for row in db.execute(
                """SELECT i.*, c1.state AS state1, c1.result_id AS result1,
                          c2.state AS state2, c2.result_id AS result2
                   FROM inputs i LEFT JOIN checkpoints c1 ON c1.run_id=i.run_id
                      AND c1.row_number=i.row_number AND c1.stage=1
                   LEFT JOIN checkpoints c2 ON c2.run_id=i.run_id
                      AND c2.row_number=i.row_number AND c2.stage=2
                   WHERE i.run_id=? ORDER BY i.row_number""", (run_id,))]

    def identify(self, run_id: str, row_number: int, original: str, canonical: str, identity: str) -> tuple[int, bool]:
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT business_id FROM aliases WHERE url IN (?,?) ORDER BY url=? DESC",
                                  (original, canonical, canonical)).fetchone()
            if existing:
                business_id = existing[0]
            else:
                db.execute("INSERT OR IGNORE INTO businesses(identity,canonical_url) VALUES (?,?)", (identity, canonical))
                business_id = db.execute("SELECT id FROM businesses WHERE identity=?", (identity,)).fetchone()[0]
            for alias in {original, canonical}:
                db.execute("""INSERT INTO aliases VALUES (?,?) ON CONFLICT(url) DO UPDATE
                              SET business_id=excluded.business_id""", (alias, business_id))
            duplicate = db.execute("""SELECT 1 FROM inputs WHERE run_id=? AND business_id=? AND row_number<?
                                      LIMIT 1""", (run_id, business_id, row_number)).fetchone() is not None
            db.execute("UPDATE inputs SET business_id=?,duplicate=? WHERE run_id=? AND row_number=?",
                       (business_id, duplicate, run_id, row_number))
            if duplicate:
                self._state(db, run_id, row_number, 1, "COMPLETED")
            return business_id, duplicate

    def alias(self, url: str):
        with self.db() as db:
            return db.execute("""SELECT b.id,b.canonical_url FROM aliases a
                               JOIN businesses b ON a.business_id=b.id WHERE a.url=?""", (url,)).fetchone()

    def is_duplicate(self, run_id: str, row_number: int) -> bool:
        with self.db() as db:
            return bool(db.execute("SELECT duplicate FROM inputs WHERE run_id=? AND row_number=?",
                                   (run_id, row_number)).fetchone()[0])

    @staticmethod
    def _state(db, run_id, row_number, stage, state, result_id=None):
        db.execute("""INSERT INTO checkpoints VALUES (?,?,?,?,?,?)
                      ON CONFLICT(run_id,row_number,stage) DO UPDATE SET state=excluded.state,
                      result_id=excluded.result_id,updated=excluded.updated""",
                   (run_id, row_number, stage, state, result_id, now()))

    def state(self, run_id, row_number, stage, state):
        with self.db() as db:
            self._state(db, run_id, row_number, stage, state)

    def failure(self, run_id, row_number, stage, state, code, detail):
        with self.db() as db:
            db.execute("INSERT INTO errors(run_id,row_number,stage,created,code,detail) VALUES (?,?,?,?,?,?)",
                       (run_id, row_number, stage, now(), code, detail))
            self._state(db, run_id, row_number, stage, state)

    def errors(self, run_id):
        with self.db() as db:
            return [dict(row) for row in db.execute("SELECT * FROM errors WHERE run_id=? ORDER BY id", (run_id,))]

    def reusable(self, business_id, stage, version, days, source_days, contact_days):
        with self.db() as db:
            row = db.execute("""SELECT id,created,document FROM results
                             WHERE business_id=? AND stage=? AND version=? ORDER BY id DESC LIMIT 1""",
                             (business_id, stage, version)).fetchone()
        if row and fresh(row["created"], days):
            document = json.loads(row["document"])
            if not all(fresh(source["retrieved_at"], source_days) for source in document["sources"]):
                return None
            cited = {contact["source_id"] for contact in document.get("contacts", [])}
            if any(source["source_id"] in cited and not fresh(source["retrieved_at"], contact_days)
                   for source in document["sources"]):
                return None
            if document.get("classification") == "UNCERTAIN" and document.get("accessibility") != "ACCESSIBLE":
                return None
            return row["id"]

    def result(self, result_id):
        if result_id is None:
            return None
        with self.db() as db:
            row = db.execute("SELECT document FROM results WHERE id=?", (result_id,)).fetchone()
            return json.loads(row[0])

    def saved_research(self, run_id, row_number, stage, days):
        with self.db() as db:
            row = db.execute("SELECT created,document FROM research WHERE run_id=? AND row_number=? AND stage=?",
                             (run_id, row_number, stage)).fetchone()
        if row and fresh(row["created"], days):
            return json.loads(row["document"])

    def save_research(self, run_id, row_number, stage, document):
        with self.db() as db:
            db.execute("""INSERT INTO research VALUES (?,?,?,?,?)
                          ON CONFLICT(run_id,row_number,stage) DO UPDATE SET
                          document=excluded.document,created=excluded.created""",
                       (run_id, row_number, stage, now(), encode(document)))

    def finish(self, run_id, row_number, stage, business_id, version, document=None, result_id=None):
        with self.db() as db:
            if result_id is None:
                stamp = now()
                document = {**document, "business_id": business_id, "researched_at": stamp}
                result_id = db.execute(
                    "INSERT INTO results(business_id,stage,created,version,document) VALUES (?,?,?,?,?)",
                    (business_id, stage, stamp, version, encode(document))).lastrowid
                source_rows = {}
                for source in document["sources"]:
                    key = source["source_id"]
                    source_rows[key] = db.execute(
                        "INSERT INTO sources(result_id,source_key,url,document) VALUES (?,?,?,?)",
                        (result_id, key, source["url"], encode(source))).lastrowid
                for item in document.get("opportunities", []):
                    op_id = db.execute(
                        "INSERT INTO opportunities(result_id,opportunity_key,document) VALUES (?,?,?)",
                        (result_id, item["opportunity_id"], encode(item))).lastrowid
                    refs = set(item["source_ids"])
                    for claim in item["gap_evidence"] + item["contradictory_evidence"] + item["existing_technology"]:
                        refs.update(claim["source_ids"])
                    db.executemany("INSERT INTO evidence_references VALUES (?,?)",
                                   [(op_id, source_rows[ref]) for ref in sorted(refs)])
                if "score" in document:
                    db.execute("INSERT INTO scores VALUES (?,?)", (result_id, encode(document["score"])))
                for item in document.get("contacts", []):
                    db.execute("INSERT INTO contacts(result_id,source_id,kind,value,document) VALUES (?,?,?,?,?)",
                               (result_id, source_rows[item["source_id"]], item["kind"], item["value"], encode(item)))
            self._state(db, run_id, row_number, stage, "COMPLETED", result_id)
            if stage == 1:
                result = document or json.loads(db.execute("SELECT document FROM results WHERE id=?",
                                                           (result_id,)).fetchone()[0])
                mode = db.execute("SELECT mode FROM runs WHERE id=?", (run_id,)).fetchone()[0]
                if mode == 2 and result["classification"] == "RELEVANT":
                    self._state(db, run_id, row_number, 2, "PENDING")
        return result_id

    def cache_get(self, key, days):
        with self.db() as db:
            row = db.execute("SELECT * FROM cache WHERE cache_key=?", (key,)).fetchone()
        if row and fresh(row["retrieved_at"], days):
            return json.loads(row["document"])

    def cache_put(self, key, data, stamp):
        with self.db() as db:
            db.execute("""INSERT INTO cache VALUES (?,?,?) ON CONFLICT(cache_key) DO UPDATE SET
                          retrieved_at=excluded.retrieved_at,document=excluded.document""",
                       (key, stamp, encode(data)))

    def check(self):
        with self.db() as db:
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok" or db.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("SQLite integrity check failed")
