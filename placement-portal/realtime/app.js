// The Node.js side: the single entry point for the browser.
//   /api/*            -> proxied to Django
//   /socket.io        -> live updates (authenticated with the same JWT)
//   /internal/notify  -> called by Django only, protected by a shared key
//   everything else   -> the built React app
import { existsSync } from "node:fs";
import { createServer } from "node:http";
import { timingSafeEqual } from "node:crypto";
import path from "node:path";
import express from "express";
import jwt from "jsonwebtoken";
import { createProxyMiddleware } from "http-proxy-middleware";
import { Server } from "socket.io";

const sameSecret = (a = "", b = "") => {
  const x = Buffer.from(a);
  const y = Buffer.from(b);
  return x.length === y.length && timingSafeEqual(x, y);
};

export function buildServer({ jwtSecret, internalKey, djangoUrl, distDir, behindCloudflare }) {
  if (!jwtSecret || !internalKey) throw new Error("JWT_SECRET and INTERNAL_KEY are required");

  const app = express();
  const server = createServer(app);
  const io = new Server(server);

  io.use((socket, next) => {
    try {
      const claims = jwt.verify(socket.handshake.auth.token, jwtSecret, { algorithms: ["HS256"] });
      if (claims.token_type !== "access") throw new Error("wrong token type");
      socket.data.userId = String(claims.user_id);
      next();
    } catch {
      next(new Error("unauthorized"));
    }
  });

  // Each user only joins their own room, so nobody sees another user's updates.
  io.on("connection", (socket) => socket.join(`user:${socket.data.userId}`));

  app.post("/internal/notify", express.json({ limit: "200kb" }), (req, res) => {
    if (!sameSecret(req.get("x-internal-key"), internalKey)) return res.sendStatus(403);
    const events = Array.isArray(req.body?.events) ? req.body.events : [];
    for (const { user_id, message } of events) {
      io.to(`user:${user_id}`).emit("update", { message });
    }
    res.json({ delivered: events.length });
  });

  // Tell Django the real client address (used for login rate limiting). On Render the
  // visitor's IP arrives in CF-Connecting-IP; elsewhere that header cannot be trusted.
  app.use((req, _res, next) => {
    req.headers["x-forwarded-for"] =
      (behindCloudflare && req.get("cf-connecting-ip")) || req.socket.remoteAddress;
    next();
  });

  app.use(createProxyMiddleware({
    target: djangoUrl,
    changeOrigin: true,
    pathFilter: "/api",
  }));

  if (distDir && existsSync(distDir)) {
    app.use(express.static(distDir));
    app.get("/{*page}", (_req, res) => res.sendFile(path.resolve(distDir, "index.html")));
  }

  return { server, io };
}
