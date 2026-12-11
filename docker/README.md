# wazan in Docker

The image contains wazan and Tesseract with the Tajik, Persian, Russian and Arabic models for OCR.
It contains no corpus texts, only the two public sample poems of `examples/`: `data/`, `tajik_corpus/`,
`exports/` and `uploads/` of the repository folder are mounted into the container at runtime.
Requires Docker with the Compose plugin (`docker compose`, not the old `docker-compose`).

## Start

From the repository folder:

```bash
docker/start.sh
```

This builds the image, starts the container and opens <http://localhost:8501>.

By hand:

```bash
docker compose -f docker/compose.yml up -d --build   # build and start
docker compose -f docker/compose.yml logs -f         # logs
docker compose -f docker/compose.yml down            # stop
```

After a change to the code, `up -d --build` builds the image again. A container from the former
`docker-compose.yml` in the repository folder has the same name; `start.sh` builds the new image
first and then replaces it if it mounts this folder's `data/`. By hand: check with
`docker inspect tajik-poetry-analyzer` that it is this folder's, then `docker rm -f tajik-poetry-analyzer`
(the data are in the mounted folders). Another port: change
`"8501:8501"` in `compose.yml`, e.g. to `"8502:8501"`.

## Files

| File | Content |
|---|---|
| `Dockerfile` | image; build context is the repository folder (`docker build -f docker/Dockerfile .`) |
| `compose.yml` | service, port and mounted folders |
| `start.sh` | builds, starts and opens the app |

What enters the image is limited by `.dockerignore` in the repository folder.

## Analysis inside the container

```bash
docker exec -it tajik-poetry-analyzer python examples/analyse.py examples/rudaki.txt
docker exec -it tajik-poetry-analyzer python examples/analyse.py /app/uploads/poem.txt
```

In Python, the package is importable as `wazan` (e.g. `from wazan.analyzer import EnhancedTajikPoemAnalyzer`).
