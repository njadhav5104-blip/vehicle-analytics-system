"""Pytest fixtures for FastAPI backend endpoint tests."""

import pytest
from fastapi.testclient import TestClient

from app.api.deps import (
    get_analytics_service,
    get_database_manager,
    get_pipeline_manager,
    get_stream_service,
)
from app.core.config import Settings
from app.main import create_app


@pytest.fixture()
def client():
    """Provide a clean TestClient with reset in-memory services per test."""
    get_database_manager().configure(None)
    get_pipeline_manager().configure(enabled=False)
    analytics_service = get_analytics_service()
    stream_service = get_stream_service()
    analytics_service.clear()
    stream_service.clear()

    test_settings = Settings(app_env="test", database_url=None, postgres_password=None)
    app = create_app(settings=test_settings)
    with TestClient(app) as test_client:
        yield test_client

    analytics_service.clear()
    stream_service.clear()
    get_database_manager().configure(None)
