from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

from .database import ensure_schema, get_connection
from .demo_page import DEMO_PAGE
from .redis_client import redis_client
from .worker import drain_once


app = FastAPI(
    title="Notification Service",
    version="1.0.0"
)


def prepare_database():
    try:
        ensure_schema()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "PostgreSQL is not reachable. Set DATABASE_URL "
                f"(or the POSTGRES_* variables). Error: {exc}"
            )
        )


def drain_quietly():
    """Process waiting events before answering; never fail the request."""
    try:
        drain_once()
    except Exception as exc:
        print(f"Draining the stream failed: {exc}")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def demo_page():
    return DEMO_PAGE


@app.post("/process")
def process_events():
    """Consume waiting USER_SIGNED_UP events from the Redis stream.

    On Vercel there is no nonstop worker, so the User Service calls this
    right after it publishes an event.
    """
    prepare_database()

    try:
        result = drain_once()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Could not read the Redis stream: {exc}"
        )

    return {"status": "ok", **result}


@app.get("/health")
def health():
    redis_status = "UP"
    postgres_status = "UP"

    try:
        redis_client.ping()
    except Exception:
        redis_status = "DOWN"

    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        cursor.close()
        conn.close()
    except Exception:
        postgres_status = "DOWN"

    overall_status = (
        "ok"
        if redis_status == "UP" and postgres_status == "UP"
        else "degraded"
    )

    return {
        "status": overall_status,
        "service": "notification-service",
        "dependencies": {
            "redis": redis_status,
            "postgresql": postgres_status
        }
    }


@app.get("/notifications")
def get_notifications(
    status: str | None = Query(
        default=None,
        description="Filter by notification status: SENT, PENDING, or FAILED"
    )
):
    if status:
        status = status.upper()

        allowed_statuses = {"SENT", "PENDING", "FAILED"}

        if status not in allowed_statuses:
            raise HTTPException(
                status_code=400,
                detail="Invalid status. Use SENT, PENDING, or FAILED."
            )

    prepare_database()
    drain_quietly()

    conn = get_connection()
    cursor = conn.cursor()

    try:
        if status:
            cursor.execute(
                """
                SELECT
                    id,
                    event_id,
                    user_id,
                    type,
                    message,
                    status,
                    retry_count,
                    created_at,
                    sent_at
                FROM notifications
                WHERE status = %s
                ORDER BY id DESC
                """,
                (status,)
            )
        else:
            cursor.execute(
                """
                SELECT
                    id,
                    event_id,
                    user_id,
                    type,
                    message,
                    status,
                    retry_count,
                    created_at,
                    sent_at
                FROM notifications
                ORDER BY id DESC
                """
            )

        rows = cursor.fetchall()

    finally:
        cursor.close()
        conn.close()

    notifications = []

    for row in rows:
        notifications.append({
            "id": row[0],
            "event_id": row[1],
            "user_id": row[2],
            "type": row[3],
            "message": row[4],
            "status": row[5],
            "retry_count": row[6],
            "created_at": row[7].isoformat() if row[7] else None,
            "sent_at": row[8].isoformat() if row[8] else None
        })

    return {
        "count": len(notifications),
        "notifications": notifications
    }


@app.get("/notifications/{user_id}")
def get_user_notifications(user_id: str):
    prepare_database()
    drain_quietly()

    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            SELECT
                id,
                event_id,
                user_id,
                type,
                message,
                status,
                retry_count,
                created_at,
                sent_at
            FROM notifications
            WHERE user_id = %s
            ORDER BY id DESC
            """,
            (user_id,)
        )

        rows = cursor.fetchall()

    finally:
        cursor.close()
        conn.close()

    notifications = []

    for row in rows:
        notifications.append({
            "id": row[0],
            "event_id": row[1],
            "user_id": row[2],
            "type": row[3],
            "message": row[4],
            "status": row[5],
            "retry_count": row[6],
            "created_at": row[7].isoformat() if row[7] else None,
            "sent_at": row[8].isoformat() if row[8] else None
        })

    return {
        "count": len(notifications),
        "notifications": notifications
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000
    )