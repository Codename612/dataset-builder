from fastapi import FastAPI, Query, HTTPException, Depends, Header, APIRouter
from fastapi.staticfiles import StaticFiles
from builder import importer, originals, editor, agent, download, files, sql_terminal, revert
from builder.search import search
from builder import sql_data_handler as SQL
import os
import re
import secrets
from typing import Literal
from fastapi.responses import Response
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app):
    SQL.init_db()
    yield

app = FastAPI(lifespan=lifespan)

router = APIRouter(prefix="/api")

def require_key(x_api_key: str = Header("")):
    expected = os.getenv("IMPORT_API_KEY", "")
    if not expected or not secrets.compare_digest(x_api_key.encode(), expected.encode()):
        raise HTTPException(401, "Invalid API key")

@router.get("/search")
def search_datasets(keyword: str = Query(pattern=r"\S"), limit : int = Query(5, ge=1, le=25),):
    datasets, errors = search(keyword, limit)
    SQL.save_datasets(datasets)
    return {"results": datasets, "errors": errors}

@router.post("/import", dependencies=[Depends(require_key)])
def import_route(name: str, config: str | None = None, split: str = "train", cap: int = Query(1000, ge=1, le=1000), project_id: int = 1):
    if SQL.get_project(project_id) is None:
        raise HTTPException(404, "Project not found")
    try:
        dataset_id, count = importer.import_dataset(name, config, split, cap, project_id)
    except Exception as e:
        raise HTTPException(400, f"{type(e).__name__}: {e}")
    return {"dataset_id": dataset_id, "dataset": name, "rows": count}

@router.post("/import-file", dependencies=[Depends(require_key)])
def import_file_route(url: str, project_id: int = 1, cap: int = Query(1000, ge=1, le=1000)):
    if SQL.get_project(project_id) is None:
        raise HTTPException(404, "Project not found")
    # file links come from our saved search results, never from the request
    found = SQL.find_dataset(url)
    if found is None:
        raise HTTPException(404, "Search for this dataset first")
    source, name, dataset_files = found
    try:
        rows, file_name = files.load_rows(source, url, dataset_files, cap)
        dataset_id, count = importer.store_rows(name, file_name, source, rows, project_id)
    except Exception as e:
        raise HTTPException(400, f"{type(e).__name__}: {e}")
    return {"dataset_id": dataset_id, "dataset": name, "file": file_name, "rows": count}

class SqlQuery(BaseModel):
    query: str = Field(min_length=1, max_length=5000)

@router.post("/datasets/{dataset_id}/sql", dependencies=[Depends(require_key)])
def sql_route(dataset_id: int, body: SqlQuery):
    try:
        return sql_terminal.run(dataset_id, body.query)
    except Exception as e:
        raise HTTPException(400, f"{type(e).__name__}: {e}")

class Revert(BaseModel):
    action_id: int = Field(ge=0)

@router.get("/datasets/{dataset_id}/history")
def history_route(dataset_id: int):
    return revert.list_actions(dataset_id)

@router.post("/datasets/{dataset_id}/revert", dependencies=[Depends(require_key)])
def revert_route(dataset_id: int, body: Revert):
    try:
        revert.revert(dataset_id, body.action_id)
    except Exception as e:
        raise HTTPException(400, f"{type(e).__name__}: {e}")
    return {"dataset": dataset_id}

@router.get("/preview")
def preview_route(dataset_id: int, limit: int = Query(20, ge=1, le=2000), offset: int = Query(0, ge=0)):
    rows = importer.preview(dataset_id, limit, offset)
    if not rows:
        raise HTTPException(404, "No rows found. Import dataset first.")
    return {"rows": rows, "total": importer.count_rows(dataset_id)}

@router.get("/download")
def download_route(dataset_id: int, format: Literal["csv", "json"] = "csv"):
    name, rows = download.load(dataset_id)
    if not rows:
        raise HTTPException(404, "No rows found. Import dataset first.")
    if format == "csv":
        # the BOM makes Excel read the file as UTF-8
        body, media_type = "\ufeff" + download.to_csv(rows), "text/csv; charset=utf-8"
    else:
        body, media_type = download.to_json(rows), "application/json"
    filename = re.sub(r"[^A-Za-z0-9._-]+", "_", name) + f"_{dataset_id}.{format}"
    # "replace" guards against lone surrogates, which UTF-8 can't encode
    return Response(body.encode("utf-8", "replace"), media_type=media_type,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})

@router.post("/originals", dependencies=[Depends(require_key)])
def originals_route(name: str):
    try:
        files = originals.save_originals(name)
    except Exception as e:
        raise HTTPException(400, f"{type(e).__name__}: {e}")
    return {"dataset":name, "files": files}

@router.post("/drop-column", dependencies=[Depends(require_key)])
def drop_column_route(dataset_id:int, column: str):
    try:
        rows = editor.drop_column(dataset_id, column)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"dataset_id":dataset_id, "dropped":column, "rows":rows}

class RowFilter(BaseModel):
    dataset_id: int
    column: str
    op: str
    value: str | int | float | bool

@router.post("/filter", dependencies=[Depends(require_key)])
def filter_route(f: RowFilter):
    try:
        result = editor.filter_rows(f.dataset_id, f.column, f.op, f.value)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"dataset": f.dataset_id, **result}

@router.get("/columns")
def columns_route(dataset_id: int):
    columns = editor.columns(dataset_id)
    if not columns:
        raise HTTPException(404, "No columns found. Import dataset first.")
    return {"dataset_id": dataset_id, "columns":columns}

class AgentPrompt(BaseModel):
    dataset_id: int
    prompt: str

class AgentActions(BaseModel):
    dataset_id: int
    actions: list[dict]

@router.post("/agent/plan", dependencies=[Depends(require_key)])
def agent_plan_route(body: AgentPrompt):
    try:
        return agent.plan(body.dataset_id, body.prompt)
    except ValueError as e:
        raise HTTPException(400, str(e))

@router.post("/agent/apply", dependencies=[Depends(require_key)])
def agent_apply_route(body: AgentActions):
    try:
        return {"results": agent.apply(body.dataset_id, body.actions)}
    except ValueError as e:
        raise HTTPException(400, str(e))

class NewProject(BaseModel):
    name: str = Field(min_length=1, max_length=100, pattern=r"\S")

@router.get("/projects")
def list_projects_route():
    return SQL.list_projects()

@router.post("/projects", dependencies=[Depends(require_key)])
def create_project_route(body: NewProject):
    return SQL.create_project(body.name.strip())

@router.get("/projects/{project_id}")
def get_project_route(project_id: int):
    project = SQL.get_project(project_id)
    if project is None:
        raise HTTPException(404, "Project not found")
    return project

app.include_router(router)

class SPAStaticFiles(StaticFiles):
    """Serves index.html for page URLs that React Router handles."""
    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as e:
            # unknown API routes and missing files should still be 404s
            if e.status_code != 404 or path.startswith(("api", "assets")):
                raise
            return await super().get_response("index.html", scope)

if os.path.isdir("frontend/dist"):
    app.mount("/", SPAStaticFiles(directory="frontend/dist", html=True))