import os
import sys
import tempfile

# Point the app at a throwaway database BEFORE importing it.
_tmp = tempfile.mkdtemp(prefix="sentinelrag-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["JWT_SECRET"] = "test-secret"
os.environ.pop("LLM_API_KEY", None)  # force the offline extractive fallback

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


def _register_and_login(client, email, password="hunter2!"):
    r = client.post("/auth/register", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    r = client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def user_a(client):
    return _register_and_login(client, "alice@example.com")


@pytest.fixture(scope="session")
def user_b(client):
    return _register_and_login(client, "bob@example.com")


def upload_text(client, headers, filename, text):
    r = client.post(
        "/documents",
        headers=headers,
        files={"file": (filename, text.encode("utf-8"), "text/plain")},
    )
    assert r.status_code == 201, r.text
    return r.json()
