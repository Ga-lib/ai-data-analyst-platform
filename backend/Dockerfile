FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Run as a non-root user. Uploads and reports are written under /app/storage.
RUN useradd --create-home appuser \
    && mkdir -p /app/storage/uploads /app/storage/reports /app/storage/cache \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Render and similar hosts set PORT; default to 8000 locally.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
