"""Guessing-game rules. No HTTP and no database."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re

_WHOLE_NUMBER = re.compile(r"^[0-9]+$")


class Status(str, Enum):
    playing = "playing"
    won = "won"
    lost = "lost"


class Hint(str, Enum):
    Hot = "Hot"
    Warm = "Warm"
    Cold = "Cold"


# Copied by the page. Distance 0 is a win, not one of these words.
COLORS = {
    Hint.Hot: "rgb(255, 0, 0)",
    Hint.Warm: "rgb(255, 165, 0)",
    Hint.Cold: "rgb(0, 0, 255)",
}


@dataclass
class Game:
    id: str
    secret: int
    status: Status
    tries_left: int
    hint: Hint | None


@dataclass(frozen=True)
class Accepted:
    game: Game


@dataclass(frozen=True)
class Rejected:
    pass


@dataclass(frozen=True)
class Unchanged:
    pass


Verdict = Accepted | Rejected | Unchanged


def new_game(game_id: str, secret: int) -> Game:
    return Game(
        id=game_id,
        secret=secret,
        status=Status.playing,
        tries_left=3,
        hint=None,
    )


def judge(game: Game, raw: str) -> Verdict:
    """Only rule call. Does not mutate `game`."""
    if game.status in (Status.won, Status.lost):
        return Unchanged()

    text = raw.strip()
    if _WHOLE_NUMBER.match(text) is None:
        return Rejected()

    guess = int(text)
    if guess < 1 or guess > 100:
        return Rejected()

    tries_left = game.tries_left - 1
    gap = abs(guess - game.secret)
    if gap == 0:
        return Accepted(
            Game(
                id=game.id,
                secret=game.secret,
                status=Status.won,
                tries_left=tries_left,
                hint=None,
            )
        )

    if gap <= 5:
        hint = Hint.Hot
    elif gap <= 15:
        hint = Hint.Warm
    else:
        hint = Hint.Cold

    status = Status.lost if tries_left == 0 else Status.playing
    return Accepted(
        Game(
            id=game.id,
            secret=game.secret,
            status=status,
            tries_left=tries_left,
            hint=hint,
        )
    )
