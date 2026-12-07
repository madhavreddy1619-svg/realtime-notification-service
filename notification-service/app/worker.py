import time

from redis.exceptions import TimeoutError

from .redis_client import redis_client
from .database import ensure_schema, get_connection


STREAM_NAME = "user-events"
GROUP_NAME = "notification-workers"
CONSUMER_NAME = "notification-worker-1"

MAX_RETRIES = 3
RETRY_DELAY = 2


def create_consumer_group():
    try:
        redis_client.xgroup_create(
            STREAM_NAME,
            GROUP_NAME,
            id="0",
            mkstream=True
        )
        print("Consumer group created")

    except Exception as e:
        if "BUSYGROUP" in str(e):
            print("Consumer group already exists")
        else:
            raise


def save_event(message_id, data):
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO events (
                event_id,
                event_type,
                user_id,
                name,
                email
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (event_id) DO NOTHING
            """,
            (
                message_id,
                data.get("event_type"),
                data.get("user_id"),
                data.get("name"),
                data.get("email")
            )
        )

        conn.commit()

    finally:
        cursor.close()
        conn.close()


def create_notification(message_id, data):
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO notifications (
                event_id,
                user_id,
                type,
                message
            )
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (event_id) DO NOTHING
            RETURNING id
            """,
            (
                message_id,
                data.get("user_id"),
                "WELCOME",
                f"Welcome {data.get('name')}! Your account has been created."
            )
        )

        result = cursor.fetchone()

        conn.commit()

        if result is None:
            print(
                f"Notification already exists for event {message_id}"
            )
            return None

        return result[0]

    finally:
        cursor.close()
        conn.close()


def send_notification(notification_id):
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            UPDATE notifications
            SET status = 'SENT',
                sent_at = CURRENT_TIMESTAMP
            WHERE id = %s
            """,
            (notification_id,)
        )

        conn.commit()

        return True

    except Exception as e:
        conn.rollback()

        print(f"Notification delivery failed: {e}")

        return False

    finally:
        cursor.close()
        conn.close()


def update_retry_status(notification_id):
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            UPDATE notifications
            SET retry_count = retry_count + 1,
                status = CASE
                    WHEN retry_count + 1 >= %s THEN 'FAILED'
                    ELSE 'PENDING'
                END
            WHERE id = %s
            RETURNING retry_count, status
            """,
            (MAX_RETRIES, notification_id)
        )

        retry_count, status = cursor.fetchone()

        conn.commit()

        return retry_count, status

    finally:
        cursor.close()
        conn.close()


def process_notification(notification_id):
    for attempt in range(1, MAX_RETRIES + 1):

        print(
            f"Sending notification {notification_id} "
            f"(attempt {attempt}/{MAX_RETRIES})"
        )

        success = send_notification(notification_id)

        if success:
            print("Notification sent successfully")
            return True

        retry_count, status = update_retry_status(notification_id)

        print(
            f"Notification failed. "
            f"Retry count: {retry_count}, status: {status}"
        )

        if status == "FAILED":
            print("Maximum retries reached")
            return False

        time.sleep(RETRY_DELAY)

    return False


def handle_message(message_id, data):
    """Process one stream entry and acknowledge it when it succeeds.

    Returns True when the entry was acknowledged.
    """
    print(f"Received event: {message_id}")
    print(data)

    try:
        save_event(message_id, data)
        print("Event saved to PostgreSQL")

        notification_id = create_notification(
            message_id,
            data
        )

        if notification_id is None:
            print(
                "Duplicate event detected. "
                "Skipping notification creation."
            )

            redis_client.xack(
                STREAM_NAME,
                GROUP_NAME,
                message_id
            )

            print("Duplicate event acknowledged")
            return True

        print("Notification created")

        success = process_notification(
            notification_id
        )

        if success:
            redis_client.xack(
                STREAM_NAME,
                GROUP_NAME,
                message_id
            )

            print("Event acknowledged")
            return True

        print(
            "Event was not acknowledged "
            "because notification failed"
        )

    except Exception as e:
        print(f"Processing failed: {e}")

    return False


def drain_once(batch_size=10, max_batches=10):
    """Process waiting events, then return instead of looping forever.

    Serverless hosts such as Vercel cannot keep a worker running nonstop,
    so the API calls this right after a signup event is published (and
    whenever notifications are read). It uses the same consumer group,
    XACK and idempotency rules as the long-running worker.

    Entries this consumer read earlier but never acknowledged are retried
    first, then new entries are read.
    """
    create_consumer_group()

    processed = 0
    acknowledged = 0

    # "0" = this consumer's pending (unacknowledged) entries,
    # ">" = entries no consumer in the group has seen yet.
    for start_id in ("0", ">"):
        for _ in range(max_batches):
            messages = redis_client.xreadgroup(
                GROUP_NAME,
                CONSUMER_NAME,
                {STREAM_NAME: start_id},
                count=batch_size
            )

            events = [
                (message_id, data)
                for _, stream_events in (messages or [])
                for message_id, data in stream_events
                if data
            ]

            if not events:
                break

            for message_id, data in events:
                processed += 1
                if handle_message(message_id, data):
                    acknowledged += 1

            # Pending entries that keep failing stay pending; stop after
            # one pass so a bad entry cannot loop forever.
            if start_id == "0":
                break

    return {"processed": processed, "acknowledged": acknowledged}


def start_worker():
    create_consumer_group()

    print("Notification worker started")
    print("Press Ctrl+C to stop the worker")

    try:
        while True:
            try:
                messages = redis_client.xreadgroup(
                    GROUP_NAME,
                    CONSUMER_NAME,
                    {STREAM_NAME: ">"},
                    count=10,
                    block=5000
                )

            except TimeoutError:
                continue

            for _, events in messages:

                for message_id, data in events:
                    handle_message(message_id, data)

    except KeyboardInterrupt:
        print("\nStopping notification worker...")

    finally:
        try:
            redis_client.close()
        except Exception:
            pass

        print("Notification worker stopped")


if __name__ == "__main__":
    ensure_schema()
    start_worker()
