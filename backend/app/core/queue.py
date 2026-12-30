from redis import Redis
from rq import Queue

from app.core.config import get_settings


def get_queue() -> Queue:
    settings = get_settings()
    connection = Redis.from_url(settings.redis_url)
    return Queue("meetingiq", connection=connection, default_timeout=settings.job_timeout_seconds)
