import json
from itertools import islice

import psycopg
from datasets import load_dataset
from psycopg.types.json import Jsonb

from .sql_data_handler import DATABASE_URL

def _clean(v):
    if isinstance(v, str):
        return v.replace("\x00", "")
    if isinstance(v, list):
        return [_clean(x) for x in v]
    if isinstance(v, dict):
        return {_clean(k): _clean(x) for k,x in v.items()}
    return v

def _jsonable(row):
    # dates and bytes become strings, Nan and Infinity become null
    text = json.dumps(row, default=str)
    return _clean(json.loads(text, parse_constant=lambda _:None))

def _init(con):
    con.execute("""
        CREATE TABLE IF NOT EXISTS import_rows (
            dataset TEXT,
            row_num INTEGER,
            data JSONB NOT NULL,
            PRIMARY KEY (dataset, row_num)
        )
    """)

def import_dataset(name, config = None, split = 'train', cap=1000):
    stream = load_dataset(name, config, split=split, streaming=True)
    rows = [(name, i, Jsonb(_jsonable(r))) for i, r in enumerate(islice(stream, cap))]
    with psycopg.connect(DATABASE_URL) as con:
        _init(con)
        con.execute("DELETE FROM import_rows WHERE dataset = %s", (name,))
        con.cursor().executemany("INSERT INTO import_rows VALUES (%s, %s, %s)", rows)
    return len(rows)

def preview(name, limit, offset):
    with psycopg.connect(DATABASE_URL) as con:
        _init(con)
        cur = con.execute("""SELECT data FROM import_rows WHERE dataset = %s ORDER BY row_num LIMIT %s OFFSET %s""",
                            (name, limit, offset))
        return [r[0] for r in cur.fetchall()]