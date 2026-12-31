FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg tesseract-ocr tesseract-ocr-hin tesseract-ocr-tel \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system vaultiavi \
    && useradd --system --gid vaultiavi --home-dir /home/vaultiavi vaultiavi
WORKDIR /app
COPY backend/requirements.txt backend/requirements-media.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-media.txt
COPY backend/ ./
RUN mkdir -p /app/private_uploads \
    && chown -R vaultiavi:vaultiavi /app /home/vaultiavi
USER vaultiavi
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]