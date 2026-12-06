"""Deterministic checks against the real server, a new Chroma client, and headless Chromium."""

from __future__ import annotations

import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import chromadb
from chromadb.config import Settings
from playwright.sync_api import sync_playwright

from game import COLORS, Hint
from store import HashEmbedding

ROOT = Path(__file__).resolve().parent
EXPECTED_COLORS = {
    "Hot": "rgb(255, 0, 0)",
    "Warm": "rgb(255, 165, 0)",
    "Cold": "rgb(0, 0, 255)",
}
# Inclusive edges for a span of 20: Hot <= 2, Warm <= 5, Cold after that.
SECRET_LOW = 2
SECRET_HIGH = 14
RANGE_COPY = "The secret is a whole number from 0 to 20 inclusive."


class Failed(Exception):
    pass


def fail(message: str) -> None:
    raise Failed(message)


def assert_true(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def call(method: str, url: str, payload: dict | None = None) -> tuple[int, dict, bytes]:
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            raw = response.read()
            return response.status, json.loads(raw.decode()), raw
    except urllib.error.HTTPError as error:
        raw = error.read()
        return error.code, json.loads(raw.decode()), raw


def assert_secret_hidden(data: dict, raw: bytes, secret: int) -> None:
    assert_true(b"secret" not in raw.lower(), f"secret leaked in {raw!r}")
    for key, value in data.items():
        assert_true(key != "secret", "response has a secret key")
        if key == "tries_left":
            continue
        assert_true(value != secret and value != str(secret), f"secret value in {key}")


def open_client(path: str):
    client = chromadb.PersistentClient(
        path=path,
        settings=Settings(anonymized_telemetry=False),
    )
    embedding = HashEmbedding()
    games = client.get_collection(name="games", embedding_function=embedding)
    guesses = client.get_collection(name="guesses", embedding_function=embedding)
    return games, guesses


def game_row(path: str, game_id: str) -> dict:
    games, _guesses = open_client(path)
    found = games.get(ids=[game_id], include=["metadatas", "documents"])
    assert_true(found["ids"] == [game_id], f"missing game row {found['ids']}")
    assert_true(found["documents"][0] == game_id, "game document must be the id, not the secret")
    metadata = found["metadatas"][0]
    assert_true(isinstance(metadata["secret"], int) and not isinstance(metadata["secret"], bool), f"secret metadata {metadata['secret']!r}")
    assert_true(isinstance(metadata["tries_left"], int) and not isinstance(metadata["tries_left"], bool), f"tries metadata {metadata['tries_left']!r}")
    return metadata


def guess_rows(path: str, game_id: str) -> list[dict]:
    _games, guesses = open_client(path)
    found = guesses.get(where={"game_id": game_id}, include=["metadatas"])
    paired = list(zip(found["ids"], found["metadatas"]))
    paired.sort(key=lambda item: int(str(item[0]).rsplit(":", 1)[1]))
    rows = []
    for guess_id, metadata in paired:
        assert_true(str(guess_id).startswith(game_id + ":"), f"unexpected audit id {guess_id}")
        rows.append({"id": str(guess_id), **metadata})
    return rows


def css_color(value: str) -> str:
    return "".join(value.split())


def secret_in_window(secret: int) -> bool:
    return SECRET_LOW <= secret <= SECRET_HIGH


def assert_page_hides_secret(page, secret: int) -> None:
    """The range sentence and the tries count are allowed numbers. The secret is not."""
    text = page.inner_text("body")
    for piece in (page.inner_text("#tries"), page.inner_text("#game-id"), RANGE_COPY):
        text = text.replace(piece, "", 1)
    assert_true(
        re.search(rf"(?<!\d){re.escape(str(secret))}(?!\d)", text) is None,
        f"secret {secret} written on the page",
    )


def check_start_script() -> None:
    """The one launch command must serve the page and accept a new game."""
    script = ROOT / "start_game.sh"
    assert_true(script.is_file(), "start_game.sh is missing")
    assert_true(os.access(script, os.X_OK), "start_game.sh is not executable")
    with tempfile.TemporaryDirectory() as chroma_dir:
        port = free_port()
        env = os.environ.copy()
        env["CHROMA_PATH"] = chroma_dir
        env["PORT"] = str(port)
        env["ANONYMIZED_TELEMETRY"] = "False"
        log_path = Path(chroma_dir) / "start.log"
        log_file = open(log_path, "w", encoding="utf-8")
        proc = subprocess.Popen(
            ["bash", str(script)],
            cwd=str(ROOT),
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        base = f"http://127.0.0.1:{port}"
        try:
            wait_until_up(proc, base, log_path, timeout=180)
            with urllib.request.urlopen(base + "/", timeout=10) as response:
                page = response.read().decode()
                assert_true(response.status == 200, f"start page status {response.status}")
            for marker in ('id="guess"', 'id="status"', 'id="tries"', 'id="hint"', 'id="message"', 'id="submit"'):
                assert_true(marker in page, f"start page is missing {marker}")
            assert_true('id="start"' not in page, "page still requires a Start control")
            assert_true(RANGE_COPY in page, "range copy missing")
            assert_true("<style>" in page, "page has no designed styles")
            status, data, raw = call("POST", base + "/api/games")
            assert_true(status == 200, f"start script create {status} {data}")
            assert_true(data["status"] == "playing" and data["tries_left"] == 3, data)
            metadata = game_row(chroma_dir, data["id"])
            secret = int(metadata["secret"])
            assert_secret_hidden(data, raw, secret)
            assert_true(int(metadata["tries_left"]) == 3 and metadata["status"] == "playing", metadata)
            letter_status, letter, _letter_raw = post_guess(base, data["id"], "A")
            assert_true(letter_status == 400 and letter["error"] == "rejected", letter)
            assert_true(guess_rows(chroma_dir, data["id"]) == [], "start script saved the letter")
            print("PASS start_game.sh")
        finally:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=5)
            log_file.close()


def main() -> None:
    check_start_script()
    with tempfile.TemporaryDirectory() as chroma_dir:
        port = free_port()
        env = os.environ.copy()
        env["CHROMA_PATH"] = chroma_dir
        env["ANONYMIZED_TELEMETRY"] = "False"
        log_path = Path(chroma_dir) / "server.log"
        log_file = open(log_path, "w", encoding="utf-8")
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--log-level",
                "warning",
            ],
            cwd=str(ROOT),
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
        )
        base = f"http://127.0.0.1:{port}"
        try:
            wait_until_up(proc, base, log_path)
            check_api(base, chroma_dir)
            check_page(base, chroma_dir)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
            log_file.close()
    print("OK")


def wait_until_up(proc: subprocess.Popen, base: str, log_path: Path, timeout: int = 20) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            fail("server exited\n" + log_path.read_text(encoding="utf-8"))
        try:
            with urllib.request.urlopen(base + "/", timeout=0.5) as response:
                if response.status == 200:
                    return
        except Exception:
            time.sleep(0.1)
    fail("server did not start\n" + log_path.read_text(encoding="utf-8"))


def new_game(base: str, chroma_dir: str) -> tuple[dict, int]:
    for _ in range(200):
        status, data, raw = call("POST", base + "/api/games")
        assert_true(status == 200, f"create status {status}")
        assert_true(set(data) == {"id", "status", "tries_left", "hint"}, f"create keys {data}")
        assert_true(data["status"] == "playing", f"create status word {data}")
        assert_true(data["tries_left"] == 3, f"create tries {data}")
        assert_true(data["hint"] is None, f"create hint {data}")
        metadata = game_row(chroma_dir, data["id"])
        secret = int(metadata["secret"])
        assert_secret_hidden(data, raw, secret)
        if secret_in_window(secret):
            return data, secret
    fail(f"no secret in {SECRET_LOW}..{SECRET_HIGH}")
    raise AssertionError("unreachable")


def post_guess(base: str, game_id: str, raw_guess: str) -> tuple[int, dict, bytes]:
    return call(
        "POST",
        f"{base}/api/games/{game_id}/guesses",
        {"guess": raw_guess},
    )


def check_database(base: str, chroma_dir: str) -> None:
    """A second reader opens the same folder after the server has saved."""
    data, secret = new_game(base, chroma_dir)
    game_id = data["id"]
    first = game_row(chroma_dir, game_id)
    games, guesses = open_client(chroma_dir)
    second = games.get(ids=[game_id], include=["metadatas", "documents"])
    assert_true(second["ids"] == [game_id], f"second reader missed the game {second['ids']}")
    assert_true(second["documents"][0] == game_id, "database document stored the secret")
    meta = second["metadatas"][0]
    assert_true(int(meta["secret"]) == secret == int(first["secret"]), f"secret mismatch {meta} {first}")
    assert_true(meta["status"] == "playing" and first["status"] == "playing", meta)
    assert_true(int(meta["tries_left"]) == 3 and int(first["tries_left"]) == 3, meta)
    assert_true(meta["hint"] == "" and first["hint"] == "", meta)
    empty = guesses.get(where={"game_id": game_id}, include=["metadatas"])
    assert_true(empty["ids"] == [], f"new game already had audit rows {empty['ids']}")
    print("PASS db new game is readable by a second client")


def check_letter(base: str, chroma_dir: str) -> None:
    """A letter is the wrong type of guess. It is not a try and it is not saved."""
    data, secret = new_game(base, chroma_dir)
    game_id = data["id"]
    for letter in ("A", "a"):
        status, body, raw = post_guess(base, game_id, letter)
        assert_true(status == 400, f"letter {letter} status {status} {body}")
        assert_true(body["error"] == "rejected", body)
        assert_true(body["status"] == "playing", body)
        assert_true(body["tries_left"] == 3, body)
        assert_true("hint" not in body, body)
        assert_true(body["status"] != "won", body)
        assert_secret_hidden(body, raw, secret)
    stored = game_row(chroma_dir, game_id)
    assert_true(int(stored["tries_left"]) == 3 and stored["status"] == "playing" and stored["hint"] == "", stored)
    assert_true(guess_rows(chroma_dir, game_id) == [], "letter was written to the audit")
    print("PASS letter guess rejected")


def check_audit(base: str, chroma_dir: str) -> None:
    """Accepted guesses are an ordered audit. A letter and a guess after the end are not rows."""
    data, secret = new_game(base, chroma_dir)
    game_id = data["id"]
    post_guess(base, game_id, "A")
    assert_true(guess_rows(chroma_dir, game_id) == [], "letter opened an audit row")

    first = secret + 2
    second = secret + 5
    third = secret + 6
    expected = [
        (first, "Hot", "playing"),
        (second, "Warm", "playing"),
        (third, "Cold", "lost"),
    ]
    for guess, word, state in expected:
        status, body, _raw = post_guess(base, game_id, str(guess))
        assert_true(status == 200, f"audit guess {guess} {body}")
        assert_true(body["hint"] == word and body["status"] == state, body)

    rows = guess_rows(chroma_dir, game_id)
    assert_true(len(rows) == 3, f"audit length {rows}")
    for number, (guess, word, state) in enumerate(expected, start=1):
        row = rows[number - 1]
        assert_true(row["id"] == f"{game_id}:{number}", row)
        assert_true(row["game_id"] == game_id, row)
        assert_true(int(row["guess"]) == guess, row)
        assert_true(row["hint"] == word, row)
        assert_true(row["status"] == state, row)

    before = [row["id"] for row in rows]
    status, again, _raw = post_guess(base, game_id, str(secret))
    assert_true(status == 200 and again["status"] == "lost", again)
    after = [row["id"] for row in guess_rows(chroma_dir, game_id)]
    assert_true(after == before, f"guess after loss added an audit row {after}")
    stored = game_row(chroma_dir, game_id)
    assert_true(stored["status"] == "lost" and int(stored["tries_left"]) == 0, stored)
    print("PASS audit rows")


def check_band(base: str, chroma_dir: str, gap: int, side: int, word: str) -> None:
    data, secret = new_game(base, chroma_dir)
    guess = secret + (side * gap)
    status, body, raw = post_guess(base, data["id"], str(guess))
    assert_true(status == 200, f"distance {gap} status {status} body {body}")
    assert_true(set(body) == {"id", "status", "tries_left", "hint"}, f"band keys {body}")
    assert_true(body["status"] == "playing", f"distance {gap} game status {body}")
    assert_true(body["tries_left"] == 2, f"distance {gap} tries {body}")
    assert_true(body["hint"] == word, f"distance {gap} side {side} hint {body['hint']!r} != {word}")
    assert_secret_hidden(body, raw, secret)
    rows = guess_rows(chroma_dir, data["id"])
    assert_true(len(rows) == 1, f"audit count {rows}")
    assert_true(rows[0]["id"] == f"{data['id']}:1", f"audit id {rows[0]['id']}")
    assert_true(int(rows[0]["guess"]) == guess, f"audit guess {rows[0]}")
    assert_true(rows[0]["hint"] == word, f"audit hint {rows[0]}")
    assert_true(rows[0]["status"] == "playing", f"audit status {rows[0]}")
    stored = game_row(chroma_dir, data["id"])
    assert_true(int(stored["secret"]) == secret, "stored secret changed")
    assert_true(stored["status"] == "playing", f"stored status {stored}")
    assert_true(stored["hint"] == word, f"stored hint {stored}")
    assert_true(int(stored["tries_left"]) == 2, f"stored tries {stored}")
    print(f"PASS band {word} gap {gap} side {side}")


def check_api(base: str, chroma_dir: str) -> None:
    assert_true(COLORS[Hint.Hot] == EXPECTED_COLORS["Hot"], f"Hot color {COLORS}")
    assert_true(COLORS[Hint.Warm] == EXPECTED_COLORS["Warm"], f"Warm color {COLORS}")
    assert_true(COLORS[Hint.Cold] == EXPECTED_COLORS["Cold"], f"Cold color {COLORS}")
    assert_true(len(set(EXPECTED_COLORS.values())) == 3, "hint colors are not distinct")

    check_database(base, chroma_dir)
    check_letter(base, chroma_dir)
    check_audit(base, chroma_dir)

    check_band(base, chroma_dir, 2, 1, "Hot")
    check_band(base, chroma_dir, 2, -1, "Hot")
    check_band(base, chroma_dir, 3, 1, "Warm")
    check_band(base, chroma_dir, 5, 1, "Warm")
    check_band(base, chroma_dir, 6, 1, "Cold")

    for raw in ("0", "20"):
        data, secret = new_game(base, chroma_dir)
        assert_true(int(raw) != secret, f"window included endpoint {secret}")
        status, body, raw_body = post_guess(base, data["id"], raw)
        assert_true(status == 200, f"endpoint {raw} {body}")
        assert_true(body["status"] == "playing" and body["tries_left"] == 2, body)
        assert_true(body["hint"] in EXPECTED_COLORS, body)
        assert_secret_hidden(body, raw_body, secret)
        print(f"PASS legal endpoint {raw}")

    data, secret = new_game(base, chroma_dir)
    status, body, raw = post_guess(base, data["id"], str(secret))
    assert_true(status == 200, f"win status {status}")
    assert_true(body["status"] == "won", f"win body {body}")
    assert_true(body["hint"] is None, f"win hint {body}")
    assert_true(body["tries_left"] == 2, f"win tries {body}")
    assert_true("Hot" not in raw.decode() and "Warm" not in raw.decode() and "Cold" not in raw.decode(), raw)
    assert_secret_hidden(body, raw, secret)
    stored = game_row(chroma_dir, data["id"])
    assert_true(stored["status"] == "won", stored)
    assert_true(stored["hint"] == "", stored)
    rows = guess_rows(chroma_dir, data["id"])
    assert_true(len(rows) == 1 and rows[0]["hint"] == "" and int(rows[0]["guess"]) == secret, rows)
    print("PASS win distance 0")

    data, secret = new_game(base, chroma_dir)
    before = [row["id"] for row in guess_rows(chroma_dir, data["id"])]
    for bad in ("21", "-1", "abc", "1.5"):
        status, body, raw = post_guess(base, data["id"], bad)
        assert_true(status == 400, f"reject {bad} status {status} {body}")
        assert_true(set(body) == {"id", "status", "tries_left", "error"}, f"reject keys {body}")
        assert_true("hint" not in body, f"reject included hint {body}")
        assert_true(body["error"] == "rejected", body)
        assert_true(body["status"] == "playing", body)
        assert_true(body["tries_left"] == 3, body)
        assert_true(body["status"] != "won", body)
        assert_secret_hidden(body, raw, secret)
    after = [row["id"] for row in guess_rows(chroma_dir, data["id"])]
    assert_true(after == before == [], f"rejected guess was saved {after}")
    stored = game_row(chroma_dir, data["id"])
    assert_true(int(stored["tries_left"]) == 3 and stored["status"] == "playing" and stored["hint"] == "", stored)
    print("PASS rejected guesses")

    data, secret = new_game(base, chroma_dir)
    wrong = str(secret + 6)
    third = None
    for attempt in range(1, 4):
        status, body, raw = post_guess(base, data["id"], wrong)
        assert_true(status == 200, f"miss {attempt} {body}")
        assert_true(body["hint"] == "Cold", f"miss {attempt} hint {body}")
        if attempt < 3:
            assert_true(body["status"] == "playing", body)
            assert_true(body["tries_left"] == 3 - attempt, body)
        else:
            assert_true(body["status"] == "lost", f"third body {body}")
            assert_true(body["tries_left"] == 0, body)
            third = body
        assert_secret_hidden(body, raw, secret)
    status, again, raw = post_guess(base, data["id"], wrong)
    assert_true(status == 200, f"fourth status {status}")
    assert_true(again == third, f"fourth changed the game {again} != {third}")
    assert_secret_hidden(again, raw, secret)
    rows = guess_rows(chroma_dir, data["id"])
    assert_true(len(rows) == 3, f"guess count {rows}")
    assert_true([row["id"] for row in rows] == [f"{data['id']}:{n}" for n in (1, 2, 3)], rows)
    print("PASS three misses then unchanged")


def check_page(base: str, chroma_dir: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(base + "/", wait_until="domcontentloaded")
        opened = wait_for_playing(page, "")
        assert_true(page.locator("#start").count() == 0, "Start button is still on the page")
        assert_true(RANGE_COPY in page.inner_text("body"), "range copy is not on the screen")
        assert_true(page.inner_text("#tries").strip() == "3", "tries left was not 3")
        assert_true(page.inner_text("#hint").strip() == "", "hint line was not empty")
        assert_true(page.inner_text("#status").strip() == "playing", "game was not already playing")
        page.fill("#guess", "4")
        assert_true(page.input_value("#guess") == "4", "guess could not be typed")
        page.fill("#guess", "")
        design = page.evaluate(
            """() => {
                const card = getComputedStyle(document.querySelector('main'));
                const title = getComputedStyle(document.querySelector('h1'));
                const body = getComputedStyle(document.body);
                return {
                    pad: card.paddingTop,
                    titleSize: parseFloat(title.fontSize),
                    titleFont: title.fontFamily,
                    bodyFont: body.fontFamily,
                    bodyBg: body.backgroundColor
                };
            }"""
        )
        assert_true(design["pad"] != "0px", f"card has no spacing {design}")
        assert_true(design["titleSize"] >= 32, f"title is not designed type {design}")
        assert_true("serif" in design["titleFont"].lower(), f"title font {design}")
        assert_true(design["bodyBg"] not in ("rgba(0, 0, 0, 0)", "transparent"), f"page has no color {design}")
        opened_secret = int(game_row(chroma_dir, opened)["secret"])
        assert_page_hides_secret(page, opened_secret)
        print("PASS page opens already playing")

        seen = {}
        previous = opened
        for gap, word in ((2, "Hot"), (5, "Warm"), (6, "Cold")):
            previous, secret = start_on_page(page, chroma_dir, previous)
            page.fill("#guess", str(secret + gap))
            page.click("#submit")
            page.wait_for_function(
                "(word) => document.querySelector('#hint').textContent === word",
                arg=word,
            )
            text = page.inner_text("#hint").strip()
            color = css_color(page.evaluate("() => getComputedStyle(document.querySelector('#hint')).color"))
            assert_true(text == word, f"page hint {text!r} != {word}")
            assert_true(color == css_color(EXPECTED_COLORS[word]), f"{word} color {color}")
            assert_true(page.inner_text("#message").strip() == "", "message was not empty")
            seen[word] = color
            print(f"PASS page {word} {color}")
        assert_true(len(set(seen.values())) == 3, f"colors not distinct {seen}")

        previous, secret = start_on_page(page, chroma_dir, previous)
        page.fill("#guess", str(secret))
        page.click("#submit")
        page.wait_for_function(
            "() => document.querySelector('#status').textContent === 'won' && document.querySelector('#hint').textContent === ''"
        )
        assert_true(page.inner_text("#hint").strip() == "", "win rendered a hint word")
        assert_true(page.inner_text("#status").strip() == "won", "win status was not shown")
        assert_true(page.inner_text("#tries").strip() == "2", "win did not leave two tries")
        page.fill("#guess", "")
        assert_page_hides_secret(page, secret)
        print("PASS page won")

        previous, _secret = start_on_page(page, chroma_dir, previous)
        for bad in ("21", "-1", "1.5", "A"):
            page.fill("#guess", bad)
            page.click("#submit")
            page.wait_for_function(
                "() => document.querySelector('#message').textContent === 'rejected'"
            )
            assert_true(page.inner_text("#message").strip() == "rejected", f"rejected message {bad}")
            assert_true(page.inner_text("#status").strip() == "playing", f"reject used the game {bad}")
            assert_true(page.inner_text("#hint").strip() == "", f"reject rendered a hint {bad}")
            assert_true(page.inner_text("#tries").strip() == "3", f"reject spent a try {bad}")
        print("PASS page rejected")
        browser.close()


def wait_for_playing(page, previous: str) -> str:
    page.wait_for_function(
        """(prev) => {
            const idNode = document.querySelector('#game-id');
            const statusNode = document.querySelector('#status');
            const hintNode = document.querySelector('#hint');
            const triesNode = document.querySelector('#tries');
            const guess = document.querySelector('#guess');
            if (!idNode || !statusNode || !hintNode || !triesNode || !guess) {
                return false;
            }
            const id = idNode.textContent.trim();
            return Boolean(id) && id !== prev && statusNode.textContent.trim() === 'playing'
                && hintNode.textContent === '' && triesNode.textContent.trim() === '3' && !guess.disabled;
        }""",
        arg=previous,
    )
    return page.inner_text("#game-id").strip()


def start_on_page(page, chroma_dir: str, previous: str) -> tuple[str, int]:
    page.goto(page.url, wait_until="domcontentloaded")
    game_id = wait_for_playing(page, previous)
    for _ in range(200):
        metadata = game_row(chroma_dir, game_id)
        secret = int(metadata["secret"])
        if secret_in_window(secret):
            return game_id, secret
        previous_id = game_id
        page.goto(page.url, wait_until="domcontentloaded")
        game_id = wait_for_playing(page, previous_id)
    fail(f"page never drew a secret in {SECRET_LOW}..{SECRET_HIGH}")
    raise AssertionError("unreachable")


if __name__ == "__main__":
    try:
        main()
    except Failed as error:
        print(f"FAIL {error}", file=sys.stderr)
        sys.exit(1)
