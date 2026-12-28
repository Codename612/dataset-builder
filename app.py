from fastapi import FastAPI, Query

from search import search
import sql_data_handler as SQL

app = FastAPI()

@app.get("/search")
def search_datasets(keyword: str = Query(pattern=r"\S"), limit : int = Query(5, ge=1, le=25),):
    datasets, errors = search(keyword, limit)
    SQL.save_datasets(datasets, "databases.db")
    return {"results": datasets, "errors": errors}