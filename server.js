/* server.js — dependency-free static preview server for docs/
 *
 * Dyad's preview panel expects a Node dev-server entry point. This app is a
 * Python-generated static site, so this file only serves the already-built
 * docs/ directory with Node's standard library — no npm packages involved.
 * `npm run dev` rebuilds docs/ from content/ first (see package.json).
 */
const http = require("http");
const fs = require("fs");
const path = require("path");

const ROOT = path.join(__dirname, "docs");
const PORT = Number(process.env.PORT) || 5173;

const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".svg": "image/svg+xml",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".webp": "image/webp",
  ".ico": "image/x-icon",
  ".xml": "application/xml; charset=utf-8",
  ".txt": "text/plain; charset=utf-8",
};

function send(res, status, body, type) {
  res.writeHead(status, { "Content-Type": type || "text/plain; charset=utf-8" });
  res.end(body);
}

http
  .createServer((req, res) => {
    const urlPath = decodeURIComponent((req.url || "/").split("?")[0]);
    const rel = urlPath === "/" ? "index.html" : urlPath.replace(/^\/+/, "");
    const file = path.join(ROOT, rel);

    // Never serve outside docs/.
    if (!file.startsWith(ROOT + path.sep) && file !== ROOT) {
      send(res, 403, "Forbidden");
      return;
    }

    fs.stat(file, (err, stat) => {
      if (err || !stat.isFile()) {
        send(res, 404, "Not found");
        return;
      }
      const type = TYPES[path.extname(file).toLowerCase()];
      res.writeHead(200, {
        "Content-Type": type || "application/octet-stream",
        "Content-Length": stat.size,
        "Cache-Control": "no-cache",
      });
      fs.createReadStream(file)
        .on("error", () => res.destroy())
        .pipe(res);
    });
  })
  .listen(PORT, "0.0.0.0", () => {
    console.log(`The Image Club preview: http://localhost:${PORT}/`);
  });
