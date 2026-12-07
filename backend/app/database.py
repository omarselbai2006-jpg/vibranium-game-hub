"""SQLite қосылымы және транзакциялар.

Жазу сұраныстары BEGIN IMMEDIATE арқылы басталады: екі клиент бір орынды қатар
брондаса, екіншісі біріншінің нәтижесін көргеннен кейін ғана тексеруден өтеді.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def build_engine(url: str) -> Engine:
    database = make_url(url).database
    if database and database != ":memory:":
        Path(database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        url,
        connect_args={"check_same_thread": False, "timeout": 15},
        pool_size=20,
        max_overflow=30,
        hide_parameters=True,  # SQL параметрлері (хештер, email) логқа түспейді
    )

    @event.listens_for(engine, "connect")
    def on_connect(dbapi_connection: Any, _record: Any) -> None:
        dbapi_connection.isolation_level = None  # BEGIN-ді төмендегі тыңдаушы басқарады
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()

    @event.listens_for(engine, "begin")
    def on_begin(connection: Any) -> None:
        immediate = connection.get_execution_options().get("sqlite_immediate", False)
        connection.exec_driver_sql("BEGIN IMMEDIATE" if immediate else "BEGIN")

    return engine


engine = build_engine(get_settings().database_url)
write_engine = engine.execution_options(sqlite_immediate=True)


def get_read_db() -> Iterator[Session]:
    with Session(engine, expire_on_commit=False) as session:
        yield session


def get_write_db() -> Iterator[Session]:
    with Session(write_engine, expire_on_commit=False) as session:
        yield session
