import os

import psycopg

DATABASE_URL = (
    os.getenv("DATABASE_URL")
    or os.getenv("AZURE_POSTGRESQL_CONNECTIONSTRING")
    or "postgresql://postgres:devpass@localhost:5432/postgres"
)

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
    print(f"Saved {len(datasets)} sources to {DATABASE_URL}")