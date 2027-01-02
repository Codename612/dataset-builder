"""Runs the user's SQL on a throwaway SQLite copy of one dataset.

Nothing else exists in that database, so a query cannot reach other data.
"""
import json
import sqlite3
import time

import psycopg
from psycopg.types.json import Jsonb

from builder import history
from builder.sql_data_handler import DATABASE_URL

MAX_ROWS = 1000
BLOCKED = {sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH, sqlite3.SQLITE_PRAGMA}
# can differ between runs, so edits using these are saved as snapshots
VOLATILE = {"random", "randomblob", "date", "time", "datetime", "julianday",
            "unixepoch", "strftime", "timediff", "current_date",
            "current_time", "current_timestamp"}


def _quote(name):
    return '"' + name.replace('"', '""') + '"'


def _kind(values):
    found = {type(v) for v in values if v is not None}
    if found == {bool}:
        return "BOOLEAN"
    return "JSON" if found & {dict, list} else ""


def _to_sql(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value)
    if isinstance(value, int) and abs(value) >= 2**63:
        return str(value)
    return value


def _from_sql(value, kind=""):
    if isinstance(value, bytes):
        return value.hex()
    if isinstance(value, float) and value - value != 0:  # infinity
        return None
    if kind == "BOOLEAN" and value in (0, 1):
        return bool(value)
    if kind == "JSON" and isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            pass
    return value


def _snapshot(db):
    info = db.execute("PRAGMA table_info(data)").fetchall()
    if not info:
        raise ValueError("The data table can't be dropped or renamed")
    rows = db.execute("SELECT * FROM data ORDER BY rowid").fetchall()
    return [(c[1], c[2]) for c in info], rows


def execute(records, query):
    """Returns (result, new_records). new_records is None if nothing changed."""
    names = list(dict.fromkeys(k for r in records for k in r))
    kinds = [_kind([r.get(n) for r in records]) for n in names]
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE TABLE data (%s)" % ", ".join(
            f"{_quote(n)} {k}" for n, k in zip(names, kinds)))
        db.executemany(
            f"INSERT INTO data VALUES ({','.join('?' * len(names))})",
            [[_to_sql(r.get(n)) for n in names] for r in records])
        before = _snapshot(db)

        # stop runaway queries and oversized values
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
        deadline = time.monotonic() + 5
        db.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
        used = set()

        def authorize(action, arg1, arg2, *_):
            if action == sqlite3.SQLITE_FUNCTION:
                used.add(arg2.lower())
            return sqlite3.SQLITE_DENY if action in BLOCKED else sqlite3.SQLITE_OK

        db.set_authorizer(authorize)
        cur = db.execute(query)  # raises if there is more than one statement
        columns = [d[0] for d in cur.description or []]
        shown = cur.fetchmany(201) if columns else []
        db.set_authorizer(lambda *_: sqlite3.SQLITE_OK)

        after = _snapshot(db)
        result = {"columns": columns,
                  "rows": [[_from_sql(v) for v in r] for r in shown[:200]],
                  "truncated": len(shown) > 200,
                  "volatile": bool(used & VOLATILE)}
        # repr also notices a change of type, such as 1 becoming 1.0
        if repr(after) == repr(before):
            return result, None
        schema, rows = after
        if not rows:
            raise ValueError("That would delete every row, so nothing was changed")
        if len(rows) > MAX_ROWS:
            raise ValueError(f"A dataset is limited to {MAX_ROWS} rows")
        return result, [{n: _from_sql(v, k) for (n, k), v in zip(schema, row)}
                        for row in rows]
    finally:
        db.close()


def read_rows(con, dataset_id):
    return [r[0] for r in con.execute(
        "SELECT data FROM import_rows WHERE dataset_id = %s ORDER BY row_num",
        (dataset_id,))]


def replace_rows(con, dataset_id, records):
    con.execute("DELETE FROM import_rows WHERE dataset_id = %s", (dataset_id,))
    con.cursor().executemany(
        "INSERT INTO import_rows VALUES (%s, %s, %s)",
        [(dataset_id, i, Jsonb(r)) for i, r in enumerate(records)])


def run(dataset_id, query):
    with psycopg.connect(DATABASE_URL) as con:
        history.begin(con, dataset_id)
        records = read_rows(con, dataset_id)
        if not records:
            raise ValueError("Dataset not found")
        result, changed = execute(records, query)
        volatile = result.pop("volatile")
        if changed is not None:
            replace_rows(con, dataset_id, changed)
            history.log(con, dataset_id, "sql", {"query": query},
                        changed if volatile else None)
    return {**result, "changed": changed is not None,
            "total": len(changed if changed is not None else records)}
