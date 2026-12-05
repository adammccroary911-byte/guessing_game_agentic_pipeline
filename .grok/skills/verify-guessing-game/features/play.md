# Play

## Sub-features

- Start a game and see an id and the status word playing.
- Submit a whole number and see Hot, Warm, Cold, or a win with an empty hint.
- Submit text that is not a whole number and see the message rejected while status stays playing.

## How to get to it (user POV)

Open the page. Click Start. Type a whole number in the guess field. Click Guess. Read the status word and the hint word.

## Driving it

`python test_harness.py` opens the real server in headless Chromium, clicks `#start`, reads the secret from the Chroma folder, submits a guess at a known distance, and reads `#hint` text plus `getComputedStyle` color. The observable end state is exit code 0 and the line `OK`.

## Gotchas

The secret is only in the Chroma folder. An API check or a search of the HTML source is not this drive. Distance 0 clears `#hint`. A rejected guess does not change `#status` away from playing.
