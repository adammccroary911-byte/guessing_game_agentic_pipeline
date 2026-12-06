"""HTTP API against a real Chroma folder, through FastAPI's test client."""

import chromadb
import pytest
from chromadb.config import Settings
from fastapi.testclient import TestClient

import app as app_module
from app import MAX_BODY, MAX_GUESS
from store import HashEmbedding, chroma_path


@pytest.fixture(scope="module")
def client():
    with TestClient(app_module.app) as c:
        yield c


def secret_of(game_id):
    return app_module.STORE.get_game(game_id).secret


def start(client):
    r = client.post("/api/games")
    assert r.status_code == 200
    return r.json()


def test_page_has_the_controls(client):
    r = client.get("/")
    assert r.status_code == 200 and 'id="start"' not in r.text and 'id="guess"' in r.text
    assert "0 to 20" in r.text


def test_new_game_hides_the_secret(client):
    data = start(client)
    assert data["status"] == "playing" and data["tries_left"] == 3 and data["hint"] is None
    assert "secret" not in data


def test_warm_guess_then_win(client):
    data = start(client)
    secret = secret_of(data["id"])
    near = secret + 3 if secret <= 17 else secret - 3
    r = client.post(f"/api/games/{data['id']}/guesses", json={"guess": str(near)})
    assert r.json()["hint"] == "Warm" and r.json()["tries_left"] == 2
    r = client.post(f"/api/games/{data['id']}/guesses", json={"guess": str(secret)})
    assert r.json()["status"] == "won" and r.json()["hint"] is None


@pytest.mark.parametrize("body", [{"guess": "A"}, {"guess": 5}, {}, ["5"]])
def test_bad_guess_is_rejected_and_not_saved(client, body):
    data = start(client)
    r = client.post(f"/api/games/{data['id']}/guesses", json=body)
    assert r.status_code == 400 and r.json()["error"] == "rejected" and r.json()["tries_left"] == 3
    assert app_module.STORE.guess_ids(data["id"]) == []


def test_body_that_is_not_json_is_rejected_not_a_crash(client):
    data = start(client)
    r = client.post(f"/api/games/{data['id']}/guesses", content=b"not json",
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 400 and r.json()["error"] == "rejected"


def test_unknown_game_is_404(client):
    r = client.post("/api/games/nope/guesses", json={"guess": "5"})
    assert r.status_code == 404


def test_game_and_guesses_persist_for_a_new_client(client):
    data = start(client)
    secret = secret_of(data["id"])
    miss = 1 if secret != 1 else 2
    client.post(f"/api/games/{data['id']}/guesses", json={"guess": str(miss)})
    fresh = chromadb.PersistentClient(path=chroma_path(), settings=Settings(anonymized_telemetry=False))
    games = fresh.get_collection("games", embedding_function=HashEmbedding())
    guesses = fresh.get_collection("guesses", embedding_function=HashEmbedding())
    row = games.get(ids=[data["id"]], include=["metadatas"])["metadatas"][0]
    assert row["tries_left"] == 2 and row["status"] == "playing"
    saved = guesses.get(where={"game_id": data["id"]}, include=["metadatas"])["metadatas"]
    assert [m["guess"] for m in saved] == [miss]


def test_overlong_guess_is_rejected_not_a_crash(client):
    data = start(client)
    r = client.post(f"/api/games/{data['id']}/guesses", json={"guess": "1" * (MAX_GUESS + 1)})
    assert r.status_code == 400 and r.json()["error"] == "rejected" and r.json()["tries_left"] == 3
    assert app_module.STORE.guess_ids(data["id"]) == []


def test_overlong_body_is_rejected_not_a_crash(client):
    data = start(client)
    body = b'{"guess":"' + b"1" * (MAX_BODY + 1) + b'"}'
    r = client.post(
        f"/api/games/{data['id']}/guesses",
        content=body,
        headers={"Content-Type": "application/json"},
    )
    assert r.status_code == 400 and r.json()["error"] == "rejected" and r.json()["tries_left"] == 3


def test_recursive_json_is_rejected_not_a_crash(client, monkeypatch):
    data = start(client)

    def boom(*_args, **_kwargs):
        raise RecursionError("too deep")

    monkeypatch.setattr(app_module.json, "loads", boom)
    r = client.post(
        f"/api/games/{data['id']}/guesses",
        content=b'{"guess":"5"}',
        headers={"Content-Type": "application/json"},
    )
    monkeypatch.undo()
    assert r.status_code == 400 and r.json()["error"] == "rejected" and r.json()["tries_left"] == 3
