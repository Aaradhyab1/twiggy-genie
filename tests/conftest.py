import os

import pytest
from fastapi.testclient import TestClient

from backend import db
from backend.main import app

MCP_HEADERS = {"Accept": "application/json, text/event-stream"}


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
        connection.execute("TRUNCATE users, failed_logins CASCADE")
    yield
    db.pool().close()


class Assistant:
    """Calls the MCP server the way Claude or Cursor would."""

    def __init__(self, client, token):
        self.client = client
        self.token = token

    def request(self, method, params):
        response = self.client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
            headers=MCP_HEADERS | {"Authorization": f"Bearer {self.token}"},
        )
        assert response.status_code == 200, response.text
        return response.json()["result"]

    def call(self, name, **arguments):
        result = self.request("tools/call", {"name": name, "arguments": arguments})
        assert not result["isError"], result["content"][0]["text"]
        return result["structuredContent"]

    def refused(self, name, **arguments):
        result = self.request("tools/call", {"name": name, "arguments": arguments})
        assert result["isError"], result
        return result["content"][0]["text"]


@pytest.fixture
def new_assistant(client, database):
    def create(**changes):
        profile = {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 500}
        response = client.post("/api/eval/token", json=profile | changes)
        assert response.status_code == 200, response.text
        return Assistant(client, response.json()["token"])

    return create
