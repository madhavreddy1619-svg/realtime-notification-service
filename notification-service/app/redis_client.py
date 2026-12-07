import os

import redis
from dotenv import load_dotenv

load_dotenv()


def redis_url():
    """REDIS_URL, or KV_URL as set by some Vercel Redis integrations."""
    return (
        os.getenv("REDIS_URL")
        or os.getenv("KV_URL")
        or "redis://localhost:6379"
    ).strip()


redis_client = redis.Redis.from_url(
    redis_url(),
    decode_responses=True,
    socket_timeout=None,
    socket_connect_timeout=10
)
