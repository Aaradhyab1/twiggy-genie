import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture(scope="session")
def client():
    # Not localhost, to match a deployed domain.
    with TestClient(app, base_url="https://twiggy.example") as test_client:
        yield test_client
