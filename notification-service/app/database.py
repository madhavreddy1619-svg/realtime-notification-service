import os

import psycopg2
from dotenv import load_dotenv

load_dotenv()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS events (
    id SERIAL PRIMARY KEY,
    event_id VARCHAR(100) UNIQUE NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    user_id VARCHAR(100) NOT NULL,
    name VARCHAR(100),
    email VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS notifications (
    id SERIAL PRIMARY KEY,
    event_id VARCHAR(100) NOT NULL,
    user_id VARCHAR(100) NOT NULL,
    type VARCHAR(100) NOT NULL,
    message TEXT NOT NULL,
    status VARCHAR(50) DEFAULT 'PENDING',
    retry_count INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sent_at TIMESTAMP,
    CONSTRAINT unique_notification_event UNIQUE (event_id)
);
"""


def database_url():
    """A single connection URL, if the host provides one.

    Vercel's Neon integration sets DATABASE_URL (and POSTGRES_URL).
    When neither is set, the POSTGRES_HOST / POSTGRES_* variables used by
    docker-compose are used instead.
    """
    return (
        os.getenv("DATABASE_URL")
        or os.getenv("POSTGRES_URL")
        or ""
    ).strip()


def get_connection():
    url = database_url()

    if url:
        return psycopg2.connect(url, connect_timeout=10)

    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        database=os.getenv("POSTGRES_DB", "notification_db"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD"),
        connect_timeout=10
    )


_schema_ready = False


def ensure_schema():
    """Create the tables if they do not exist yet (safe to run repeatedly)."""
    global _schema_ready

    if _schema_ready:
        return

    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(SCHEMA_SQL)
        conn.commit()
        _schema_ready = True
    finally:
        conn.close()
