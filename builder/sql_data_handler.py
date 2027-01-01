import os

import psycopg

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
        INSERT INTO projects (name)
        SELECT 'Default'
        WHERE NOT EXISTS (SELECT 1 FROM projects);
        """

def init_db():
    with psycopg.connect(DATABASE_URL) as con:
        con.execute(SCHEMA)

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
        con.cursor().executemany(
            """INSERT INTO datasets (url, name, source, description)
               VALUES (%(url)s, %(name)s, %(source)s, %(description)s)
               ON CONFLICT (url) DO UPDATE SET
                   name = EXCLUDED.name,
                   source = EXCLUDED.source,
                   description = EXCLUDED.description""",
            datasets,
        )
    #print(f"Saved {len(datasets)} sources")