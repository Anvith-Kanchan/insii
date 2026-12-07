"""Database setup. SQLite is the zero-configuration demo default; PostgreSQL is supported."""
from __future__ import annotations

from collections.abc import Generator
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .config import settings


class Base(DeclarativeBase):
    pass


def build_engine(url: str | None = None) -> Engine:
    db_url = url or settings.database_url
    kwargs: dict = {"pool_pre_ping": True}
    if db_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
        if db_url in {"sqlite://", "sqlite:///:memory:"}:
            kwargs["poolclass"] = StaticPool
    engine = create_engine(db_url, **kwargs)
    if db_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.close()
    return engine


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def init_database(target_engine: Engine | None = None) -> None:
    from . import models  # noqa: F401 - register all mapped tables
    db_engine = target_engine or engine
    Base.metadata.create_all(bind=db_engine)
    if db_engine.dialect.name == "sqlite":
        with db_engine.begin() as conn:
            conn.execute(text("""CREATE VIRTUAL TABLE IF NOT EXISTS clause_fts USING fts5(
                clause_id UNINDEXED, case_id UNINDEXED, title, body,
                tokenize='unicode61 remove_diacritics 2'
            )"""))


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
