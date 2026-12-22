#!/usr/bin/env python3
"""Loopback-only HTTP API for the ASTRA local record service."""
import argparse
import json
import logging
import os
import sys
import threading
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from astra_services import AstraStore

SCRIPT_DIR = Path(__file__).resolve().parent
OPT_ROOT = Path(os.getenv("ASTRA_ROOT", "/opt/astra"))
REPO_ROOT = SCRIPT_DIR.parents[1] if (SCRIPT_DIR.parents[1] / "applications").is_dir() else OPT_ROOT


def _import_optional(subdir_repo, subdir_opt, module_name):
    for candidate in (REPO_ROOT / "applications" / subdir_repo, OPT_ROOT / subdir_opt):
        if candidate.is_dir() and str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))
    try:
        return __import__(module_name)
    except Exception:
        return None


class ApiHandler(BaseHTTPRequestHandler):
    store = None
    store_lock = threading.RLock()
    server_version = "ASTRA-Local-API/0.2"

    def log_message(self, message, *args):
        logging.info("%s - %s", self.address_string(), message % args)

    def send_json(self, status, document):
        data = json.dumps(document, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 65536:
            raise ValueError("invalid request size")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _extract_session_id(self):
        header = self.headers.get("X-ASTRA-Session", "").strip()
        if header:
            return header
        auth = self.headers.get("Authorization", "").strip()
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        return ""

    def _require_actor(self):
        session_id = self._extract_session_id()
        if not session_id:
            raise PermissionError("missing session token")
        with self.store_lock:
            return self.store.actor_for_session(session_id)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = urllib.parse.parse_qs(parsed.query)
        try:
            if path == "/health":
                with self.store_lock:
                    valid = self.store.verify_audit()
                return self.send_json(HTTPStatus.OK, {"status": "ok", "audit_valid": valid})

            if path == "/v1/status":
                with self.store_lock:
                    valid = self.store.verify_audit()
                    counts = self.store.summary_counts()
                cmd_mod = _import_optional("astra-command", "command", "astra_command")
                include_sentinel = (query.get("full") or ["0"])[0] in ("1", "true", "yes")
                sen_mod = _import_optional("astra-sentinel", "sentinel", "sentinel_status") if include_sentinel else None
                payload = {
                    "api_version": "0.2",
                    "audit_valid": valid,
                    "counts": counts,
                    "system": cmd_mod.collect() if cmd_mod else None,
                    "sentinel_summary": (sen_mod.inspect().get("_summary") if sen_mod else None),
                }
                return self.send_json(HTTPStatus.OK, payload)

            actor = self._require_actor()

            if path == "/v1/cases":
                with self.store_lock:
                    return self.send_json(HTTPStatus.OK, {"cases": self.store.list_cases(actor)})

            if path.startswith("/v1/cases/"):
                case_id = path[len("/v1/cases/"):]
                with self.store_lock:
                    return self.send_json(HTTPStatus.OK, self.store.get_case(actor, case_id))

            if path == "/v1/incidents":
                with self.store_lock:
                    return self.send_json(HTTPStatus.OK, {"incidents": self.store.list_incidents(actor)})

            if path == "/v1/entities":
                with self.store_lock:
                    return self.send_json(HTTPStatus.OK, {"entities": self.store.list_entities(actor)})

            if path == "/v1/collections":
                with self.store_lock:
                    return self.send_json(HTTPStatus.OK, {"collections": self.store.list_collections(actor)})

            if path == "/v1/geo":
                with self.store_lock:
                    return self.send_json(HTTPStatus.OK, self.store.geo_feature_collection(actor))

            if path == "/v1/audit":
                limit = int((query.get("limit") or ["100"])[0])
                with self.store_lock:
                    valid = self.store.verify_audit()
                    entries = self.store.list_audit_entries(actor, limit=limit)
                return self.send_json(HTTPStatus.OK, {"audit_valid": valid, "entries": entries})

            if path == "/v1/shield":
                shield_mod = _import_optional("astra-sentinel", "sentinel", "astra_shield")
                if not shield_mod:
                    return self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "shield module unavailable"})
                return self.send_json(HTTPStatus.OK, shield_mod.get_status())

            if path == "/v1/compliance":
                comp_mod = _import_optional("astra-sentinel", "sentinel", "astra_compliance")
                if not comp_mod:
                    return self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "compliance module unavailable"})
                return self.send_json(HTTPStatus.OK, comp_mod.run_assessment())

            return self.send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        except PermissionError as exc:
            return self.send_json(HTTPStatus.UNAUTHORIZED, {"error": str(exc)})
        except ValueError as exc:
            return self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except Exception:
            logging.exception("API GET request failed")
            return self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "internal error"})

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        try:
            document = self.read_json()
            if path == "/v1/sessions":
                with self.store_lock:
                    session_id = self.store.authenticate(document["username"], document["password"])
                return self.send_json(HTTPStatus.CREATED, {"session_id": session_id})

            actor = self._require_actor()

            if path == "/v1/cases":
                with self.store_lock:
                    case_id = self.store.create_case(
                        actor,
                        document["title"],
                        document["scope"],
                        classification=document.get("classification", "UNCLASSIFIED"),
                    )
                return self.send_json(HTTPStatus.CREATED, {"case_id": case_id})

            if path == "/v1/incidents":
                with self.store_lock:
                    incident_id = self.store.create_incident(
                        actor,
                        document["title"],
                        document["category"],
                        document["severity"],
                        document["source"],
                        latitude=document.get("latitude"),
                        longitude=document.get("longitude"),
                    )
                return self.send_json(HTTPStatus.CREATED, {"incident_id": incident_id})

            if path == "/v1/entities":
                with self.store_lock:
                    entity_id = self.store.add_entity(
                        actor,
                        document["entity_type"],
                        document["name"],
                        document["source"],
                        verification_status=document.get("verification_status", "unverified"),
                    )
                return self.send_json(HTTPStatus.CREATED, {"entity_id": entity_id})

            if path == "/v1/timeline":
                with self.store_lock:
                    event_id = self.store.add_timeline_event(
                        actor,
                        document["case_id"],
                        document["occurred_at"],
                        document["description"],
                        document["source_reference"],
                        confidence=document.get("confidence", "unassessed"),
                    )
                return self.send_json(HTTPStatus.CREATED, {"event_id": event_id})

            return self.send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        except (KeyError, ValueError, json.JSONDecodeError) as exc:
            return self.send_json(HTTPStatus.BAD_REQUEST, {"error": f"invalid request: {exc}"})
        except PermissionError as exc:
            return self.send_json(HTTPStatus.UNAUTHORIZED, {"error": str(exc)})
        except Exception:
            logging.exception("API POST request failed")
            return self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "internal error"})

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        try:
            if path == "/v1/sessions/current":
                session_id = self._extract_session_id()
                if not session_id:
                    raise PermissionError("missing session token")
                with self.store_lock:
                    self.store.revoke_session(session_id)
                return self.send_json(HTTPStatus.OK, {"revoked": True})
            return self.send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        except PermissionError as exc:
            return self.send_json(HTTPStatus.UNAUTHORIZED, {"error": str(exc)})
        except Exception:
            logging.exception("API DELETE request failed")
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
