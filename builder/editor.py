import psycopg
from psycopg.types.json import Jsonb

from . import history
from .sql_data_handler import DATABASE_URL

# SQL comes only from here, user input is always a query parameter
_SAME_TYPE = "jsonb_typeof(data->%(column)s::text) = jsonb_typeof(%(value)s::jsonb)"
CONDITIONS = {
    "eq": "data->%(column)s::text = %(value)s::jsonb",
    "ne": "data->%(column)s::text <> %(value)s::jsonb",
    "gt": _SAME_TYPE + " AND data->%(column)s::text > %(value)s::jsonb",
    "lt": _SAME_TYPE + " AND data->%(column)s::text < %(value)s::jsonb",
    "contains": "strpos(lower(data->>%(column)s::text), lower(%(value)s::jsonb #>> '{}')) > 0",
}

def _check_column(con, dataset, column):
    found = con.execute("SELECT 1 FROM import_rows WHERE dataset_id = %s AND data ? %s::text LIMIT 1", (dataset, column)).fetchone()
    if not found:
        raise ValueError(f"Non column '{column}' in imported dataset '{dataset}'")

def apply_drop(con, dataset, column):
    _check_column(con, dataset, column)
    return con.execute("UPDATE import_rows SET data = data - %s::text WHERE dataset_id = %s",(column, dataset)).rowcount

def drop_column(dataset, column):
    with psycopg.connect(DATABASE_URL) as con:
        history.begin(con, dataset)
        count = apply_drop(con, dataset, column)
        history.log(con, dataset, "drop", {"column": column})
    return count

def filter_rows(dataset, column, op, value):
    with psycopg.connect(DATABASE_URL) as con:
        history.begin(con, dataset)
        result = apply_filter(con, dataset, column, op, value)
        if result["deleted"]:
            history.log(con, dataset, "filter", {"column": column, "op": op, "value": value})
    return result

def apply_filter(con, dataset, column, op, value):
    if op not in CONDITIONS:
        raise ValueError(f"op must be one of {", ".join(CONDITIONS)}")
    keep = f"COALESCE({CONDITIONS[op]}, false)"
    params = {"dataset": dataset, "column": column, "value": Jsonb(value)}
    _check_column(con,dataset, column)
    kept = con.execute(f"SELECT count(*) FROM import_rows WHERE dataset_id = %(dataset)s AND {keep}",params).fetchone()[0]
    if kept == 0:
        raise ValueError("No rows match, so nothing was deleted")
    deleted = con.execute(f"DELETE FROM import_rows WHERE dataset_id = %(dataset)s AND NOT {keep}",params).rowcount
    return {"kept": kept, "deleted":deleted}

def columns(dataset):
    with psycopg.connect(DATABASE_URL) as con:
        cur = con.execute(
            """SELECT key, array_agg(DISTINCT jsonb_typeof(value))
               FROM import_rows, jsonb_each(data)
               WHERE dataset_id = %s GROUP BY key ORDER BY key""", (dataset,))
        return [{"name": name, "types": types} for name, types in cur.fetchall()]