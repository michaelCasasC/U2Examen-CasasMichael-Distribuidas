import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from .db import engine
from .auth import read_user, write_user
from .services import list_rows, get_row, save_row, delete_row, create_show_with_season, stats
from .observability import request_observer, event

@asynccontextmanager
async def lifespan(app):
    yield

app = FastAPI(title="StreamFlix API", version="1.0.0", lifespan=lifespan)
app.middleware("http")(request_observer)
app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    event("WARNING", operation="validation.error", request_id=getattr(request.state,"request_id",None), details=str(exc.errors()))
    return JSONResponse(status_code=400, content={"detail":"Datos inválidos", "request_id":getattr(request.state,"request_id",None)})

@app.exception_handler(SQLAlchemyError)
async def database_error(request, exc):
    event("ERROR", operation="database.error", request_id=getattr(request.state,"request_id",None), exception=type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail":"Error interno de persistencia", "request_id":getattr(request.state,"request_id",None)})

@app.get("/", response_class=HTMLResponse)
def home():
    with open("app/static/index.html", encoding="utf-8") as f: return f.read()

@app.get("/config")
def config():
    return {"domain":os.getenv("AUTH0_DOMAIN", ""), "client_id":os.getenv("AUTH0_CLIENT_ID", ""), "audience":os.getenv("AUTH0_AUDIENCE", ""), "dev_auth":os.getenv("DEV_AUTH", "false").lower()=="true"}

@app.get("/health")
def health():
    try:
        with engine.connect() as conn: conn.execute(text("select 1"))
        return {"status":"ok", "database":"connected"}
    except Exception:
        return JSONResponse(status_code=503, content={"status":"unavailable", "database":"disconnected"})

@app.get("/api/catalog")
def catalog(user=Depends(read_user)):
    return {"movies":list_rows("movie", limit=60), "shows":list_rows("tv_show", limit=60)}

@app.get("/api/search")
def search(q: str, user=Depends(read_user)):
    if len(q.strip()) < 2: return {"movies":[], "shows":[]}
    return {"movies":list_rows("movie", q=q, limit=30), "shows":list_rows("tv_show", q=q, limit=30)}

@app.get("/api/movies")
def movies(q: str|None=None, user=Depends(read_user)): return list_rows("movie", q=q)
@app.post("/api/movies", status_code=201)
def movie_create(data: dict, user=Depends(write_user)): return save_row("movie", data)
@app.get("/api/movies/{item_id}")
def movie_read(item_id: int, user=Depends(read_user)): return get_row("movie", item_id)
@app.put("/api/movies/{item_id}")
def movie_update(item_id: int, data: dict, user=Depends(write_user)): return save_row("movie", data, item_id)
@app.delete("/api/movies/{item_id}", status_code=204)
def movie_delete(item_id: int, user=Depends(write_user)): delete_row("movie", item_id)

@app.get("/api/shows")
def shows(q: str|None=None, user=Depends(read_user)): return list_rows("tv_show", q=q)
@app.post("/api/shows", status_code=201)
def show_create(data: dict, user=Depends(write_user)): return save_row("tv_show", data)
@app.get("/api/shows/{item_id}")
def show_read(item_id: int, user=Depends(read_user)): return get_row("tv_show", item_id)
@app.get("/api/shows/{item_id}/seasons")
def show_seasons(item_id: int, user=Depends(read_user)):
    get_row("tv_show", item_id)
    from sqlalchemy import select
    from .db import SessionLocal, tables
    table=tables()["season"]
    with SessionLocal() as db: return [dict(x) for x in db.execute(select(table).where(table.c.tv_show_id==item_id)).mappings()]
@app.put("/api/shows/{item_id}")
def show_update(item_id: int, data: dict, user=Depends(write_user)): return save_row("tv_show", data, item_id)
@app.delete("/api/shows/{item_id}", status_code=204)
def show_delete(item_id: int, user=Depends(write_user)): delete_row("tv_show", item_id)

@app.get("/api/seasons")
def seasons(user=Depends(read_user)): return list_rows("season")
@app.post("/api/seasons", status_code=201)
def season_create(data: dict, user=Depends(write_user)):
    if not data.get("tv_show_id"): from fastapi import HTTPException; raise HTTPException(400,"tv_show_id es obligatorio")
    get_row("tv_show", int(data["tv_show_id"]))
    return save_row("season", data)
@app.get("/api/seasons/{item_id}")
def season_read(item_id:int, user=Depends(read_user)): return get_row("season", item_id)
@app.put("/api/seasons/{item_id}")
def season_update(item_id:int, data:dict, user=Depends(write_user)):
    if data.get("tv_show_id"): get_row("tv_show", int(data["tv_show_id"]))
    return save_row("season", data, item_id)
@app.delete("/api/seasons/{item_id}", status_code=204)
def season_delete(item_id:int, user=Depends(write_user)): delete_row("season", item_id)

@app.post("/api/shows-with-season", status_code=201)
def show_with_season(data:dict, user=Depends(write_user)):
    return create_show_with_season(data.get("show",{}), data.get("season",{}))
@app.get("/api/stats/top")
def top_stats(user=Depends(read_user)): return stats()
