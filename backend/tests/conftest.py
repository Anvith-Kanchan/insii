from __future__ import annotations

import os
import re
from pathlib import Path

# Set configuration before importing the application module.
TEST_ROOT = Path("/tmp/insii-pytest")
TEST_ROOT.mkdir(parents=True, exist_ok=True)
os.environ["APP_ENV"] = "test"
os.environ["APP_SECRET_KEY"] = "test-secret-not-for-deployment-0000000000000000"
os.environ["DATABASE_URL"] = "sqlite:///" + str(TEST_ROOT / "test.db")
os.environ["STORAGE_DIR"] = str(TEST_ROOT / "objects")
os.environ["SEED_DEMO"] = "true"
os.environ["SESSION_HTTPS_ONLY"] = "false"
os.environ["MAX_UPLOAD_MB"] = "8"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine, init_database
from app.main import app


@pytest.fixture
def client():
    Base.metadata.drop_all(bind=engine)
    init_database()
    if engine.dialect.name == "sqlite":
        with engine.begin() as connection:
            connection.exec_driver_sql("DELETE FROM clause_fts")
    with TestClient(app) as test_client:
        yield test_client


def get_csrf(client: TestClient) -> str:
    response = client.get("/login")
    match = re.search(r'name="csrf_token" value="([^"]+)', response.text)
    if not match:
        response = client.get("/")
        match = re.search(r'<meta name="csrf-token" content="([^"]+)', response.text)
    assert match
    return match.group(1)


def sign_in(client: TestClient, email: str = "policyholder@insii.demo", password: str = "InsiiDemo2026!") -> None:
    token = get_csrf(client)
    response = client.post("/login", data={"csrf_token": token, "email": email, "password": password})
    assert response.status_code == 200
    assert "/login" not in str(response.url)


def get_case_id(client: TestClient) -> str:
    rows = client.get("/api/cases").json()
    assert rows
    return rows[0]["id"]
