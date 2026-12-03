"""SQLAlchemy engine, session management, and database connectivity checks."""

import logging
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Base declarative class for all SQLAlchemy ORM models."""


def resolve_database_url(settings: Settings | None = None) -> str | None:
    """Resolve the SQLAlchemy database URL from environment settings."""
    cfg = settings or get_settings()
    if cfg.database_url and cfg.database_url.strip():
        return cfg.database_url.strip()
    if cfg.postgres_password:
        return (
            f"postgresql+psycopg://{cfg.postgres_user}:{cfg.postgres_password}"
            f"@{cfg.postgres_host}:{cfg.postgres_port}/{cfg.postgres_db}"
        )
    return None


class DatabaseManager:
    """Manages SQLAlchemy Engine and SessionMaker lifecycle."""

    def __init__(self, database_url: str | None = None) -> None:
        self._database_url = database_url
        self._engine: Engine | None = None
        self._session_factory: sessionmaker[Session] | None = None

    @property
    def is_configured(self) -> bool:
        """Return True when a database URL is configured."""
        return bool(self._database_url)

    def configure(self, database_url: str | None) -> None:
        """Reconfigure engine and session factory (disposes any prior engine)."""
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None
            self._session_factory = None
        self._database_url = database_url

    @property
    def engine(self) -> Engine:
        """Lazily create and return the SQLAlchemy Engine."""
        if not self._database_url:
            raise RuntimeError("Database URL is not configured.")
        if self._engine is None:
            connect_args = (
                {"check_same_thread": False}
                if self._database_url.startswith("sqlite")
                else {}
            )
            self._engine = create_engine(
                self._database_url,
                pool_pre_ping=True,
                future=True,
                connect_args=connect_args,
            )
            self._session_factory = sessionmaker(
                bind=self._engine,
                autoflush=False,
                autocommit=False,
                expire_on_commit=False,
            )
        return self._engine

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Provide a transactional SQLAlchemy session scope."""
        _ = self.engine
        assert self._session_factory is not None
        db = self._session_factory()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def check_health(self) -> str:
        """Return 'not_configured', 'connected', or 'error'."""
        if not self.is_configured:
            return "not_configured"
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return "connected"
        except SQLAlchemyError as exc:
            logger.warning("Database health check failed: %s", exc)
            return "error"
        except Exception as exc:  # noqa: BLE001
            logger.warning("Unexpected database health check error: %s", exc)
            return "error"
