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
podman build -t localhost/guessing-game:local -f Containerfile .
```

Open:

```bash
podman image inspect localhost/guessing-game:local --format '{{.Id}} {{.RepoTags}}'
```

Done when the inspect command prints an image id and the local tag `localhost/guessing-game:local`.

## Doctor

Smoke test:

```bash
podman image exists localhost/guessing-game:local
```

Run it after Launch. A failure stops the verify-change run.

## Drive

Follow `features/README.md` and the one feature file for this change.

## Evidence

Write proof to this directory, outside the repo:

```bash
/tmp/guessing-game-verify
```

The feature file names the artifact. Leave it there after the app closes.
