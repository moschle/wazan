# Tajik Poetry Analyzer - Dockerfile

FROM python:3.11-slim

# System dependencies for OCR and PDF processing
RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    tesseract-ocr-fas \
    tesseract-ocr-tgk \
    tesseract-ocr-rus \
    tesseract-ocr-ara \
    poppler-utils \
    libgl1 \
    libglib2.0-0 \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN pip install openpyxl

# Application code
COPY *.py ./
COPY data/ ./data/

# Multi-page app structure
COPY ansichten/ ./ansichten/
COPY assets/ ./assets/
COPY .streamlit/ ./.streamlit/
COPY tests/ ./tests/

# Create directories for volumes
RUN mkdir -p /app/exports /app/uploads /app/tajik_corpus /app/tajik_poetry_library

# Expose Streamlit port
EXPOSE 8501

# Environment
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl --fail http://localhost:8501/_stcore/health && python -m pytest -q tests/test_app.py || exit 1

# Start Streamlit
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
