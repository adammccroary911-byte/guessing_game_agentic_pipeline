# Guessing game

Python game. One page asks a Python program to judge each guess. The program saves the game in a local folder.

This repo is also the first project delivered with the Chief desk from [Agentic_Workflow_Delivery](https://github.com/adammccroary911-byte/Agentic_Workflow_Delivery). See [AGENTS.md](AGENTS.md) for how agents work here.

## Play

From this directory:

```bash
./start_game.sh
```

The script creates `.venv` if it is missing, installs the game, and starts the page. Open http://127.0.0.1:8000/ . A game is already playing. Type a whole number from 0 to 20 and click Guess. Leave the script running. Closing it stops the game.

## Checks

One command for people, agents, and CI:

```bash
./start_game.sh   # once, to make .venv; stop it with Ctrl-C
.venv/bin/pip install -r requirements-e2e.txt
.venv/bin/python -m playwright install chromium
scripts/check.sh unit   # pytest: rules, API, saved data. Seconds
scripts/check.sh e2e    # start_game.sh, real server, headless Chromium
scripts/check.sh all
```

| File | What it proves |
|---|---|
| `tests/test_game.py` | Hint bands on both sides, a win, bad input costs no try, three misses lose |
| `tests/test_api.py` | The API hides the secret, rejects bad bodies with 400, and saves to Chroma |
| `test_harness.py` | `start_game.sh` works, and the page shows each hint in its colour |

## Local image

Build with Podman. These commands do not log in to a registry and do not push or publish the image.

```bash
podman build --target test -t localhost/guessing-game:test .
podman run --rm --network none localhost/guessing-game:test
podman build -t localhost/guessing-game:local .
podman run --rm -p 127.0.0.1:8000:8000 localhost/guessing-game:local
```

The app image runs as a non-root user and holds only the app files. The Playwright browser is not part of it.

## CI

| Pipeline | Runs on | Jobs |
|---|---|---|
| [`feature.yml`](.github/workflows/feature.yml) | push to any branch but main, PR into main | gitleaks on new commits, unit, e2e, image tests and app smoke |
| [`main.yml`](.github/workflows/main.yml) | push to main, manual | the same, with gitleaks on the full history |

Both use a read-only token and no secrets. Nothing is pushed to a registry.
