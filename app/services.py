from datetime import datetime, timezone
from sqlalchemy import select, func, or_
from sqlalchemy.exc import IntegrityError, DataError
from fastapi import HTTPException
from .db import SessionLocal, tables
from .observability import event

def _now(): return datetime.now(timezone.utc)
def _table(name):
    t = tables().get(name)
    if t is None: raise HTTPException(503, "NetflixDB aún no está importada")
    return t

def list_rows(name, q=None, limit=100):
    table = _table(name)
    with SessionLocal() as db:
        stmt = select(table).limit(limit)
        if q:
            stmt = stmt.where(func.lower(table.c.title).contains(q.lower()))
        return [dict(row) for row in db.execute(stmt).mappings().all()]

def get_row(name, item_id):
    table = _table(name)
    with SessionLocal() as db:
        row = db.execute(select(table).where(table.c.id == item_id)).mappings().first()
        if not row: raise HTTPException(404, "Registro no encontrado")
        return dict(row)

def save_row(name, data, item_id=None):
    table = _table(name); now = _now()
    allowed = {c.name for c in table.columns} - {"id", "created_date", "modified_date"}
    values = {k: (None if v == "" and table.c[k].nullable else v)
              for k, v in data.items() if k in allowed}
    if not values.get("title"):
        raise HTTPException(400, "El título es obligatorio")
    values["modified_date"] = now
    try:
        with SessionLocal.begin() as db:
            if item_id:
                result = db.execute(table.update().where(table.c.id == item_id).values(**values))
                if not result.rowcount: raise HTTPException(404, "Registro no encontrado")
                action = "update"
            else:
                values["created_date"] = now
                result = db.execute(table.insert().values(**values).returning(table.c.id))
                item_id = result.scalar_one(); action = "create"
        event(operation=f"crud.{action}", entity=name, entity_id=item_id, result="success")
        return get_row(name, item_id)
    except IntegrityError as exc:
        event("WARNING", operation="crud.conflict", entity=name, entity_id=item_id, exception=type(exc).__name__)
        raise HTTPException(409, "Conflicto de integridad: revise relaciones y valores únicos")
    except DataError as exc:
        event("WARNING", operation="crud.invalid_data", entity=name, entity_id=item_id, exception=type(exc).__name__)
        raise HTTPException(400, "Uno o más valores exceden el formato admitido")

def delete_row(name, item_id):
    table = _table(name)
    try:
        with SessionLocal.begin() as db:
            result = db.execute(table.delete().where(table.c.id == item_id))
            if not result.rowcount: raise HTTPException(404, "Registro no encontrado")
        event(operation="crud.delete", entity=name, entity_id=item_id, result="success")
    except IntegrityError:
        event("WARNING", operation="crud.conflict", entity=name, entity_id=item_id, reason="related_records")
        raise HTTPException(409, "No se puede eliminar: existen temporadas o estadísticas relacionadas")

def create_show_with_season(show, season):
    shows, seasons = _table("tv_show"), _table("season")
    now = _now()
    if not show.get("title") or not season.get("title"):
        raise HTTPException(400, "La serie y la temporada requieren título")
    try:
        with SessionLocal.begin() as db:
            show_data = {k:(None if v == "" and shows.c[k].nullable else v)
                         for k,v in show.items()
                         if k in shows.c and k not in ("id", "created_date", "modified_date")}
            show_data.update(created_date=now, modified_date=now)
            show_id = db.execute(shows.insert().values(**show_data).returning(shows.c.id)).scalar_one()
            season_data = {k:(None if v == "" and seasons.c[k].nullable else v)
                           for k,v in season.items()
                           if k in seasons.c and k not in ("id", "created_date", "modified_date", "tv_show_id")}
            season_data.update(created_date=now, modified_date=now, tv_show_id=show_id)
            db.execute(seasons.insert().values(**season_data))
        event(operation="transaction.show_with_season", entity_id=show_id, result="commit")
        return get_row("tv_show", show_id)
    except IntegrityError as exc:
        event("WARNING", operation="transaction.show_with_season", result="rollback", exception=type(exc).__name__)
        raise HTTPException(409, "No se pudo registrar serie y temporada; transacción revertida")
    except DataError as exc:
        event("WARNING", operation="transaction.show_with_season", result="rollback", exception=type(exc).__name__)
        raise HTTPException(400, "Los datos de temporada exceden el formato permitido; transacción revertida")

def stats():
    summary, movies, seasons = _table("view_summary"), _table("movie"), _table("season")
    with SessionLocal() as db:
        q = select(summary.c.movie_id, summary.c.season_id, func.sum(summary.c.hours_viewed).label("hours"), func.sum(summary.c.views).label("views")).group_by(summary.c.movie_id, summary.c.season_id).order_by(func.sum(summary.c.hours_viewed).desc()).limit(8)
        output=[]
        for row in db.execute(q).mappings():
            target = movies if row.movie_id else seasons
            tid = row.movie_id or row.season_id
            title = db.execute(select(target.c.title).where(target.c.id == tid)).scalar_one_or_none()
            output.append({"title": title or "Sin título", "hours": row.hours or 0, "views": row.views or 0})
        return output
