import json

import pytest
from fastapi.testclient import TestClient

from backend.main import STREAM_TEST_REPLY, app

MCP_HEADERS = {"Accept": "application/json, text/event-stream"}


@pytest.fixture(scope="module")
def client():
    # Not localhost, to match a deployed domain.
    with TestClient(app, base_url="https://twiggy.example") as test_client:
        yield test_client


def call_mcp(client, method, params, headers=None):
    response = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        headers=MCP_HEADERS | (headers or {}),
    )
    assert response.status_code == 200, response.text
    return response.json()["result"]


def test_mcp_lists_a_typed_tool(client):
    tools = call_mcp(client, "tools/list", {})["tools"]
    assert [tool["name"] for tool in tools] == ["hosting_check"]
    assert tools[0]["outputSchema"]["properties"]["bearer_token_received"]["type"] == "boolean"


@pytest.mark.parametrize(
    ("headers", "expected"), [({}, False), ({"Authorization": "Bearer example"}, True)]
)
def test_mcp_tool_sees_the_bearer_token(client, headers, expected):
    params = {"name": "hosting_check", "arguments": {}}
    result = call_mcp(client, "tools/call", params, headers)
    assert result["structuredContent"]["bearer_token_received"] is expected
    assert "example" not in json.dumps(result)


def test_stream_sends_the_whole_reply_in_pieces(client):
    with client.stream("GET", "/api/stream-test") as response:
        assert response.headers["content-type"].startswith("text/event-stream")
        events = [
            json.loads(line.removeprefix("data: "))
            for line in response.iter_lines()
            if line.startswith("data: ")
        ]
    assert events[-1] == {"done": True}
    assert "".join(event["text"] for event in events[:-1]).strip() == STREAM_TEST_REPLY
