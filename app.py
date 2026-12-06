"""HTTP process. Calls game rules, then the store."""

from __future__ import annotations

import secrets
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from game import Accepted, Game, Rejected, Status, Unchanged, judge, new_game, secret_range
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

    payload = await request.json()
    raw = payload.get("guess") if isinstance(payload, dict) else None
    if not isinstance(raw, str):
        if game.status in (Status.won, Status.lost):
            return _public(game)
        return _rejected(game)

    verdict = judge(game, raw)
    if isinstance(verdict, Accepted):
        STORE.put_game(verdict.game)
        STORE.put_guess(verdict.game, int(raw.strip()))
        return _public(verdict.game)
    if isinstance(verdict, Unchanged):
        return _public(game)
    if isinstance(verdict, Rejected):
        return _rejected(game)
    raise RuntimeError("unknown verdict")
