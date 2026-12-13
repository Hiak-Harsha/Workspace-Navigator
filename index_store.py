"""Persistent SQLite index for incremental file hashing, Git mtime caching, and user classification feedback."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

_DB_LOCK = threading.Lock()
_DB_PATH = Path(__file__).resolve().parent / "navigator_index.db"
_CONN: sqlite3.Connection | None = None
_CONN_PATH: Path | None = None


def close_db() -> None:
    """Close any open SQLite connection cleanly."""
    global _CONN, _CONN_PATH
    with _DB_LOCK:
        if _CONN is not None:
            try:
                _CONN.close()
            except Exception:
                pass
            _CONN = None
            _CONN_PATH = None


def get_db_path() -> Path:
    with _DB_LOCK:
        return _DB_PATH


def set_db_path(path: Path | str) -> None:
    """Override the SQLite database path (useful for isolated tests)."""
    global _DB_PATH, _CONN, _CONN_PATH
    with _DB_LOCK:
        if _CONN is not None:
            try:
                _CONN.close()
            except Exception:
                pass
            _CONN = None
            _CONN_PATH = None
        _DB_PATH = Path(path)


def _connect() -> sqlite3.Connection:
    global _CONN, _CONN_PATH
    if _CONN is not None and _CONN_PATH == _DB_PATH:
        return _CONN
    if _CONN is not None:
        try:
            _CONN.close()
        except Exception:
            pass
    conn = sqlite3.connect(str(_DB_PATH), timeout=5.0, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS file_hashes (
            path TEXT PRIMARY KEY,
            size INTEGER NOT NULL,
            mtime_ns INTEGER NOT NULL,
            partial_sig BLOB,
            full_sha256 TEXT,
            updated_at REAL NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS git_cache (
            repo_path TEXT PRIMARY KEY,
            head_mtime_ns INTEGER NOT NULL,
            index_mtime_ns INTEGER NOT NULL,
            config_mtime_ns INTEGER NOT NULL,
            summary_json TEXT NOT NULL,
            updated_at REAL NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS classification_feedback (
            item_key TEXT PRIMARY KEY,
            tokens_json TEXT NOT NULL,
            category TEXT NOT NULL,
            source TEXT NOT NULL,
            updated_at REAL NOT NULL
        )
        """
    )
    conn.commit()
    _CONN = conn
    _CONN_PATH = _DB_PATH
    return conn


def get_cached_file_hash(path_str: str, size: int, mtime_ns: int) -> tuple[bytes | None, str | None]:
    """Return (partial_sig, full_sha256) if cached entry matches exact (size, mtime_ns)."""
    try:
        with _DB_LOCK:
            with _connect() as conn:
                row = conn.execute(
                    "SELECT size, mtime_ns, partial_sig, full_sha256 FROM file_hashes WHERE path = ?",
                    (path_str,),
                ).fetchone()
                if row and row[0] == size and row[1] == mtime_ns:
                    return (bytes(row[2]) if row[2] is not None else None, row[3])
    except Exception:
        pass
    return (None, None)


def upsert_file_hash(
    path_str: str,
    size: int,
    mtime_ns: int,
    partial_sig: bytes | None = None,
    full_sha256: str | None = None,
) -> None:
    """Insert or update cached file hash metadata without clobbering existing fields."""
    try:
        now = time.time()
        with _DB_LOCK:
            with _connect() as conn:
                existing = conn.execute(
                    "SELECT size, mtime_ns, partial_sig, full_sha256 FROM file_hashes WHERE path = ?",
                    (path_str,),
                ).fetchone()
                if existing and existing[0] == size and existing[1] == mtime_ns:
                    partial_sig = partial_sig if partial_sig is not None else existing[2]
                    full_sha256 = full_sha256 if full_sha256 is not None else existing[3]
                conn.execute(
                    """
                    INSERT INTO file_hashes (path, size, mtime_ns, partial_sig, full_sha256, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(path) DO UPDATE SET
                        size = excluded.size,
                        mtime_ns = excluded.mtime_ns,
                        partial_sig = excluded.partial_sig,
                        full_sha256 = excluded.full_sha256,
                        updated_at = excluded.updated_at
                    """,
                    (path_str, size, mtime_ns, partial_sig, full_sha256, now),
                )
    except Exception:
        pass


def get_cached_git_summary(
    repo_path: str,
    head_mtime_ns: int,
    index_mtime_ns: int,
    config_mtime_ns: int,
) -> dict[str, Any] | None:
    """Return cached git summary if .git/HEAD, .git/index, and .git/config mtimes are unchanged."""
    try:
        with _DB_LOCK:
            with _connect() as conn:
                row = conn.execute(
                    """
                    SELECT head_mtime_ns, index_mtime_ns, config_mtime_ns, summary_json
                    FROM git_cache WHERE repo_path = ?
                    """,
                    (repo_path,),
                ).fetchone()
                if row and row[0] == head_mtime_ns and row[1] == index_mtime_ns and row[2] == config_mtime_ns:
                    data = json.loads(row[3])
                    if isinstance(data, dict):
                        return data
    except Exception:
        pass
    return None


def upsert_git_summary(
    repo_path: str,
    head_mtime_ns: int,
    index_mtime_ns: int,
    config_mtime_ns: int,
    summary: dict[str, Any],
) -> None:
    """Persist git summary keyed by .git metadata timestamps."""
    try:
        payload = json.dumps(summary)
        now = time.time()
        with _DB_LOCK:
            with _connect() as conn:
                conn.execute(
                    """
                    INSERT INTO git_cache (repo_path, head_mtime_ns, index_mtime_ns, config_mtime_ns, summary_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(repo_path) DO UPDATE SET
                        head_mtime_ns = excluded.head_mtime_ns,
                        index_mtime_ns = excluded.index_mtime_ns,
                        config_mtime_ns = excluded.config_mtime_ns,
                        summary_json = excluded.summary_json,
                        updated_at = excluded.updated_at
                    """,
                    (repo_path, head_mtime_ns, index_mtime_ns, config_mtime_ns, payload, now),
                )
    except Exception:
        pass


def record_classification_feedback(
    item_key: str,
    tokens: list[str] | set[str],
    category: str,
    source: str = "user",
) -> None:
    """Persist a user classification correction so future runs learn from it."""
    if not item_key or not category:
        return
    try:
        now = time.time()
        tok_json = json.dumps(sorted({str(t).lower() for t in tokens if str(t).strip()}))
        with _DB_LOCK:
            with _connect() as conn:
                conn.execute(
                    """
                    INSERT INTO classification_feedback (item_key, tokens_json, category, source, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(item_key) DO UPDATE SET
                        tokens_json = excluded.tokens_json,
                        category = excluded.category,
                        source = excluded.source,
                        updated_at = excluded.updated_at
                    """,
                    (item_key.lower(), tok_json, category, source, now),
                )
    except Exception:
        pass


def lookup_classification_feedback(item_key: str, tokens: set[str] | None = None) -> str | None:
    """Return learned category by exact item_key match or strong token overlap."""
    try:
        key_l = (item_key or "").lower()
        with _DB_LOCK:
            with _connect() as conn:
                row = conn.execute(
                    "SELECT category FROM classification_feedback WHERE item_key = ?",
                    (key_l,),
                ).fetchone()
                if row:
                    return str(row[0])
                if tokens and len(tokens) >= 2:
                    rows = conn.execute(
                        "SELECT tokens_json, category FROM classification_feedback ORDER BY updated_at DESC LIMIT 200"
                    ).fetchall()
                    best_cat: str | None = None
                    best_score = 0.0
                    for tok_json, cat in rows:
                        stored = set(json.loads(tok_json))
                        if not stored:
                            continue
                        overlap = len(tokens & stored) / max(len(tokens), len(stored))
                        if overlap >= 0.75 and overlap > best_score:
                            best_score = overlap
                            best_cat = str(cat)
                    return best_cat
    except Exception:
        pass
    return None


def get_index_stats() -> dict[str, Any]:
    """Return counts of cached file hashes, git summaries, and learned classification rules."""
    try:
        with _DB_LOCK:
            db_exists = _DB_PATH.exists()
            db_size = _DB_PATH.stat().st_size if db_exists else 0
            with _connect() as conn:
                hashes = conn.execute("SELECT COUNT(*) FROM file_hashes").fetchone()[0]
                repos = conn.execute("SELECT COUNT(*) FROM git_cache").fetchone()[0]
                feedback = conn.execute("SELECT COUNT(*) FROM classification_feedback").fetchone()[0]
        return {
            "db_path": str(_DB_PATH),
            "db_size_bytes": db_size,
            "cached_file_hashes": int(hashes),
            "cached_git_repos": int(repos),
            "learned_classification_rules": int(feedback),
        }
    except Exception:
        return {
            "db_path": str(_DB_PATH),
            "db_size_bytes": 0,
            "cached_file_hashes": 0,
            "cached_git_repos": 0,
            "learned_classification_rules": 0,
        }
