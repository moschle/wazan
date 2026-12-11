#!/bin/bash
# Builds and starts wazan in a container (docker/compose.yml) and opens http://localhost:8501.
# Corpus texts are not part of the image; data/, tajik_corpus/, exports/ and uploads/ are mounted.
set -e
cd "$(dirname "$0")/.."
COMPOSE=(docker compose -f docker/compose.yml)

if ! command -v docker &> /dev/null; then
    echo "Docker is not installed." >&2
    exit 1
fi
if ! docker compose version &> /dev/null; then
    echo "The Docker Compose plugin is missing ('docker compose'); the old 'docker-compose' is not enough." >&2
    exit 1
fi

mkdir -p data exports uploads tajik_corpus/corpus tajik_corpus/exports tajik_poetry_library

# Build first: if the build fails, a running container stays untouched.
"${COMPOSE[@]}" build

# A container of the same name from the former docker-compose.yml (another Compose project) would
# block the new one. It is replaced only if it serves this repository folder (its /app/data is our
# data/); it holds no data of its own, everything is in the mounted folders.
alt=$(docker ps -a --filter name='^/tajik-poetry-analyzer$' --format '{{.Label "com.docker.compose.project"}}')
if [[ -n "$alt" && "$alt" != "wazan" ]]; then
    quelle=$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/app/data"}}{{.Source}}{{end}}{{end}}' tajik-poetry-analyzer)
    if [[ "$quelle" != "$(pwd -P)/data" ]]; then
        echo "A container tajik-poetry-analyzer of another folder is in the way ($quelle); left as it is." >&2
        exit 1
    fi
    echo "Replacing the container tajik-poetry-analyzer of the former setup ($alt)."
    docker rm -f tajik-poetry-analyzer > /dev/null
fi

"${COMPOSE[@]}" up -d

echo "Waiting for wazan ..."
bereit=0
for _ in $(seq 1 60); do
    if curl --fail --silent http://localhost:8501/_stcore/health > /dev/null 2>&1; then
        bereit=1
        break
    fi
    sleep 2
done
if [[ $bereit -ne 1 ]]; then
    echo "wazan did not start within two minutes; see: docker compose -f docker/compose.yml logs" >&2
    exit 1
fi

echo "wazan runs at http://localhost:8501"
if [[ "$OSTYPE" == "darwin"* ]]; then
    open http://localhost:8501
elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
    xdg-open http://localhost:8501 2>/dev/null || true
fi

echo ""
echo "  docker compose -f docker/compose.yml logs -f    # logs"
echo "  docker compose -f docker/compose.yml down       # stop"
