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

def import_dataset(name, config=None, split="train", cap=1000, project_id=1):
    stream = load_dataset(name, config, split=split, streaming=True)
    return store_rows(name, config, split, islice(stream, cap), project_id)

def store_rows(name, config, split, records, project_id=1):
    rows = [Jsonb(_jsonable(r)) for r in records]

    with psycopg.connect(DATABASE_URL) as con:
        dataset_id = con.execute(
            """INSERT INTO project_datasets (project_id, hf_name, config, split)
               VALUES (%s, %s, %s, %s) RETURNING id""",
            (project_id, name, config, split),
        ).fetchone()[0]
        con.cursor().executemany(
            "INSERT INTO import_rows VALUES (%s, %s, %s)",
            [(dataset_id, i, data) for i, data in enumerate(rows)],
        )
    return dataset_id, len(rows)


def preview(dataset_id, limit, offset):
    with psycopg.connect(DATABASE_URL) as con:
        cur = con.execute(
            """SELECT data FROM import_rows WHERE dataset_id = %s
               ORDER BY row_num LIMIT %s OFFSET %s""",
            (dataset_id, limit, offset),
        )
        return [r[0] for r in cur.fetchall()]

def count_rows(dataset_id):
    with psycopg.connect(DATABASE_URL) as con:
        return con.execute(
            "SELECT count(*) FROM import_rows WHERE dataset_id = %s", (dataset_id,)
        ).fetchone()[0]
