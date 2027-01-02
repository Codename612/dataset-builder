"""Keeps the original rows and a log of every edit, so edits can be replayed."""
from psycopg.types.json import Jsonb


def begin(con, dataset):
    """Call before an edit, in the same transaction."""
    # one edit at a time per dataset
    con.execute("SELECT id FROM project_datasets WHERE id = %s FOR UPDATE", (dataset,))
    # copy the rows before the first logged edit; later edits leave the copy alone
    con.execute(
        """INSERT INTO original_rows
           SELECT dataset_id, row_num, data FROM import_rows
           WHERE dataset_id = %(d)s
             AND NOT EXISTS (SELECT 1 FROM original_rows WHERE dataset_id = %(d)s)""",
        {"d": dataset})


def log(con, dataset, kind, params, snapshot=None):
    con.execute(
        "INSERT INTO dataset_actions (dataset_id, kind, params, snapshot) VALUES (%s, %s, %s, %s)",
        (dataset, kind, Jsonb(params), None if snapshot is None else Jsonb(snapshot)))
