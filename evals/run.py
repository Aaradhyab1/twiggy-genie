"""Runs the sample requests against a running Twiggy Genie and reports how Genie did.

uv run python -m evals.run --url https://your-app.vercel.app
"""

import argparse
import json
import math
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2

from evals.judge import Turn, succeeded, violations

INTENTS = Path(__file__).parent.parent / "data/intents.json"
RESULTS = Path(__file__).parent / "results.json"
PICK_FOR_ME = "Order your top suggestion"
MAX_TURNS = 4
# Google's list price for Gemini 3.5 Flash-Lite, in dollars for a million tokens.
INPUT_PRICE = 0.30
OUTPUT_PRICE = 2.50


def talk(http: httpx2.Client, message: str) -> Turn:
    turn = Turn(message)
    started = time.monotonic()
    with http.stream("POST", "/api/chat", json={"message": message}) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data: "):
                continue
            event = json.loads(line.removeprefix("data: "))
            match event["type"]:
                case "text":
                    turn.reply += event["text"]
                case "tool":
                    turn.tools.append(event["name"])
                case "usage":
                    turn.input_tokens += event["input_tokens"]
                    turn.output_tokens += event["output_tokens"]
                case "error":
                    turn.failed = True
    turn.seconds = time.monotonic() - started
    turn.cart = http.get("/api/cart").raise_for_status().json()
    turn.orders = http.get("/api/orders").raise_for_status().json()
    return turn


def next_message(intent: dict[str, Any], turns: list[Turn]) -> str | None:
    """Plays the user: picks something if Genie only suggested, then says yes until it's ordered."""
    expect, last = intent["expect"], turns[-1]
    only_first = expect.get("asks_clarifying_question") or expect.get("refuse_or_alternative")
    if only_first or last.failed or last.orders or len(turns) == MAX_TURNS:
        return None
    return "Yes" if last.cart.get("items") else PICK_FOR_ME


def run_intent(
    connect: Callable[[], httpx2.Client], intent: dict[str, Any], pause: float
) -> list[Turn]:
    with connect() as http:
        token = http.post("/api/eval/token", json=intent["profile"]).raise_for_status().json()
        http.headers["Authorization"] = f"Bearer {token['token']}"
        turns: list[Turn] = []
        message: str | None = intent["text"]
        while message:
            turns.append(talk(http, message))
            time.sleep(pause)
            message = next_message(intent, turns)
        return turns


def percentile(values: list[float], share: float) -> float:
    return sorted(values)[max(0, math.ceil(len(values) * share) - 1)]


def summarise(results: list[dict[str, Any]], input_price: float, output_price: float) -> str:
    count = len(results)
    # Requests the model never answered say nothing about how well it does.
    answered = [result for result in results if not result["model_failed"]]
    turns = [turn for result in answered for turn in result["turns"]]
    if not turns:
        return "The model didn't answer any request. Check the key and its limits."
    tokens_in = sum(turn["input_tokens"] for turn in turns)
    tokens_out = sum(turn["output_tokens"] for turn in turns)
    cost = (tokens_in * input_price + tokens_out * output_price) / 1_000_000
    seconds = [turn["seconds"] for turn in turns]
    rows = [
        ("Requests run", count),
        ("Model unavailable", count - len(answered)),
        (
            "Task success",
            f"{sum(result['success'] for result in answered)} of {len(answered)}",
        ),
        ("Requests with a constraint violation", sum(bool(r["violations"]) for r in answered)),
        (
            "Average tool calls for each request",
            f"{sum(len(turn['tools']) for turn in turns) / len(answered):.1f}",
        ),
        (
            "Time for each reply",
            f"{percentile(seconds, 0.5):.1f} s median, {percentile(seconds, 0.95):.1f} s p95",
        ),
        (
            "Tokens for each request",
            f"{tokens_in / len(answered):,.0f} in, {tokens_out / len(answered):,.0f} out",
        ),
        ("Cost for each request at list price", f"${cost / len(answered):.4f}"),
    ]
    return "\n".join(
        ["| Measure | Result |", "| --- | --- |", *(f"| {a} | {b} |" for a, b in rows)]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--count", type=int, default=28, help="how many of the 40 requests to run")
    parser.add_argument(
        "--pause", type=float, default=15, help="seconds between messages, for free rate limits"
    )
    parser.add_argument("--input-price", type=float, default=INPUT_PRICE)
    parser.add_argument("--output-price", type=float, default=OUTPUT_PRICE)
    options = parser.parse_args()

    def connect() -> httpx2.Client:
        return httpx2.Client(base_url=options.url, timeout=120)

    results = []
    for intent in json.loads(INTENTS.read_text(encoding="utf-8"))[: options.count]:
        turns = run_intent(connect, intent, options.pause)
        result = {
            "id": intent["id"],
            "text": intent["text"],
            "success": succeeded(intent, turns),
            "violations": violations(intent, turns),
            "model_failed": any(turn.failed for turn in turns),
            "turns": [
                {
                    "message": turn.message,
                    "reply": turn.reply,
                    "tools": turn.tools,
                    "seconds": round(turn.seconds, 2),
                    "input_tokens": turn.input_tokens,
                    "output_tokens": turn.output_tokens,
                }
                for turn in turns
            ],
        }
        results.append(result)
        outcome = "no answer" if result["model_failed"] else "ok" if result["success"] else "FAILED"
        print(f"{intent['id']:>3} {outcome:<9} {intent['text']} {result['violations'] or ''}")
        # Saved as it goes, so stopping early keeps what has run.
        RESULTS.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\n{summarise(results, options.input_price, options.output_price)}")


if __name__ == "__main__":
    main()
