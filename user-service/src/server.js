require("dotenv").config();

const express = require("express");
const { connectRedis } = require("./redis");
const userRoutes = require("./routes/users");

const app = express();

app.use(express.json());

app.get("/health", (req, res) => {
  res.json({
    status: "ok",
    service: "user-service"
  });
});

// Same health check under /users, so it is reachable when this service is
// mounted at /users (as on Vercel).
app.get("/users/health", (req, res) => {
  res.json({
    status: "ok",
    service: "user-service"
  });
});

app.use("/users", userRoutes);

const PORT = process.env.PORT || 3000;

async function startServer() {
  await connectRedis();

  app.listen(PORT, () => {
    console.log(`User service running on port ${PORT}`);
  });
}

// Run a server when started directly (npm start / Docker). On Vercel the
// exported app is used instead.
if (require.main === module) {
  startServer();
}

module.exports = app;
