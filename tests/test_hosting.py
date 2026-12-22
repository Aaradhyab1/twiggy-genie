import json

from backend.main import STREAM_TEST_REPLY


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
