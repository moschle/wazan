#!/bin/bash
# Builds and starts wazan in a container (docker/compose.yml) and opens http://localhost:8501.
# Poem texts are not part of the image; data/, tajik_corpus/, exports/ and uploads/ are mounted.
set -e
cd "$(dirname "$0")/.."

if ! command -v docker &> /dev/null; then
    echo "Docker is not installed." >&2
    exit 1
fi

mkdir -p data exports uploads tajik_corpus/corpus tajik_corpus/exports tajik_poetry_library

docker compose -f docker/compose.yml up -d --build

echo "Waiting for wazan ..."
for _ in $(seq 1 30); do
    if curl -s http://localhost:8501/_stcore/health > /dev/null 2>&1; then
        break
    fi
    sleep 2
done
echo "wazan runs at http://localhost:8501"
if [[ "$OSTYPE" == "darwin"* ]]; then
    open http://localhost:8501
elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
    xdg-open http://localhost:8501 2>/dev/null || true
fi

echo ""
echo "  docker compose -f docker/compose.yml logs -f    # logs"
echo "  docker compose -f docker/compose.yml down       # stop"
