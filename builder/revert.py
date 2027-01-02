"""Lists a dataset's edits and rebuilds it as it was after any one of them."""
import psycopg

from builder import editor, history, sql_terminal
from builder.sql_data_handler import DATABASE_URL


def list_actions(dataset):
    with psycopg.connect(DATABASE_URL) as con:
        rows = con.execute(
            """SELECT id, kind, params, created_at FROM dataset_actions
               WHERE dataset_id = %s ORDER BY id""", (dataset,)).fetchall()
    return [{"id": i, "kind": k, "params": p, "at": t.isoformat()} for i, k, p, t in rows]


def revert(dataset, action_id):
    """action_id 0 means the original rows. Later actions are discarded."""
    with psycopg.connect(DATABASE_URL) as con:
        history.begin(con, dataset)
        actions = con.execute(
            """SELECT id, kind, params, snapshot FROM dataset_actions
               WHERE dataset_id = %s AND id <= %s ORDER BY id""",
            (dataset, action_id)).fetchall()
        if action_id and (not actions or actions[-1][0] != action_id):
            raise ValueError("That step is no longer in the history")
        if not con.execute("SELECT 1 FROM original_rows WHERE dataset_id = %s LIMIT 1",
                           (dataset,)).fetchone():
            raise ValueError("There is nothing to undo")
        con.execute("DELETE FROM import_rows WHERE dataset_id = %s", (dataset,))
        con.execute(
            """INSERT INTO import_rows SELECT dataset_id, row_num, data
               FROM original_rows WHERE dataset_id = %s""", (dataset,))
        for _, kind, params, snapshot in actions:
            if snapshot is not None:
                sql_terminal.replace_rows(con, dataset, snapshot)
            elif kind == "drop":
                editor.apply_drop(con, dataset, params["column"])
            elif kind == "filter":
                editor.apply_filter(con, dataset, params["column"], params["op"], params["value"])
            else:
                _, changed = sql_terminal.execute(
                    sql_terminal.read_rows(con, dataset), params["query"])
                if changed is not None:
                    sql_terminal.replace_rows(con, dataset, changed)
        con.execute("DELETE FROM dataset_actions WHERE dataset_id = %s AND id > %s",
                    (dataset, action_id))
