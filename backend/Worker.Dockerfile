FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt requirements-ai.txt ./
RUN pip install --no-cache-dir -r requirements-ai.txt

COPY app ./app
COPY alembic.ini .
COPY migrations ./migrations
RUN mkdir -p /app/data/uploads
CMD ["rq", "worker", "meetingiq", "--url", "redis://redis:6379/0"]
