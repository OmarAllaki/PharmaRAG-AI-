"""Pytest fixtures for MediRAG backend unit and integration tests."""

import os
import sys
from pathlib import Path
from typing import Dict, Generator
import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

TEST_DB_PATH = BACKEND_ROOT / "test_medirag.sqlite3"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["REDIS_URL"] = "memory"
os.environ["USE_LIGHTWEIGHT_EMBEDDINGS"] = "true"
os.environ["DISABLE_OLLAMA_PROBE"] = "true"
os.environ["LLM_PROVIDER"] = "ollama"
os.environ["OLLAMA_MODEL"] = "llama3"
os.environ["LLM_API_KEY"] = ""
os.environ.pop("OPENAI_API_KEY", None)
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
        "/api/auth/login",
        json={"email": "admin@pharmarag.ai", "password": "PharmaAdmin2026!"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
