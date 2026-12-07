# Real-Time Notification Service

A distributed event-driven notification system built with Node.js, Python/FastAPI, Redis Streams, PostgreSQL, and Docker.

The service demonstrates asynchronous event processing, Redis consumer groups, reliable message acknowledgement, retry handling, idempotent notification creation, and REST APIs for notification history and service health.

## Architecture

```text
                    HTTP Request
                         |
                         v
              +---------------------+
              |    Node.js Service  |
              |      User API       |
              +----------+----------+
                         |
                  USER_SIGNED_UP
                         |
                         v
              +---------------------+
              |   Redis Streams     |
              |    user-events      |
              +----------+----------+
                         |
                  Consumer Group
                         |
                         v
              +---------------------+
              | Python Notification |
              |      Worker         |
              +----------+----------+
                         |
              +----------+----------+
              |                     |
              v                     v
      +---------------+     +----------------+
      |  PostgreSQL   |     | Notification   |
      |  Event Logs   |     | Delivery State |
      +---------------+     +----------------+
              ^
              |
      +-------+----------------+
      | FastAPI Notification   |
      | REST API               |
      +------------------------+
```

## Event Flow

1. A client sends a signup request to the Node.js User Service.
2. The User Service validates the request and creates a user ID.
3. A `USER_SIGNED_UP` event is published to the Redis `user-events` stream.
4. The Python notification worker consumes the event through a Redis consumer group.
5. The worker stores the event in PostgreSQL.
6. A welcome notification is created with an idempotency constraint on the event ID.
7. The notification is processed and marked as `SENT`.
8. The Redis message is acknowledged with `XACK` after successful processing.
9. The FastAPI service exposes notification history and health information through REST endpoints.

## Key Features

- Event-driven architecture using Redis Streams
- Redis consumer groups for asynchronous processing
- Explicit message acknowledgement using `XACK`
- PostgreSQL persistence for events and notifications
- Idempotent notification creation using a unique event constraint
- Notification retry handling with a maximum of 3 attempts
- `SENT`, `PENDING`, and `FAILED` notification states
- FastAPI REST API for notification retrieval
- Health endpoint covering Redis and PostgreSQL dependencies
- Separate Node.js producer and Python notification services
- Dockerized application services
- Environment-based configuration for database credentials

## Technology Stack

| Technology | Purpose |
|---|---|
| Node.js | User/event producer service |
| Express | HTTP API for user signup |
| Python | Notification processing |
| FastAPI | Notification REST API |
| Redis Streams | Event queue and asynchronous communication |
| PostgreSQL | Event and notification persistence |
| Docker | Service containerization |
| Docker Compose | Multi-service orchestration |

## Project Structure

```text
realtime-notification-service/
│
├── .env.example
├── .gitignore
├── docker-compose.yml
│
├── user-service/
│   ├── Dockerfile
│   ├── package.json
│   ├── package-lock.json
│   └── src/
│       ├── server.js
│       ├── redis.js
│       └── routes/
│           └── users.js
│
├── notification-service/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py
│       ├── database.py
│       ├── redis_client.py
│       └── worker.py
│
└── postgres/
    └── init.sql
```

## API Endpoints

### User Service

#### Create User

```http
POST /users/signup
```

Example request:

```json
{
  "name": "John Doe",
  "email": "john@example.com"
}
```

Example response:

```json
{
  "message": "User created",
  "user": {
    "user_id": "generated-uuid",
    "name": "John Doe",
    "email": "john@example.com"
  }
}
```

#### Health Check

```http
GET /health
```

Example response:

```json
{
  "status": "ok",
  "service": "user-service"
}
```

### Notification Service

#### Get All Notifications

```http
GET /notifications
```

#### Filter Notifications by Status

```http
GET /notifications?status=SENT
```

Supported statuses:

```text
SENT
PENDING
FAILED
```

#### Get Notifications for a User

```http
GET /notifications/{user_id}
```

#### Health Check

```http
GET /health
```

Example response:

```json
{
  "status": "ok",
  "service": "notification-service",
  "dependencies": {
    "redis": "UP",
    "postgresql": "UP"
  }
}
```

## Retry Handling

Notification processing uses a maximum of three delivery attempts.

```text
Attempt 1
   |
   | failure
   v
Attempt 2
   |
   | failure
   v
Attempt 3
   |
   | failure
   v
FAILED
```

When delivery succeeds, the notification is marked as `SENT` and the Redis event is acknowledged.

If all attempts fail, the notification is recorded in PostgreSQL with a `FAILED` status and the Redis message is not acknowledged.

## Idempotency

The notification table uses a unique constraint on `event_id`.

This prevents the same event from creating multiple notification records if an event is processed more than once.

```sql
CONSTRAINT unique_notification_event UNIQUE (event_id)
```

The worker also handles duplicate notification creation without creating another notification.

## Database

The service uses two PostgreSQL tables.

### `events`

Stores incoming events consumed from Redis.

```text
id
event_id
event_type
user_id
name
email
created_at
```

### `notifications`

Stores notification delivery state.

```text
id
event_id
user_id
type
message
status
retry_count
created_at
sent_at
```

## Environment Configuration

The project uses a root `.env` file for local configuration.

Create it from the example:

```powershell
Copy-Item .env.example .env
```

Set your local PostgreSQL password:

```env
POSTGRES_PASSWORD=your_postgres_password
```

The real `.env` file is intentionally excluded from Git.

## Prerequisites

Install:

- Docker Desktop
- Node.js 20+
- Python 3.10+
- PostgreSQL 17+
- Redis

The current configuration runs the Node.js User Service, FastAPI service, and notification worker in Docker while PostgreSQL and Redis run on the host machine.

## Running the Project

### 1. Start PostgreSQL

Make sure PostgreSQL is running locally and the `notification_db` database exists.

### 2. Start Redis

Make sure Redis is running locally.

Verify Redis:

```bash
redis-cli ping
```

Expected:

```text
PONG
```

### 3. Configure Environment Variables

Create the root `.env` file:

```powershell
Copy-Item .env.example .env
```

Update the PostgreSQL password in `.env`.

### 4. Build the Services

From the project root:

```powershell
docker compose build
```

### 5. Start the Services

```powershell
docker compose up -d
```

Check the containers:

```powershell
docker compose ps
```

Expected application services:

```text
notification-user-service
notification-api
notification-worker
```

## Testing the Event Flow

Send a signup request:

```powershell
Invoke-RestMethod `
  -Uri "http://localhost:3000/users/signup" `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"name":"Docker Test","email":"docker@test.com"}'
```

Then query the notification API:

```powershell
Invoke-RestMethod `
  -Uri "http://localhost:8000/notifications"
```

The notification should appear after the worker processes the Redis event.

## Health Checks

Check the User Service:

```powershell
Invoke-RestMethod -Uri "http://localhost:3000/health"
```

Check the Notification Service:

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/health"
```

The Notification Service health endpoint verifies connectivity to both Redis and PostgreSQL.

## Redis Streams

The producer publishes events to:

```text
user-events
```

The notification worker consumes the stream through:

```text
Consumer Group: notification-workers
Consumer: notification-worker-1
```

Successfully processed events are acknowledged using Redis `XACK`.

## Reliability

The system includes:

- Redis consumer groups
- Explicit message acknowledgement
- PostgreSQL uniqueness constraints
- Notification retry handling
- Persistent notification status
- Dependency health checks
- Environment-based credential management

## Future Improvements

Potential extensions include:

- Dead-letter event handling
- Redis pending-message recovery
- External email notification providers
- WebSocket-based real-time delivery
- Structured JSON logging
- Automated test suites
- Metrics and monitoring
- Horizontal worker scaling

## License

This project is intended as a portfolio project demonstrating backend engineering, distributed systems, asynchronous processing, and API development.
## Deploy on Vercel (free)

Both services deploy as one Vercel project using [Vercel Services](https://vercel.com/docs/services) (`vercel.json`):

| Path | Service |
|---|---|
| `/users/*` | Node.js User Service |
| everything else (`/`, `/notifications`, `/health`, `/docs`) | FastAPI Notification Service, with a small demo page at `/` |

**No nonstop worker on Vercel.** Serverless functions stop after each request, so instead of a worker blocking on `XREADGROUP`, the User Service calls the Notification Service's `POST /process` (over a private service binding) right after it publishes an event. `/process` drains the stream with the same consumer group, retries, idempotency and `XACK` as the worker, then returns. Reading `/notifications` also drains anything left over. The long-running worker (`python -m app.worker`) is unchanged for docker-compose.

### Steps

1. Import this repo at vercel.com/new and click **Deploy**.
2. In the project, open **Storage** and add:
   - **Neon** (Postgres) → sets `DATABASE_URL`. Tables are created automatically.
   - **Upstash for Redis** (or another Redis) → sets `REDIS_URL` / `KV_URL`.
3. Redeploy, then open the site and sign up a test user.

| Variable | Required on Vercel | Default |
|---|---|---|
| `DATABASE_URL` (or `POSTGRES_URL`) | Yes | falls back to `POSTGRES_HOST` / `POSTGRES_*` |
| `REDIS_URL` (or `KV_URL`) | Yes | `redis://localhost:6379` |
| `NOTIFICATION_SERVICE_URL` | No, set by the service binding | unset: events wait for the worker or the next `/notifications` read |
