# wazan in Docker

The image contains wazan and Tesseract with the Tajik, Persian, Russian and Arabic models for OCR.
It contains no poem texts: `data/`, `tajik_corpus/`, `exports/` and `uploads/` of the repository
folder are mounted into the container at runtime.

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

After a change to the code, `up -d --build` builds the image again. Another port: change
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
