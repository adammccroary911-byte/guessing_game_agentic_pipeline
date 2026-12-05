# Agents in this repo

Deliver changes here with the Chief desk: `/chief` and the goal. The desk's rules live in its skills. This file only holds what is specific to this project.

## Project check

`scripts/check.sh unit` is the check every Engineer runs before handoff. QA runs `scripts/check.sh all` on the signed SHA. CI runs both and the image build.

## Module owners

| Path | Owns | Rule |
|---|---|---|
| `game.py` | the rules | Pure. No HTTP, no store. |
| `store.py` | Chroma | No rules. |
| `app.py` | HTTP | Calls `game.judge`, saves only on Accepted. |
| `static/index.html` | the page | Colours match `game.COLORS`. |
| `Containerfile`, `.github/workflows/` | build and CI | One package owns these. Others depend on it. |

A change that touches two rows crosses a boundary and gets an Architect ADR.

## Acceptance kinds this project needs

Every brief covers a bad guess (error), saved data (persist), and `start_game.sh` (run), as well as the happy path. The first run missed these and needed a follow-up pull request.

## Memory

Lessons from past runs are in [brain/desk.md](brain/desk.md). Read it at Plan.
