import os
from sqlalchemy import create_engine, MetaData
from sqlalchemy.orm import sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://netflix:netflix@localhost:5432/netflix")
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
metadata = MetaData()

def tables():
    metadata.reflect(bind=engine, only=["movie", "tv_show", "season", "view_summary"])
    return metadata.tables
