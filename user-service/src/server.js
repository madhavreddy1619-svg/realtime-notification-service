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

app.use("/users", userRoutes);

const PORT = process.env.PORT || 3000;

async function startServer() {
  await connectRedis();

  app.listen(PORT, () => {
    console.log(`User service running on port ${PORT}`);
  });
}

startServer();