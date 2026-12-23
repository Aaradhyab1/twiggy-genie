import os

import pytest
from fastapi.testclient import TestClient

from backend import db
from backend.main import app


@pytest.fixture(scope="session")
def client():
    # Not localhost, to match a deployed domain.
    with TestClient(app, base_url="https://twiggy.example") as test_client:
        yield test_client


@pytest.fixture(scope="session")
def database():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    os.environ["DATABASE_URL"] = url
    db.create_tables()
    with db.pool().connection() as connection:
        connection.execute("TRUNCATE users CASCADE")
    yield
    db.pool().close()
