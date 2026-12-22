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
SERVICE_DIR = ROOT / "applications" / "astra-services"
sys.path.insert(0, str(SERVICE_DIR))
SPEC = importlib.util.spec_from_file_location("astra_api", SERVICE_DIR / "astra_api.py")
api = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(api)


def _req(url, method="GET", data=None, token=None):
    headers = {}
    body = None
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.status, json.load(resp)


class AstraApiTests(unittest.TestCase):
    def _start_server(self, directory):
        api.ApiHandler.store = api.AstraStore(directory)
        api.ApiHandler.store.initialize()
        server = ThreadingHTTPServer(("127.0.0.1", 0), api.ApiHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server

    def _stop_server(self, server):
        server.shutdown()
        server.server_close()
        api.ApiHandler.store.close()

    def test_loopback_health_and_status_endpoints(self):
        with tempfile.TemporaryDirectory() as directory:
            server = self._start_server(directory)
            base = f"http://127.0.0.1:{server.server_port}"
            try:
                status, body = _req(f"{base}/health")
                self.assertEqual(status, 200)
                self.assertEqual(body, {"audit_valid": True, "status": "ok"})

                status, body = _req(f"{base}/v1/status")
                self.assertEqual(status, 200)
                self.assertEqual(body["api_version"], "0.2")
                self.assertTrue(body["audit_valid"])
                self.assertIn("counts", body)
            finally:
                self._stop_server(server)

    def test_invalid_session_does_not_authenticate(self):
        with tempfile.TemporaryDirectory() as directory:
            server = self._start_server(directory)
            api.ApiHandler.store.add_user("bootstrap", "admin", "system-administrator", "admin-password-123")
            base = f"http://127.0.0.1:{server.server_port}"
            try:
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    _req(f"{base}/v1/sessions", method="POST",
                         data={"username": "admin", "password": "wrong-password-123"})
                self.assertEqual(ctx.exception.code, 401)

                with self.assertRaises(urllib.error.HTTPError) as ctx2:
                    _req(f"{base}/v1/cases")
                self.assertEqual(ctx2.exception.code, 401)
            finally:
                self._stop_server(server)

    def test_authenticated_crud_geo_audit_and_logout(self):
        with tempfile.TemporaryDirectory() as directory:
            server = self._start_server(directory)
            api.ApiHandler.store.add_user(
                "bootstrap", "admin", "system-administrator", "admin-password-123", clearance="SENSITIVE"
            )
            base = f"http://127.0.0.1:{server.server_port}"
            try:
                code, auth = _req(f"{base}/v1/sessions", method="POST",
                                  data={"username": "admin", "password": "admin-password-123"})
                self.assertEqual(code, 201)
                token = auth["session_id"]

                # Cases + Timeline
                code, created = _req(f"{base}/v1/cases", method="POST", token=token,
                                     data={"title": "Test Case", "scope": "local", "classification": "RESTRICTED"})
                self.assertEqual(code, 201)
                case_id = created["case_id"]

                code, _ = _req(f"{base}/v1/timeline", method="POST", token=token, data={
                    "case_id": case_id, "occurred_at": "2026-12-22T00:00:00+00:00",
                    "description": "Initial event", "source_reference": "unit-test",
                })
                self.assertEqual(code, 201)

                code, detail = _req(f"{base}/v1/cases/{case_id}", token=token)
                self.assertEqual(code, 200)
                self.assertEqual(detail["case"]["classification"], "RESTRICTED")
                self.assertEqual(len(detail["timeline"]), 1)

                # Incident + GeoJSON
                code, _ = _req(f"{base}/v1/incidents", method="POST", token=token, data={
                    "title": "Power Outage", "category": "infra", "severity": "high",
                    "source": "unit-test", "latitude": 37.77, "longitude": -122.42,
                })
                self.assertEqual(code, 201)

                code, geo = _req(f"{base}/v1/geo", token=token)
                self.assertEqual(code, 200)
                self.assertEqual(geo["type"], "FeatureCollection")
                self.assertEqual(len(geo["features"]), 1)

                # Entities + Audit
                code, _ = _req(f"{base}/v1/entities", method="POST", token=token, data={
                    "entity_type": "host", "name": "workstation-1", "source": "unit-test",
                })
                self.assertEqual(code, 201)

                code, audit = _req(f"{base}/v1/audit?limit=10", token=token)
                self.assertEqual(code, 200)
                self.assertTrue(audit["audit_valid"])
                self.assertGreaterEqual(len(audit["entries"]), 4)

                # Shield / Compliance / Collections endpoints respond cleanly
                code, _ = _req(f"{base}/v1/collections", token=token)
                self.assertEqual(code, 200)
                code, _ = _req(f"{base}/v1/shield", token=token)
                self.assertEqual(code, 200)
                code, _ = _req(f"{base}/v1/compliance", token=token)
                self.assertEqual(code, 200)

                # Logout revokes session
                code, rev = _req(f"{base}/v1/sessions/current", method="DELETE", token=token)
                self.assertEqual(code, 200)
                self.assertTrue(rev["revoked"])
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    _req(f"{base}/v1/cases", token=token)
                self.assertEqual(ctx.exception.code, 401)
            finally:
                self._stop_server(server)

    def test_clearance_and_rbac_enforced_over_api(self):
        with tempfile.TemporaryDirectory() as directory:
            server = self._start_server(directory)
            api.ApiHandler.store.add_user(
                "bootstrap", "admin", "system-administrator", "admin-password-123", clearance="SENSITIVE"
            )
            api.ApiHandler.store.add_user(
                "admin", "viewer", "read-only-user", "viewer-password-123", clearance="UNCLASSIFIED"
            )
            base = f"http://127.0.0.1:{server.server_port}"
            try:
                _, admin_auth = _req(f"{base}/v1/sessions", method="POST",
                                     data={"username": "admin", "password": "admin-password-123"})
                _, created = _req(f"{base}/v1/cases", method="POST", token=admin_auth["session_id"],
                                  data={"title": "Restricted Case", "scope": "local", "classification": "SENSITIVE"})
                secret_id = created["case_id"]

                _, viewer_auth = _req(f"{base}/v1/sessions", method="POST",
                                      data={"username": "viewer", "password": "viewer-password-123"})
                vtok = viewer_auth["session_id"]

                # Viewer cannot see SENSITIVE case in list or direct get
                _, cases_resp = _req(f"{base}/v1/cases", token=vtok)
                self.assertEqual(cases_resp["cases"], [])
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    _req(f"{base}/v1/cases/{secret_id}", token=vtok)
                self.assertEqual(ctx.exception.code, 401)

                # Viewer cannot read audit log
                with self.assertRaises(urllib.error.HTTPError) as ctx2:
                    _req(f"{base}/v1/audit", token=vtok)
                self.assertEqual(ctx2.exception.code, 401)
            finally:
                self._stop_server(server)


if __name__ == "__main__":
    unittest.main()
