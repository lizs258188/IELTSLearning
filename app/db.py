"""SQLite access. One short-lived connection per operation; WAL for concurrency."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from . import config

JSON_FIELDS = {"synonyms": [], "examples": [], "tags": [], "clues": {}}

SCHEMA = """
CREATE TABLE IF NOT EXISTS words (
    id INTEGER PRIMARY KEY,
    word TEXT UNIQUE NOT NULL,
    phonetic TEXT DEFAULT '',
    en_definition TEXT NOT NULL DEFAULT '',
    synonyms TEXT DEFAULT '[]',
    zh_definition TEXT DEFAULT '',
    examples TEXT DEFAULT '[]',
    clues TEXT DEFAULT '{}',
    source_tag TEXT DEFAULT '',
    tags TEXT DEFAULT '[]',
    is_starred INTEGER DEFAULT 0,
    status TEXT DEFAULT 'new' CHECK (status IN ('new','learning','mastered')),
    proficiency INTEGER DEFAULT 0,
    wrong_count INTEGER DEFAULT 0,
    interval_days REAL DEFAULT 0,
    next_review TEXT,
    last_seen TEXT,
    priority INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_words_status ON words(status, next_review);
CREATE INDEX IF NOT EXISTS idx_words_source ON words(source_tag);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id INTEGER NOT NULL,
    ts TEXT NOT NULL,
    grade INTEGER NOT NULL,
    prev TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


def now():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect(write=False):
    conn = sqlite3.connect(config.DB_PATH, timeout=5.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        # IMMEDIATE takes the write lock up front, so read-then-write is atomic.
        conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            yield conn
        except BaseException:
            conn.rollback()
            raise
        else:
            conn.commit()
    finally:
        conn.close()


def init():
    config.ensure_dirs()
    conn = sqlite3.connect(config.DB_PATH)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


def row_to_word(row):
    word = dict(row)
    for field, empty in JSON_FIELDS.items():
        try:
            word[field] = json.loads(word[field] or "null") or type(empty)()
        except ValueError:
            word[field] = type(empty)()
    return word


def dumps(value):
    return json.dumps(value, ensure_ascii=False)


def backup(today=None):
    """One backup per local day, keeping the newest seven."""
    today = today or datetime.now().date()
    config.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    target = config.BACKUP_DIR / f"ielts_vocab-{today.isoformat()}.db"
    if not target.exists():
        tmp = target.with_suffix(".tmp")
        src, dst = sqlite3.connect(config.DB_PATH), sqlite3.connect(tmp)
        try:
            src.backup(dst)
        finally:
            src.close()
            dst.close()
        tmp.replace(target)
    for old in sorted(config.BACKUP_DIR.glob("ielts_vocab-*.db"))[:-7]:
        old.unlink()
    return target


def heatmap(days=90):
    since = iso(now() - timedelta(days=days + 1))
    with connect() as c:
        rows = c.execute("SELECT ts FROM reviews WHERE ts >= ?", (since,)).fetchall()
    counts = {}
    for r in rows:
        day = datetime.fromisoformat(r["ts"]).astimezone().date().isoformat()
        counts[day] = counts.get(day, 0) + 1
    today = datetime.now().date()
    return [{"date": d, "count": counts.get(d, 0)}
            for d in ((today - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1))]
