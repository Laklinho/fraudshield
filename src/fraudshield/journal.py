"""Journal des décisions prises par l'analyste, dans une base SQLite."""
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .data import ROOT


def connect() -> sqlite3.Connection:
    path = Path(os.environ.get("FRAUDSHIELD_JOURNAL", ROOT / "journal" / "decisions.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE IF NOT EXISTS decisions "
        "(transaction_id INTEGER PRIMARY KEY, decision TEXT NOT NULL, date TEXT NOT NULL)")
    return connection


def save(transaction_id: int, decision: str):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with closing(connect()) as connection, connection:
        connection.execute("INSERT OR REPLACE INTO decisions VALUES (?, ?, ?)",
                           (transaction_id, decision, now))


def read() -> dict[int, dict]:
    with closing(connect()) as connection:
        rows = connection.execute("SELECT transaction_id, decision, date FROM decisions")
        return {row[0]: {"decision": row[1], "date": row[2]} for row in rows}


def clear():
    with closing(connect()) as connection, connection:
        connection.execute("DELETE FROM decisions")
