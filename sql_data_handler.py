import sqlite3

def save_datasets(datasets, filename="databases.db"):
    with sqlite3.connect(filename) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS datasets (
                url TEXT PRIMARY KEY,
                name TEXT,
                source TEXT,
                description TEXT
            )
        """)
        con.executemany(
            """INSERT OR REPLACE INTO datasets
               VALUES (:url, :name, :source, :description)""",
            datasets,
        )
    print(f"Saved {len(datasets)} sources to {filename}")