"""HTTP process. Calls game rules, then the store."""

from __future__ import annotations

import json
import secrets
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from game import Accepted, Game, Rejected, Status, Unchanged, judge, new_game, secret_range

# Reject an oversized body before int() or the JSON parser can raise.
MAX_BODY = 4096
MAX_GUESS = 32
from store import GameStore

app = FastAPI()
STORE = GameStore.open()
PAGE = Path(__file__).resolve().parent / "static" / "index.html"


def _public(game: Game) -> dict[str, object]:
    return {
        "id": game.id,
        "status": game.status.value,
        "tries_left": game.tries_left,
        "hint": None if game.hint is None else game.hint.value,
    }


def _rejected(game: Game) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "id": game.id,
            "status": game.status.value,
            "tries_left": game.tries_left,
            "error": "rejected",
        },
    )


@app.get("/")
def index() -> FileResponse:
    return FileResponse(PAGE)


@app.post("/api/games")
def create_game() -> dict[str, object]:
    bounds = secret_range()
    low = bounds.low
    high = bounds.high
    secret = secrets.randbelow(high - low + 1) + low
    game = new_game(str(uuid.uuid4()), secret)
    STORE.put_game(game)
    return _public(game)


@app.post("/api/games/{game_id}/guesses", response_model=None)
async def create_guess(game_id: str, request: Request) -> JSONResponse | dict[str, object]:
    game = STORE.get_game(game_id)
    if game is None:
        return JSONResponse(status_code=404, content={"error": "missing"})

    try:
        body = await request.body()
    except (ValueError, RecursionError):
        return _rejected(game)
    if len(body) > MAX_BODY:
        return _rejected(game)
    try:
        payload = json.loads(body) if body else None
    except (ValueError, RecursionError):
        payload = None
    raw = payload.get("guess") if isinstance(payload, dict) else None
    if not isinstance(raw, str) or len(raw) > MAX_GUESS:
        if game.status in (Status.won, Status.lost) and not isinstance(raw, str):
            return _public(game)
        return _rejected(game)

    try:
        verdict = judge(game, raw)
    except (ValueError, RecursionError, OverflowError):
        return _rejected(game)
    if isinstance(verdict, Accepted):
        STORE.put_game(verdict.game)
        STORE.put_guess(verdict.game, int(raw.strip()))
        return _public(verdict.game)
    if isinstance(verdict, Unchanged):
        return _public(game)
    if isinstance(verdict, Rejected):
        return _rejected(game)
    raise RuntimeError("unknown verdict")
