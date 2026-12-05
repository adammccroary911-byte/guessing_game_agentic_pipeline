---
name: verify-guessing-game
description: >-
  Launch, smoke-test, drive, and collect evidence for the guessing game.
  Use when changing this project.
user-invocable: true
---

# Verify guessing game

## Launch

Build:

```bash
python -m pip install -r requirements.txt
python -m playwright install chromium
```

Open:

```bash
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Done when the app is open at http://127.0.0.1:8000/.

## Doctor

Smoke test:

```bash
python test_harness.py
```

Run it after Launch. A failure stops the verify-change run. The harness starts its own server on a free port and does not use port 8000.

## Drive

Follow `features/README.md` and the one feature file for this change.

## Evidence

Write proof to this directory, outside the repo:

```bash
/tmp/guessing-game-evidence
```

The feature file names the artifact. Leave it there after the app closes.
