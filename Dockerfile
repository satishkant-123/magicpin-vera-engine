FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY bot.py pytest.ini ./
COPY app ./app
COPY expanded ./expanded
COPY scripts ./scripts

EXPOSE 8080

# Single worker ensures all requests share the thread-safe in-memory context & conversation stores
CMD ["sh", "-c", "uvicorn bot:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1"]
