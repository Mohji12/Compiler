/**
 * Private health / readiness gateway for the language-server container.
 * Does not accept LSP traffic from clients — FastAPI bridges authenticated WebSockets
 * and spawns pyright-langserver --stdio against server-controlled workspaces.
 */
import http from "node:http";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const PORT = Number(process.env.LS_PORT || 3001);
const WORKSPACE_ROOT = process.env.WORKSPACE_ROOT || "/workspaces";
const IDLE_TTL = Number(process.env.IDLE_SESSION_TTL_SECONDS || 1800);
const startedAt = Date.now();

function pyrightOk() {
  try {
    const r = spawnSync("pyright-langserver", ["--help"], {
      encoding: "utf8",
      timeout: 5000,
    });
    // pyright-langserver --help may exit 0 or print usage; treat spawn success as ready.
    return r.error == null;
  } catch {
    return false;
  }
}

function cleanupStaleTemp() {
  const tmp = "/tmp/ls";
  try {
    if (!fs.existsSync(tmp)) return;
    for (const name of fs.readdirSync(tmp)) {
      const full = path.join(tmp, name);
      try {
        const st = fs.statSync(full);
        if (Date.now() - st.mtimeMs > IDLE_TTL * 1000) {
          fs.rmSync(full, { recursive: true, force: true });
        }
      } catch {
        // ignore individual cleanup failures
      }
    }
  } catch {
    // ignore
  }
}

setInterval(cleanupStaleTemp, 60_000).unref();

const server = http.createServer((req, res) => {
  const url = req.url || "/";
  if (url === "/health/live") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ status: "live", uptime_ms: Date.now() - startedAt }));
    return;
  }
  if (url === "/health/ready") {
    const ok = pyrightOk() && fs.existsSync(WORKSPACE_ROOT);
    res.writeHead(ok ? 200 : 503, { "content-type": "application/json" });
    res.end(
      JSON.stringify({
        status: ok ? "ready" : "not_ready",
        pyright: ok,
        workspace_root: WORKSPACE_ROOT,
      }),
    );
    return;
  }
  res.writeHead(404, { "content-type": "application/json" });
  res.end(JSON.stringify({ error: "not_found" }));
});

function shutdown(signal) {
  console.log(JSON.stringify({ level: "info", msg: "shutdown", signal }));
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(1), 10_000).unref();
}

process.on("SIGTERM", () => shutdown("SIGTERM"));
process.on("SIGINT", () => shutdown("SIGINT"));

server.listen(PORT, "0.0.0.0", () => {
  console.log(
    JSON.stringify({
      level: "info",
      service: "language-server",
      msg: "health gateway listening",
      port: PORT,
      workspace_root: WORKSPACE_ROOT,
    }),
  );
});
