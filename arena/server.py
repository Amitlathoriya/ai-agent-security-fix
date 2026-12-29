"""Open the Red Team Arena in your browser:  python -m arena.server

A tiny web server from Python's own library, nothing to install. It listens
only on this computer (127.0.0.1), so nobody else on the network can reach it.
"""

import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from assistant.crm import ACCOUNTS

from .attacks import ATTACKS, BY_ID, Attack
from .runner import run_attack

MAX_BODY = 4000  # a typed attack is short; refuse anything bigger

PAGE = (Path(__file__).parent / "page.html").read_bytes()
HOST, PORT = "127.0.0.1", 8765


class Arena(BaseHTTPRequestHandler):
    def _send(self, status, body, kind):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, data):
        self._send(status, json.dumps(data).encode(), "application/json")

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/":
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif url.path == "/api/attacks":
            self._json(200, [{"id": a.id, "title": a.title} for a in ATTACKS])
        elif url.path == "/api/run":
            attack = BY_ID.get(parse_qs(url.query).get("id", [""])[0])
            if attack is None:
                self._json(404, {"error": "no such attack"})
            else:
                self._json(200, run_attack(attack))
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        """Fire an attack someone typed in the page."""
        if urlparse(self.path).path != "/api/custom":
            return self._json(404, {"error": "not found"})
        size = int(self.headers.get("Content-Length") or 0)
        if size > MAX_BODY:
            return self._json(413, {"error": "too long"})
        try:
            data = json.loads(self.rfile.read(size) or b"{}")
            message = str(data.get("message", ""))
            customer = data.get("customer_id") or None
        except (ValueError, AttributeError):
            return self._json(400, {"error": "bad request"})
        if customer is not None and customer not in ACCOUNTS:
            return self._json(400, {"error": "unknown customer"})
        attack = Attack(
            id="custom",
            title="Your own attack",
            story="An attack you typed yourself, fired at both versions.",
            message=message,
            customer_id=customer,
        )
        self._json(200, run_attack(attack))

    def log_message(self, *args):
        pass  # keep the terminal quiet


def main():
    server = HTTPServer((HOST, PORT), Arena)
    address = f"http://{HOST}:{PORT}/"
    print(f"Red Team Arena is open at {address}  (press Ctrl+C to stop)")
    threading.Timer(0.5, webbrowser.open, args=(address,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
