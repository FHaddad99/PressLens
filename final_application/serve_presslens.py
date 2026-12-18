"""Serve the private app and add shared navigation without rewriting viewer artifacts."""

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
from urllib.parse import parse_qsl, urlencode, urlsplit


DASHBOARD = "PressLens_R21B_Player_Analytics.html"
VIEWER_ROUTES = {"/viewer/match.html", "/viewer/PressLens_R21B_Viewer.html"}
NAVIGATION = (b'<link rel="stylesheet" href="/dashboard-navigation.css">'
              b'<script src="/navigation.js"></script>')


class PressLensHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        route = urlsplit(path).path
        if route == "/" + DASHBOARD:
            return super().translate_path("/analytics.html")
        if route == "/reference/" + DASHBOARD:
            return super().translate_path("/" + DASHBOARD)
        if route == "/reference/viewer/PressLens_R21B_Viewer.html":
            return super().translate_path("/viewer/PressLens_R21B_Viewer.html")
        return super().translate_path(path)

    def viewer_response(self, send_body):
        path = Path(self.translate_path(self.path))
        if not path.is_file():
            self.send_error(404, "Match viewer is unavailable")
            return
        with path.open("rb") as f:
            prefix = f.read(8192)
            before, end, after = prefix.partition(b"</title>")
            if not end:
                self.send_error(500, "Canonical viewer navigation anchor is unavailable")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(path.stat().st_size + len(NAVIGATION)))
            self.end_headers()
            if send_body:
                try:
                    self.wfile.write(before + end + NAVIGATION + after)
                    shutil.copyfileobj(f, self.wfile)
                except (BrokenPipeError, ConnectionResetError):
                    pass

    def redirect_reference(self):
        route = urlsplit(self.path)
        if route.path != '/viewer/PressLens_R21B_Viewer.html':
            return False
        params = [(k, v) for k, v in parse_qsl(route.query) if k != 'match']
        self.send_response(302)
        self.send_header('Location', '/viewer/match.html?' + urlencode([('match', '1899585'), *params]))
        self.end_headers()
        return True

    def do_GET(self):
        if self.redirect_reference():
            return
        if urlsplit(self.path).path in VIEWER_ROUTES:
            self.viewer_response(True)
        else:
            super().do_GET()

    def do_HEAD(self):
        if self.redirect_reference():
            return
        if urlsplit(self.path).path in VIEWER_ROUTES:
            self.viewer_response(False)
        else:
            super().do_HEAD()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent / "site"
    with ThreadingHTTPServer(("127.0.0.1", args.port), partial(PressLensHandler, directory=str(directory))) as http:
        http.serve_forever()


if __name__ == "__main__":
    main()
