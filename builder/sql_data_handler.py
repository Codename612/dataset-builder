import os

import psycopg
from psycopg.types.json import Jsonb

DATABASE_URL = (
    os.getenv("DATABASE_URL")
    or os.getenv("AZURE_POSTGRESQL_CONNECTIONSTRING")
    or "postgresql://postgres:devpass@localhost:5432/postgres"
)

SCHEMA = """
        CREATE TABLE IF NOT EXISTS projects (
        id SERIAL PRIMARY KEY,
        name TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS project_datasets (
        id SERIAL PRIMARY KEY,
        project_id INT NOT NULL REFERENCES projects,
        hf_name TEXT NOT NULL,
        config TEXT,
        split TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS import_rows (
        dataset_id INT REFERENCES project_datasets
            ON DELETE CASCADE,
        row_num INT,
        data JSONB NOT NULL,
        PRIMARY KEY (dataset_id, row_num)
        );
        CREATE TABLE IF NOT EXISTS original_rows (
        dataset_id INT REFERENCES project_datasets
            ON DELETE CASCADE,
        row_num INT,
        data JSONB NOT NULL,
        PRIMARY KEY (dataset_id, row_num)
        );
        CREATE TABLE IF NOT EXISTS dataset_actions (
        id SERIAL PRIMARY KEY,
        dataset_id INT NOT NULL REFERENCES project_datasets
            ON DELETE CASCADE,
        kind TEXT NOT NULL,
        params JSONB NOT NULL,
        snapshot JSONB,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        INSERT INTO projects (name)
        SELECT 'Default'
        WHERE NOT EXISTS (SELECT 1 FROM projects);
        """

def init_db():
    with psycopg.connect(DATABASE_URL) as con:
        con.execute(SCHEMA)

def find_dataset(url):
    with psycopg.connect(DATABASE_URL) as con:
        return con.execute(
            "SELECT source, name, files FROM datasets WHERE url = %s", (url,)
        ).fetchone()

def list_projects():
    with psycopg.connect(DATABASE_URL) as con:
        rows = con.execute(
            """SELECT p.id, p.name, count(d.id) FROM projects p
               LEFT JOIN project_datasets d ON d.project_id = p.id
               GROUP BY p.id ORDER BY p.id"""
        ).fetchall()
    return [{"id": i, "name": n, "datasets": c} for i, n, c in rows]

def create_project(name):
    with psycopg.connect(DATABASE_URL) as con:
        project_id = con.execute(
            "INSERT INTO projects (name) VALUES (%s) RETURNING id", (name,)
        ).fetchone()[0]
    return {"id": project_id, "name": name, "datasets": 0}

def get_project(project_id):
    with psycopg.connect(DATABASE_URL) as con:
        project = con.execute(
            "SELECT name FROM projects WHERE id = %s", (project_id,)
        ).fetchone()
        if project is None:
            return None
        rows = con.execute(
            """SELECT id, hf_name FROM project_datasets
               WHERE project_id = %s ORDER BY id""", (project_id,)
        ).fetchall()
    return {"id": project_id, "name": project[0],
            "datasets": [{"id": i, "name": n} for i, n in rows]}

def save_datasets(datasets):
    with psycopg.connect(DATABASE_URL) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS datasets (
                url TEXT PRIMARY KEY,
                name TEXT,
                source TEXT,
                description TEXT
            )
        """)
        con.execute("ALTER TABLE datasets ADD COLUMN IF NOT EXISTS files JSONB")
        con.cursor().executemany(
            """INSERT INTO datasets (url, name, source, description, files)
               VALUES (%(url)s, %(name)s, %(source)s, %(description)s, %(files)s)
               ON CONFLICT (url) DO UPDATE SET
                   name = EXCLUDED.name,
                   source = EXCLUDED.source,
                   description = EXCLUDED.description,
                   files = EXCLUDED.files""",
            [{**d, "files": Jsonb(d.get("files", []))} for d in datasets],
        )
    #print(f"Saved {len(datasets)} sources")