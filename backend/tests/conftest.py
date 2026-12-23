"""Pytest fixtures for PharmaRAG AI backend unit and integration tests."""

import os
import sys
from pathlib import Path
from typing import Dict, Generator
import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

TEST_DB_PATH = BACKEND_ROOT / "test_pharmarag.sqlite3"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["REDIS_URL"] = "memory"
os.environ["USE_LIGHTWEIGHT_EMBEDDINGS"] = "true"
os.environ["JWT_SECRET_KEY"] = "pytest-ephemeral-secret-key-for-automated-tests-only-2026"
os.environ["INITIAL_ADMIN_EMAIL"] = "admin@pharmarag.ai"
os.environ["INITIAL_ADMIN_PASSWORD"] = "PharmaAdmin2026!"

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client() -> Generator[TestClient, None, None]:
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    with TestClient(app) as test_client:
        yield test_client
    if TEST_DB_PATH.exists():
        try:
            TEST_DB_PATH.unlink()
        except OSError:
            pass


@pytest.fixture(scope="session")
def admin_headers(client: TestClient) -> Dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@pharmarag.ai", "password": "PharmaAdmin2026!"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
