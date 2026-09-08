const express = require("express");
const { randomUUID } = require("crypto");
const { redisClient } = require("../redis");

const router = express.Router();

router.post("/signup", async (req, res) => {
  const { name, email } = req.body;

  if (!name || !email) {
    return res.status(400).json({
      error: "name and email are required"
    });
  }

  const user = {
    user_id: randomUUID(),
    name,
    email
  };

  await redisClient.xAdd("user-events", "*", {
    event_type: "USER_SIGNED_UP",
    user_id: user.user_id,
    name: user.name,
    email: user.email
  });

  res.status(201).json({
    message: "User created",
    user
  });
});

module.exports = router;