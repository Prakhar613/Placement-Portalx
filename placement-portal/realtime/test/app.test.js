import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import jwt from "jsonwebtoken";
import { io as connect } from "socket.io-client";
import { buildServer } from "../app.js";

const jwtSecret = "test-jwt-secret-that-is-long-enough-123456";
let server, io, url;

before(async () => {
  ({ server, io } = buildServer({ jwtSecret, internalKey: "k", djangoUrl: "http://127.0.0.1:1" }));
  await new Promise((resolve) => server.listen(0, resolve));
  url = `http://127.0.0.1:${server.address().port}`;
});
after(() => io.close());

const client = (userId, secret = jwtSecret) =>
  connect(url, { auth: { token: jwt.sign({ user_id: userId, token_type: "access" }, secret) }, reconnection: false });
const once = (socket, event) => new Promise((resolve) => socket.once(event, resolve));
const notify = (key) =>
  fetch(`${url}/internal/notify`, {
    method: "POST",
    headers: { "content-type": "application/json", "x-internal-key": key },
    body: JSON.stringify({ events: [{ user_id: 1, message: "Shortlisted" }] }),
  });

test("rejects a forged token", async () => {
  const socket = client("1", "some-other-secret-that-is-long-enough-000");
  assert.equal((await once(socket, "connect_error")).message, "unauthorized");
  socket.close();
});

test("only the target user receives an update", async () => {
  const mine = client("1");
  const other = client("2");
  await Promise.all([once(mine, "connect"), once(other, "connect")]);
  let leaked = false;
  other.on("update", () => (leaked = true));
  const received = once(mine, "update");
  assert.equal((await notify("k")).status, 200);
  assert.equal((await received).message, "Shortlisted");
  await new Promise((resolve) => setTimeout(resolve, 100));
  assert.equal(leaked, false);
  mine.close();
  other.close();
});

test("notify needs the internal key", async () => {
  assert.equal((await notify("wrong")).status, 403);
});
