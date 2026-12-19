#!/usr/bin/env python3
"""Loopback-only HTTP API for the ASTRA local record service."""
import argparse
import json
import logging
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from astra_services import AstraStore


class ApiHandler(BaseHTTPRequestHandler):
    store = None
    store_lock = threading.RLock()
    server_version = "ASTRA-Local-API/0.1"

    def log_message(self, message, *args):
        logging.info("%s - %s", self.address_string(), message % args)

    def send_json(self, status, document):
        data = json.dumps(document, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 65536:
            raise ValueError("invalid request size")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        if self.path == "/health":
            with self.store_lock:
                valid = self.store.verify_audit()
            return self.send_json(HTTPStatus.OK, {"status": "ok", "audit_valid": valid})
        return self.send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

    def do_POST(self):
        try:
            document = self.read_json()
            if self.path == "/v1/sessions":
                with self.store_lock:
                    session_id = self.store.authenticate(document["username"], document["password"])
                return self.send_json(HTTPStatus.CREATED, {"session_id": session_id})
            return self.send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        except (KeyError, ValueError, json.JSONDecodeError):
            return self.send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid request"})
        except PermissionError:
            return self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "authentication failed"})
        except Exception:
            logging.exception("API request failed")
            return self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "internal error"})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state-dir", default="/var/lib/astra")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8765, type=int)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ApiHandler.store = AstraStore(args.state_dir)
    ApiHandler.store.initialize()
    server = ThreadingHTTPServer((args.host, args.port), ApiHandler)
    logging.info("ASTRA local API listening on %s:%d", args.host, args.port)
    try:
        server.serve_forever()
    finally:
        ApiHandler.store.close()


if __name__ == "__main__":
    main()
