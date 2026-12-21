"""Local preview server. Reload code is injected only into local HTTP responses."""

import json
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit

from jinja2 import TemplateError
from ruamel.yaml.error import YAMLError

RELOAD = """
<script>
(() => {
  const error = document.createElement("pre");
  error.setAttribute("role", "alert");
  error.style.cssText = "position:fixed;bottom:0;inset-inline:0;z-index:10;margin:0;padding:1rem;background:#742525;color:white;white-space:pre-wrap;max-height:30vh;overflow:auto";
  error.hidden = true;
  document.body.append(error);
  async function check() {
    try {
      const response = await fetch("/__preview", {cache: "no-store"});
      const state = await response.json();
      if (state.revision !== REVISION) {
        location.reload();
        return;
      }
      error.hidden = !state.error;
      error.textContent = state.error;
    } catch {
      // Reconnect when the local server restarts.
    }
    setTimeout(check, 1000);
  }
  check();
})();
</script>
"""


def inputs(root):
    files = [root / "pieces.yml", root / "materials.yml"]
    for folder in ("site", "images"):
        files.extend(p for p in (root / folder).glob("*") if not p.name.startswith("."))
    result = {}
    for path in files:
        try:
            stat = path.stat()
        except FileNotFoundError:
            continue  # Editors can replace a file between the directory listing and stat.
        result[path] = (stat.st_mtime_ns, stat.st_size, stat.st_ino)
    return result


def serve(root, output, rebuild, port=8234):
    state = {"revision": "", "error": ""}

    def refresh():
        nonlocal state
        try:
            rebuild()
        except (TypeError, ValueError, OSError, TemplateError, YAMLError) as exc:
            message = f"Preview build failed. Save your changes to retry.\n{exc}"
            print(message, flush=True)
            state = {**state, "error": message}
        else:
            state = {"revision": str(time.time_ns()), "error": ""}

    class PreviewHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(output), **kwargs)

        def log_request(self, code="-", size="-"):
            if isinstance(code, int) and code >= 400:
                super().log_request(code, size)

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/__preview":
                body = json.dumps(state).encode()
                content_type = "application/json"
            elif path in {"/", "/index.html", "/materials.html"}:
                script = RELOAD.replace("REVISION", json.dumps(state["revision"]))
                page = output / (path[1:] or "index.html")
                html = page.read_text(encoding="utf-8") if page.exists() else "<body></body>"
                body = html.replace("</body>", script + "</body>").encode()
                content_type = "text/html; charset=utf-8"
            else:
                del self.headers["If-Modified-Since"]
                return super().do_GET()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer(("127.0.0.1", port), PreviewHandler) as server:
        previous = inputs(root)
        refresh()
        Thread(target=server.serve_forever, daemon=True).start()
        print(f"Preview at http://127.0.0.1:{port}/ (Ctrl+C to stop)", flush=True)
        try:
            while True:
                time.sleep(0.5)
                current = inputs(root)
                if current != previous:
                    previous = current
                    refresh()
        except KeyboardInterrupt:
            server.shutdown()
