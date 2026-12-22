import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["ENVIRONMENT"] = "test"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR.name, 'test_taree2ak.db').as_posix()}"
os.environ["MEDIA_STORAGE_DIR"] = str(Path(_TMP_DIR.name, "uploads"))
os.environ["SEED_DEMO_DATA"] = "true"

from app.core.config import get_settings

get_settings.cache_clear()

from app.core.database import engine
from app.main import create_app


@pytest.fixture(scope="session")
def client():
    app = create_app()
    with TestClient(app) as tc:
        yield tc
    engine.dispose()


def _login(client: TestClient, email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["data"]


@pytest.fixture(scope="session")
def citizen_headers(client: TestClient):
    tokens = _login(client, "ahmed@example.com", "StrongPassword123")
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture(scope="session")
def reviewer_headers(client: TestClient):
    tokens = _login(client, "reviewer@taree2ak.example.com", "ReviewerPass123!")
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture(scope="session")
def admin_headers(client: TestClient):
    tokens = _login(client, "admin@taree2ak.example.com", "AdminPass123!")
    return {"Authorization": f"Bearer {tokens['access_token']}"}
