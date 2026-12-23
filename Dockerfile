FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Every pinned package has a ready-made wheel, so no compiler or libpq headers are needed.
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt

COPY datasets/ ./datasets/
COPY ["QS World University Rankings 2025 (Top global universities).csv", "./"]
COPY talash/ ./talash/

RUN useradd --create-home --uid 1000 talash
USER talash

EXPOSE 8000

# exec lets uvicorn receive the stop signal and shut down cleanly.
CMD ["sh", "-c", "exec uvicorn talash.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
