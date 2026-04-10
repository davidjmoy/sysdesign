import sqlite3
import os
import time

DB_PATH = os.path.join(os.path.dirname(__file__), "tinyurl.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS urls (
            short_code TEXT PRIMARY KEY,
            long_url   TEXT NOT NULL,
            created_at REAL NOT NULL,
            expires_at REAL,
            clicks     INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()


def save_url(short_code: str, long_url: str, ttl_seconds: int | None = None):
    now = time.time()
    expires_at = now + ttl_seconds if ttl_seconds else None
    conn = get_db()
    conn.execute(
        "INSERT INTO urls (short_code, long_url, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (short_code, long_url, now, expires_at),
    )
    conn.commit()
    conn.close()


def get_url(short_code: str) -> dict | None:
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM urls WHERE short_code = ?", (short_code,)
    ).fetchone()
    if row is None:
        conn.close()
        return None

    record = dict(row)
    # Check expiration
    if record["expires_at"] and time.time() > record["expires_at"]:
        conn.execute("DELETE FROM urls WHERE short_code = ?", (short_code,))
        conn.commit()
        conn.close()
        return None

    # Increment click count
    conn.execute(
        "UPDATE urls SET clicks = clicks + 1 WHERE short_code = ?", (short_code,)
    )
    conn.commit()
    conn.close()
    return record


def get_stats(short_code: str) -> dict | None:
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM urls WHERE short_code = ?", (short_code,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def code_exists(short_code: str) -> bool:
    conn = get_db()
    row = conn.execute(
        "SELECT 1 FROM urls WHERE short_code = ?", (short_code,)
    ).fetchone()
    conn.close()
    return row is not None
