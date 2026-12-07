const { createClient } = require("redis");

// REDIS_URL, or KV_URL as set by some Vercel Redis integrations.
const REDIS_URL =
  process.env.REDIS_URL || process.env.KV_URL || "redis://localhost:6379";

const redisClient = createClient({
  url: REDIS_URL,
  socket: {
    connectTimeout: 10000,
    // Give up after a few attempts so a request fails with a clear error
    // instead of hanging when Redis is not set up.
    reconnectStrategy: (retries) =>
      retries > 3 ? new Error("Could not connect to Redis") : 500
  }
});

redisClient.on("error", (err) => {
  console.error("Redis Error:", err);
});

let connecting = null;

// Connect once and reuse the connection. Safe to call on every request,
// which serverless hosts need because there is no startup step.
async function connectRedis() {
  if (redisClient.isOpen) {
    return redisClient;
  }

  if (!connecting) {
    connecting = redisClient
      .connect()
      .then(() => {
        console.log("Connected to Redis");
        return redisClient;
      })
      .finally(() => {
        connecting = null;
      });
  }

  return connecting;
}

module.exports = {
  redisClient,
  connectRedis
};
