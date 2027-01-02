import csv
import io
import json

import psycopg

from .sql_data_handler import DATABASE_URL


def load(dataset_id):
    """Return (dataset name, every row of the edited working copy)."""
    with psycopg.connect(DATABASE_URL) as con:
        found = con.execute(
            "SELECT hf_name FROM project_datasets WHERE id = %s", (dataset_id,)
        ).fetchone()
        if not found:
            return None, []
        cur = con.execute(
            "SELECT data FROM import_rows WHERE dataset_id = %s ORDER BY row_num",
            (dataset_id,),
        )
        return found[0], [r[0] for r in cur.fetchall()]


def to_json(rows):
    return json.dumps(rows, ensure_ascii=False, indent=2)


def _cell(value):
    # nested values and booleans are written as JSON, null as an empty cell
    if isinstance(value, (dict, list, bool)):
        return json.dumps(value, ensure_ascii=False)
    return value


def to_csv(rows):
    columns = list(dict.fromkeys(key for row in rows for key in row))
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(columns)
    writer.writerows([_cell(row.get(c)) for c in columns] for row in rows)
    return out.getvalue()
