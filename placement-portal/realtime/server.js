import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { buildServer } from "./app.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const envFile = path.join(here, "..", ".env");
// Local runs read .env; hosts such as Render provide real environment variables.
if (existsSync(envFile)) process.loadEnvFile(envFile);
if (!process.env.JWT_SECRET) {
  console.error("JWT_SECRET is missing. Run the Django setup first: python manage.py migrate");
  process.exit(1);
}

const port = Number(process.env.PORT || 4000);
const { server } = buildServer({
  jwtSecret: process.env.JWT_SECRET,
  internalKey: process.env.INTERNAL_KEY,
  djangoUrl: process.env.DJANGO_URL || "http://127.0.0.1:8000",
  distDir: path.join(here, "..", "frontend", "dist"),
  behindCloudflare: process.env.RENDER === "true",
});
server.listen(port, () => console.log(`Placement portal running at http://localhost:${port}`));
