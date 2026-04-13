# ──────────────────────────────────────────────────────────────
# Telegram Bot Dockerfile
# Thin adapter that calls the FastAPI backend
# ──────────────────────────────────────────────────────────────
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy bot source
COPY . .

CMD ["python", "-m", "bot.main"]
