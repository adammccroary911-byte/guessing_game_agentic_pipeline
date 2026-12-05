"""Chroma folder for games and accepted guesses. No game rules."""

from __future__ import annotations

import hashlib
import os
from typing import Any

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction
from chromadb.config import Settings
from chromadb.utils.embedding_functions import register_embedding_function

from game import Game, Hint, Status


def _vector(text: str) -> list[float]:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return [byte / 255.0 for byte in digest[:16]]


def _texts(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    return [str(item) for item in value]


@register_embedding_function
class HashEmbedding(EmbeddingFunction[Documents]):
    """Local SHA-256 embedding named local-hash. Tests must not download a model."""

    def __init__(self) -> None:
        pass

    def __call__(self, input: Documents) -> list[list[float]]:
        return [_vector(text) for text in _texts(input)]

    def embed_documents(self, input: Documents) -> list[list[float]]:
        return self.__call__(input)

    def embed_query(self, input: Documents) -> list[list[float]]:
        return self.__call__(input)

    @staticmethod
    def name() -> str:
        return "local-hash"

    def get_config(self) -> dict[str, Any]:
        return {}

    @staticmethod
    def build_from_config(config: dict[str, Any]) -> "HashEmbedding":
        return HashEmbedding()


def chroma_path() -> str:
    return os.environ.get("CHROMA_PATH") or "./chroma_data"


class GameStore:
    def __init__(self, games: Any, guesses: Any) -> None:
        self.games = games
        self.guesses = guesses

    @classmethod
    def open(cls, path: str | None = None) -> "GameStore":
        folder = path or chroma_path()
        os.makedirs(folder, exist_ok=True)
        client = chromadb.PersistentClient(
            path=folder,
            settings=Settings(anonymized_telemetry=False),
        )
        embedding = HashEmbedding()
        games = client.get_or_create_collection(
            name="games",
            embedding_function=embedding,
        )
        guesses = client.get_or_create_collection(
            name="guesses",
            embedding_function=embedding,
        )
        return cls(games, guesses)

    def put_game(self, game: Game) -> None:
        self.games.upsert(
            ids=[game.id],
            documents=[game.id],
            metadatas=[_game_metadata(game)],
        )

    def put_guess(self, game: Game, guess: int) -> None:
        number = len(self.guess_ids(game.id)) + 1
        hint = "" if game.hint is None else game.hint.value
        self.guesses.upsert(
            ids=[f"{game.id}:{number}"],
            documents=[f"{game.id}:{number}"],
            metadatas=[
                {
                    "game_id": game.id,
                    "guess": int(guess),
                    "hint": hint,
                    "status": game.status.value,
                }
            ],
        )

    def get_game(self, game_id: str) -> Game | None:
        found = self.games.get(ids=[game_id], include=["metadatas"])
        if not found["ids"]:
            return None
        return _game_from_metadata(game_id, found["metadatas"][0])

    def guess_ids(self, game_id: str) -> list[str]:
        found = self.guesses.get(where={"game_id": game_id}, include=["metadatas"])
        ids = [str(item) for item in found["ids"]]
        return sorted(ids, key=lambda item: int(item.rsplit(":", 1)[1]))


def _game_metadata(game: Game) -> dict[str, Any]:
    return {
        "secret": int(game.secret),
        "tries_left": int(game.tries_left),
        "status": game.status.value,
        "hint": "" if game.hint is None else game.hint.value,
    }


def _game_from_metadata(game_id: str, metadata: dict[str, Any]) -> Game:
    hint_text = metadata.get("hint") or ""
    hint = Hint(hint_text) if hint_text else None
    return Game(
        id=game_id,
        secret=int(metadata["secret"]),
        status=Status(metadata["status"]),
        tries_left=int(metadata["tries_left"]),
        hint=hint,
    )
