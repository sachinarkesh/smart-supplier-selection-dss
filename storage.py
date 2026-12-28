"""Local SQLite archive. Save only explicit snapshots, never raw uploaded orders."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

DB = Path(__file__).parent / "local" / "decisions.db"


def history(snapshot=None, path=DB):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as con, con:
        con.execute("""CREATE TABLE IF NOT EXISTS decisions (
            id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP,
            snapshot TEXT NOT NULL)""")
        if snapshot is not None:
            con.execute("INSERT INTO decisions(snapshot) VALUES (?)",
                        (json.dumps(snapshot, allow_nan=False),))
        return [(i, timestamp, json.loads(data)) for i, timestamp, data in
                con.execute("SELECT id, created, snapshot FROM decisions ORDER BY id DESC")]


def session_history(state, snapshot=None):
    """Keep the last 20 comparisons in the current Streamlit session only."""
    from datetime import datetime, timezone

    runs = state.get("saved_runs", [])
    if snapshot is not None:
        key = runs[0][0] + 1 if runs else 1
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        runs = [(key, timestamp, snapshot), *runs[:19]]
        state["saved_runs"] = runs
    return runs
