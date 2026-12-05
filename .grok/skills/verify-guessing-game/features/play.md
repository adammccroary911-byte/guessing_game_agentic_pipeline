# Play

## Sub-features

- Start a game and see an id and the status word playing.
- Submit a whole number and see Hot, Warm, Cold, or a win with an empty hint.
- Submit a letter, such as A, and see the message rejected. The try count stays at 3 and the audit gains no row.

## How to get to it (user POV)

Run `./start_game.sh`. Open the page it prints. Click Start. Type a whole number in the guess field. Click Guess. Read the status word and the hint word.

## Driving it

`scripts/check.sh unit` covers the rules and the API in seconds. `scripts/check.sh e2e` (`test_harness.py`) first runs `start_game.sh` and checks the page, a new game, and a rejected letter. It then opens the real server in headless Chromium, clicks `#start`, reads the secret from the Chroma folder, submits a guess at a known distance, and reads `#hint` text plus `getComputedStyle` color. The observable end state is exit code 0, the line `PASS start_game.sh`, and the line `OK`.

## Gotchas

The secret is only in the Chroma folder. An API check or a search of the HTML source is not this drive. Distance 0 clears `#hint`. A rejected guess does not change `#status` away from playing.
