#!/usr/bin/env python3
"""Unit tests for Control Center interactive endpoints and loopback API proxy."""
import importlib.util
import json
import pathlib
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "applications" / "astra-command"))
sys.path.insert(0, str(ROOT / "applications" / "astra-services"))

import astra_dashboard  # noqa: E402

API_SPEC = importlib.util.spec_from_file_location("astra_api", ROOT / "applications" / "astra-services" / "astra_api.py")
api = importlib.util.module_from_spec(API_SPEC)
API_SPEC.loader.exec_module(api)


class DashboardProxyTests(unittest.TestCase):
    def test_non_loopback_proxy_base_rejected(self):
        with self.assertRaises(ValueError):
            astra_dashboard._validate_api_base("https://example.com")

    def test_security_connect_and_proxy_flow(self):
        with tempfile.TemporaryDirectory() as directory:
            api.ApiHandler.store = api.AstraStore(directory)
            api.ApiHandler.store.initialize()
            api.ApiHandler.store.add_user(
                "bootstrap", "admin", "system-administrator", "admin-password-123", clearance="SENSITIVE"
            )
            api_srv = ThreadingHTTPServer(("127.0.0.1", 0), api.ApiHandler)
            dash_srv = ThreadingHTTPServer(
                ("127.0.0.1", 0),
                astra_dashboard._make_handler(f"http://127.0.0.1:{api_srv.server_port}"),
            )
            threading.Thread(target=api_srv.serve_forever, daemon=True).start()
            threading.Thread(target=dash_srv.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{dash_srv.server_port}"
            try:
                # HTML includes all interactive tabs
                with urllib.request.urlopen(f"{base}/", timeout=60) as resp:
                    html_body = resp.read().decode("utf-8")
                    self.assertIn("Shield &amp; Firewall", html_body)
                    self.assertIn("Compliance &amp; Attest", html_body)
                    self.assertIn("Tactical Map", html_body)
                    self.assertIn("Cases &amp; Records", html_body)

                # Security and Connect live endpoints
                with urllib.request.urlopen(f"{base}/api/security", timeout=30) as resp:
                    sec = json.load(resp)
                    self.assertIn("shield", sec)
                    self.assertIn("compliance", sec)
                    self.assertIn("attestation", sec)
                with urllib.request.urlopen(f"{base}/api/connect", timeout=30) as resp:
                    conn = json.load(resp)
                    self.assertIn("profiles", conn)

                # Authenticated CRUD through same-origin proxy
                login_req = urllib.request.Request(
                    f"{base}/api/v1/sessions",
                    data=json.dumps({"username": "admin", "password": "admin-password-123"}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(login_req, timeout=15) as resp:
                    self.assertEqual(resp.status, 201)
                    token = json.load(resp)["session_id"]

                case_req = urllib.request.Request(
                    f"{base}/api/v1/cases",
                    data=json.dumps({"title": "Proxy Case", "scope": "local", "classification": "INTERNAL"}).encode(),
                    headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
                    method="POST",
                )
                with urllib.request.urlopen(case_req, timeout=15) as resp:
                    self.assertEqual(resp.status, 201)

                list_req = urllib.request.Request(
                    f"{base}/api/v1/cases",
                    headers={"Authorization": f"Bearer {token}"},
                )
                with urllib.request.urlopen(list_req, timeout=15) as resp:
                    cases = json.load(resp)["cases"]
                    self.assertEqual(len(cases), 1)
                    self.assertEqual(cases[0]["title"], "Proxy Case")

                # Logout through proxy
                logout_req = urllib.request.Request(
                    f"{base}/api/v1/sessions/current",
                    headers={"Authorization": f"Bearer {token}"},
                    method="DELETE",
                )
                with urllib.request.urlopen(logout_req, timeout=15) as resp:
                    self.assertEqual(resp.status, 200)
            finally:
                dash_srv.shutdown()
                dash_srv.server_close()
                api_srv.shutdown()
                api_srv.server_close()
                api.ApiHandler.store.close()


if __name__ == "__main__":
    unittest.main()
