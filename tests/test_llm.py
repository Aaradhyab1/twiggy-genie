import asyncio
import json
from functools import partial

import httpx2
import pytest

from backend import llm

SIGNATURE = {"google": {"thought_signature": "abc"}}


def chunk(**delta):
    return {"choices": [{"delta": delta}]}


def streamed(*chunks):
    lines = [f"data: {json.dumps(item)}\n\n" for item in chunks]
    return httpx2.Response(200, text="".join(lines) + "data: [DONE]\n\n")


@pytest.fixture
def answers(monkeypatch):
    """Set the reply for each provider. Requests that were sent end up in the list."""
    replies, requests = {}, []

    def handle(request):
        name = "gemini" if "google" in request.url.host else "groq"
        requests.append((name, json.loads(request.content)))
        return replies[name]

    monkeypatch.setenv("GEMINI_API_KEY", "gemini-key")
    monkeypatch.setenv("GROQ_API_KEY", "groq-key")
    transport = httpx2.MockTransport(handle)
    monkeypatch.setattr(llm.httpx2, "AsyncClient", partial(httpx2.AsyncClient, transport=transport))
    return replies, requests


def ask(messages=()):
    async def collect():
        return [part async for part in llm.Model().ask(list(messages), [])]

    return asyncio.run(collect())


def test_text_arrives_in_pieces(answers):
    replies, _ = answers
    usage = {"choices": [], "usage": {"prompt_tokens": 12, "completion_tokens": 3}}
    replies["gemini"] = streamed(chunk(content="Hello "), chunk(content="there"), usage)
    first, second, reply = ask()
    assert (first, second) == ("Hello ", "there")
    assert reply.message == {"role": "assistant", "content": "Hello there"}
    assert (reply.provider, reply.input_tokens, reply.output_tokens) == ("gemini", 12, 3)


def test_a_tool_call_sent_in_pieces(answers):
    replies, _ = answers
    start = {"index": 0, "id": "c1", "function": {"name": "get_menu", "arguments": '{"rest'}}
    end = {"index": 0, "function": {"arguments": 'aurant_id": "R001"}'}}
    replies["gemini"] = streamed(
        chunk(tool_calls=[start | {"extra_content": SIGNATURE}]), chunk(tool_calls=[end])
    )
    [reply] = ask()
    [call] = reply.message["tool_calls"]
    assert call["function"] == {"name": "get_menu", "arguments": '{"restaurant_id": "R001"}'}
    assert call["extra_content"] == SIGNATURE


def test_a_lone_provider_gets_a_second_try(answers, monkeypatch):
    replies, requests = answers
    monkeypatch.delenv("GROQ_API_KEY")
    monkeypatch.setattr(llm, "RETRY_AFTER", 0)
    replies["gemini"] = httpx2.Response(503)
    with pytest.raises(llm.ModelError):
        ask([])
    assert [name for name, _ in requests] == ["gemini", "gemini"]


def test_groq_takes_over_when_gemini_is_busy(answers):
    replies, requests = answers
    replies["gemini"] = httpx2.Response(429, text="quota")
    replies["groq"] = streamed(chunk(content="Hi"))
    call = {"id": "c1", "type": "function", "function": {"name": "view_cart", "arguments": "{}"}}
    message = {"role": "assistant", "content": "", "tool_calls": [call]}
    signed = message | {"tool_calls": [call | {"extra_content": SIGNATURE}]}

    *_, reply = ask([signed])

    assert reply.provider == "groq"
    # Gemini needs its signature back, and Groq refuses it.
    assert [(name, body["messages"]) for name, body in requests] == [
        ("gemini", [signed]),
        ("groq", [message]),
    ]


def test_no_switch_after_text_was_shown(answers):
    replies, requests = answers
    replies["gemini"] = httpx2.Response(
        200, text=f"data: {json.dumps(chunk(content='Hi'))}\n\ndata: {{"
    )
    with pytest.raises(llm.ModelError):
        ask()
    assert [name for name, _ in requests] == ["gemini"]


def test_every_model_failing_is_an_error(answers):
    replies, _ = answers
    replies["gemini"] = replies["groq"] = httpx2.Response(500)
    with pytest.raises(llm.ModelError):
        ask()


def test_no_keys_is_an_error(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(llm.ModelError):
        ask()
