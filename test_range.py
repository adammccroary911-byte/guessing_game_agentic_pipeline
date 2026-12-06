"""Acceptance checks for the shared 0-through-20 secret range."""

from __future__ import annotations

import os
import tempfile

os.environ["CHROMA_PATH"] = tempfile.mkdtemp(prefix="guess-range-")
os.environ["ANONYMIZED_TELEMETRY"] = "False"

from fastapi.testclient import TestClient  # noqa: E402

import app  # noqa: E402
from game import COLORS, Hint, judge, new_game, secret_range  # noqa: E402
from store import GameStore  # noqa: E402

client = TestClient(app.app)
HINT_WORDS = {Hint.Hot.value, Hint.Warm.value, Hint.Cold.value}


def fail(message: str) -> None:
    raise SystemExit(message)


def assert_true(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def saved_game(game_id: str) -> dict:
    store = GameStore.open()
    found = store.games.get(ids=[game_id], include=["metadatas"])
    assert_true(found["ids"] == [game_id], f"missing save {found['ids']}")
    return found["metadatas"][0]


def saved_guesses(game_id: str) -> list[dict]:
    store = GameStore.open()
    found = store.guesses.get(where={"game_id": game_id}, include=["metadatas"])
    paired = list(zip(found["ids"], found["metadatas"]))
    paired.sort(key=lambda item: int(str(item[0]).rsplit(":", 1)[1]))
    return [{"id": str(guess_id), **metadata} for guess_id, metadata in paired]


def create(draw: int | None = None):
    if draw is None:
        return client.post("/api/games")
    original = app.secrets.randbelow
    app.secrets.randbelow = lambda _span: draw
    try:
        return client.post("/api/games")
    finally:
        app.secrets.randbelow = original


def public_guess(game_id: str, raw: str):
    return client.post(f"/api/games/{game_id}/guesses", json={"guess": raw})


def check_range_object() -> None:
    bounds = secret_range()
    assert_true(bounds.low == 0 and bounds.high == 20, f"range {bounds}")
    assert_true(bounds.high - bounds.low == 20, "span is not 20")
    print("PASS secret_range")


def check_endpoints_accepted() -> None:
    """AC-4: 0 and 20 are legal guesses when they are not the secret."""
    for raw, draw in (("0", 10), ("20", 10)):
        created = create(draw)
        assert_true(created.status_code == 200, created.text)
        game_id = created.json()["id"]
        response = public_guess(game_id, raw)
        body = response.json()
        assert_true(response.status_code == 200, f"guess {raw} {body}")
        assert_true(body["status"] == "playing", body)
        assert_true(body["tries_left"] == 2, body)
        assert_true(body["hint"] in HINT_WORDS, body)
        assert_true("secret" not in response.text, response.text)
        print(f"PASS accepted endpoint {raw} hint {body['hint']}")


def check_near_and_far_from_zero() -> None:
    """AC-5: secret 0, guess 1 and guess 20 are different colored hints."""
    hints = {}
    for raw in ("1", "20"):
        created = create(0)
        game_id = created.json()["id"]
        stored = saved_game(game_id)
        assert_true(int(stored["secret"]) == 0, stored)
        response = public_guess(game_id, raw)
        body = response.json()
        assert_true(response.status_code == 200, body)
        assert_true(body["tries_left"] == 2, body)
        assert_true(body["hint"] in HINT_WORDS, body)
        color = COLORS[Hint(body["hint"])]
        assert_true(color.startswith("rgb("), color)
        hints[raw] = (body["hint"], color)
        print(f"PASS secret 0 guess {raw} {body['hint']} {color}")
    assert_true(hints["1"][0] != hints["20"][0], hints)
    assert_true(hints["1"][1] != hints["20"][1], hints)
    direct_near = judge(new_game("near", 0), "1")
    direct_far = judge(new_game("far", 0), "20")
    assert_true(direct_near.game.hint == Hint.Hot, direct_near)
    assert_true(direct_far.game.hint == Hint.Cold, direct_far)


def check_rejections_spend_no_try() -> None:
    """AC-6: 21, -1, 1.5, and a letter are rejected."""
    created = create(7)
    game_id = created.json()["id"]
    for raw in ("21", "-1", "1.5", "A"):
        response = public_guess(game_id, raw)
        body = response.json()
        assert_true(response.status_code == 400, f"{raw} {body}")
        assert_true(body["error"] == "rejected", body)
        assert_true(body["status"] == "playing", body)
        assert_true(body["tries_left"] == 3, body)
        assert_true("hint" not in body, body)
        assert_true(not any(word in response.text for word in HINT_WORDS), response.text)
        print(f"PASS rejected {raw}")
    stored = saved_game(game_id)
    assert_true(int(stored["tries_left"]) == 3, stored)
    assert_true(saved_guesses(game_id) == [], "rejected guess was saved")


def check_save_after_miss_then_reject() -> None:
    """AC-8: an accepted miss is stored; a later reject adds no guess row."""
    created = create(4)
    body = created.json()
    game_id = body["id"]
    assert_true("secret" not in created.text, created.text)
    miss = public_guess(game_id, "0")
    miss_body = miss.json()
    assert_true(miss.status_code == 200, miss_body)
    assert_true(miss_body["tries_left"] == 2, miss_body)
    assert_true(miss_body["hint"] in HINT_WORDS, miss_body)
    stored = saved_game(game_id)
    secret = stored["secret"]
    assert_true(type(secret) is int and 0 <= secret <= 20, stored)
    assert_true(int(stored["tries_left"]) == 2, stored)
    rows = saved_guesses(game_id)
    assert_true(len(rows) == 1 and int(rows[0]["guess"]) == 0, rows)
    rejected = public_guess(game_id, "21")
    assert_true(rejected.status_code == 400, rejected.text)
    again = saved_guesses(game_id)
    assert_true(len(again) == 1 and again[0]["id"] == rows[0]["id"], again)
    stored_after = saved_game(game_id)
    assert_true(int(stored_after["tries_left"]) == 2, stored_after)
    assert_true(stored_after["secret"] == secret, stored_after)
    print("PASS save keeps the miss and ignores the reject")


def check_draw_uses_shared_range() -> None:
    low_game = create(0)
    high_game = create(20)
    low_secret = int(saved_game(low_game.json()["id"])["secret"])
    high_secret = int(saved_game(high_game.json()["id"])["secret"])
    assert_true(low_secret == 0, low_secret)
    assert_true(high_secret == 20, high_secret)
    for _ in range(30):
        response = create()
        secret = int(saved_game(response.json()["id"])["secret"])
        assert_true(type(secret) is int and 0 <= secret <= 20, secret)
        assert_true("secret" not in response.text, response.text)
    print("PASS draw stays inside 0 through 20")


def main() -> None:
    check_range_object()
    check_endpoints_accepted()
    check_near_and_far_from_zero()
    check_rejections_spend_no_try()
    check_save_after_miss_then_reject()
    check_draw_uses_shared_range()
    print("OK")


if __name__ == "__main__":
    main()
