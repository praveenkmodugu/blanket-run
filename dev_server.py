import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"
API_BASE_URL = "http://127.0.0.1:3000"

API_ROUTES = {
    "/api/donations": "/donations",
    "/api/donations/claim": "/donations/claim",
    "/api/donations/collect": "/donations/collect",
    "/api/collection-points": "/collection-points",
    "/api/collection-points/inventory": "/collection-points/inventory",
    "/api/shelters": "/shelters",
    "/api/shelters/needs": "/shelters/needs",
    "/api/shelters/matches": "/shelters/matches",
    "/api/shelters/reservations": "/shelters/reservations",
}


class BlanketRunHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FRONTEND_DIR), **kwargs)

    def is_api_request(self):
        return urlsplit(self.path).path in API_ROUTES

    def send_api_response(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def proxy_api(self):
        body = None

        if self.command == "POST":
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length) if length else b""

        headers = {}
        content_type = self.headers.get("Content-Type")
        if content_type:
            headers["Content-Type"] = content_type

        api_path = API_ROUTES[urlsplit(self.path).path]


        request = Request(
            f"{API_BASE_URL}{api_path}",
            data=body,
            headers=headers,
            method=self.command,
)

        try:
            with urlopen(request, timeout=10) as response:
                self.send_api_response(
                    response.status,
                    response.headers.get("Content-Type", "application/json"),
                    response.read(),
                )
        except HTTPError as error:
            self.send_api_response(
                error.code,
                error.headers.get("Content-Type", "application/json"),
                error.read(),
            )
        except URLError as error:
            message = json.dumps({
                "error": "Backend API unavailable",
                "details": str(error.reason),
            }).encode("utf-8")
            self.send_api_response(502, "application/json", message)

    def do_GET(self):
        if self.is_api_request():
            self.proxy_api()
        else:
            super().do_GET()

    def do_POST(self):
        if self.is_api_request():
            self.proxy_api()
        else:
            self.send_error(404)

    def do_OPTIONS(self):
        if self.is_api_request():
            self.send_api_response(200, "application/json", b"")
        else:
            self.send_error(404)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), BlanketRunHandler)
    print("BlanketRun frontend and API proxy running on port 8080")
    server.serve_forever()
