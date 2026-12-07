const express = require("express");
const { randomUUID } = require("crypto");
const { connectRedis } = require("../redis");

const router = express.Router();

// Optional: base URL of the notification service. On Vercel the service
// binding in vercel.json sets it, so new events are processed right away
// without a nonstop worker. With docker-compose the worker handles them.
const NOTIFICATION_SERVICE_URL = process.env.NOTIFICATION_SERVICE_URL || "";

async function triggerProcessing() {
  if (!NOTIFICATION_SERVICE_URL) {
    return;
  }

  try {
    const response = await fetch(
      new URL("process", NOTIFICATION_SERVICE_URL.replace(/\/?$/, "/")),
      { method: "POST", signal: AbortSignal.timeout(20000) }
    );

    if (!response.ok) {
      console.error("Notification processing failed:", response.status);
    }
  } catch (err) {
    console.error("Could not reach the notification service:", err.message);
  }
}

router.post("/signup", async (req, res) => {
  const { name, email } = req.body || {};

  if (!name || !email) {
    return res.status(400).json({
      error: "name and email are required"
    });
  }

  if (String(name).length > 100 || String(email).length > 255) {
    return res.status(400).json({
      error: "name must be at most 100 characters and email at most 255"
    });
  }

  const user = {
    user_id: randomUUID(),
    name: String(name),
    email: String(email)
  };

  let redisClient;

  try {
    redisClient = await connectRedis();
  } catch (err) {
    return res.status(503).json({
      error: "Redis is not reachable. Set REDIS_URL and redeploy."
    });
  }

  await redisClient.xAdd("user-events", "*", {
    event_type: "USER_SIGNED_UP",
    user_id: user.user_id,
    name: user.name,
    email: user.email
  });

  await triggerProcessing();

  res.status(201).json({
    message: "User created",
    user
  });
});

module.exports = router;
