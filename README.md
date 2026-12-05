# Guessing game

Python game. The Chief desk builds it on branches chief/cN.

## Local image

Build a local image with Podman. These commands do not log in to a registry and do not push or publish the image. The Playwright browser is not part of this image.

```bash
podman build -t localhost/guessing-game:local -f Containerfile .
podman image exists localhost/guessing-game:local
```

Do not run `podman push`. The image stays on this machine.
