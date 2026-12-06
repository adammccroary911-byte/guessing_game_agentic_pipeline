# Local image

## Sub-features

- Build the Containerfile with Podman into a local tag.
- Leave the image unpublished. Do not push it.
- Keep the Playwright browser out of the application image.
- Run pytest in the test stage. The app stage runs as a non-root user.

## How to get to it (user POV)

From a fresh checkout, run the Podman commands in the README. There is no window to open. The local image tag is the result.

## Driving it

```bash
podman build --target test -t localhost/guessing-game:test -f Containerfile .
podman run --rm --network none localhost/guessing-game:test
podman build -t localhost/guessing-game:local -f Containerfile .
podman image exists localhost/guessing-game:local
podman image inspect localhost/guessing-game:local --format '{{.Id}} {{.RepoTags}}'
```

The observable end state is exit code 0 from the test image run, exit code 0 from `podman image exists`, and an inspect line that names `localhost/guessing-game:local`. No `podman push` is run.

## Gotchas

The base image pull needs a network. `podman push` would publish the image; the README commands must not do that. An image id alone is not enough if the tag is missing.
