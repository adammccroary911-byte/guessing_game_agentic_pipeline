# Guessing game

Python game. One page asks a Python program to judge each guess. The program saves the game in a local folder.

## Play

From this directory:

```bash
./start_game.sh
```

The script creates `.venv` if it is missing, installs the game, and starts the page. Open http://127.0.0.1:8000/ . Click Start, type a whole number, and click Guess. Leave the script running. Closing it stops the game.

## Checks

```bash
.venv/bin/pip install playwright
.venv/bin/python -m playwright install chromium
.venv/bin/python test_harness.py
```

## Local image

Build a local image with Podman. These commands do not log in to a registry and do not push or publish the image. The Playwright browser is not part of this image.

```bash
podman build -t localhost/guessing-game:local -f Containerfile .
podman image exists localhost/guessing-game:local
```

Do not run `podman push`. The image stays on this machine.
