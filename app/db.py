"""Database engine, session dependency and start-up migration."""
import shutil
from pathlib import Path

from sqlalchemy import inspect, text
from sqlmodel import Session, SQLModel, create_engine

from app import models  # noqa: F401  (registers the tables)
from app.config import settings
from app.utils.logger import get_logger

log = get_logger(__name__)

_IS_SQLITE = settings.db_url.startswith("sqlite")

engine = create_engine(
    settings.db_url,
    connect_args={"check_same_thread": False} if _IS_SQLITE else {},
)


def get_session():
    with Session(engine) as session:
        yield session


def _relax_legacy_user_id(target_engine) -> None:
    """
    Databases created while IRIS had user accounts declare
    `tearsheetrecord.user_id` NOT NULL, which makes every new run fail to save.
    SQLite cannot drop that constraint in place, so the table is rebuilt with
    all rows preserved. The file is backed up first.
    """
    if target_engine.dialect.name != "sqlite":
        return
    inspector = inspect(target_engine)
    if "tearsheetrecord" not in inspector.get_table_names():
        return
    columns = {c["name"]: c for c in inspector.get_columns("tearsheetrecord")}
    if "user_id" not in columns or columns["user_id"]["nullable"]:
        return

    db_file = target_engine.url.database
    if db_file and Path(db_file).exists():
        backup = Path(f"{db_file}.pre-migration.bak")
        if not backup.exists():
            shutil.copy2(db_file, backup)
        log.info(f"[DB] Migrating run history (backup: {backup})")

    table = SQLModel.metadata.tables["tearsheetrecord"]
    shared = ", ".join(c.name for c in table.columns if c.name in columns)
    with target_engine.begin() as conn:
        # sqlite3 only opens a transaction on DML by default; make the DDL atomic.
        conn.execute(text("BEGIN"))
        for index in inspector.get_indexes("tearsheetrecord"):
            conn.execute(text(f'DROP INDEX IF EXISTS "{index["name"]}"'))
        conn.execute(text("ALTER TABLE tearsheetrecord RENAME TO tearsheetrecord_old"))
        table.create(conn)
        conn.execute(text(
            f"INSERT INTO tearsheetrecord ({shared}) SELECT {shared} FROM tearsheetrecord_old"
        ))
        conn.execute(text("DROP TABLE tearsheetrecord_old"))


def init_db(target_engine=None) -> None:
    target_engine = target_engine or engine
    _relax_legacy_user_id(target_engine)
    SQLModel.metadata.create_all(target_engine)
