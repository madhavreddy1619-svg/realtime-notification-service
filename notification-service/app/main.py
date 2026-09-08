from fastapi import FastAPI, HTTPException, Query
from .database import get_connection
from .redis_client import redis_client


app = FastAPI(
    title="Notification Service",
    version="1.0.0"
)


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