import importlib.util
import json
import pathlib
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVICE_DIR = ROOT / "applications" / "astra-services"
sys.path.insert(0, str(SERVICE_DIR))
SPEC = importlib.util.spec_from_file_location("astra_api", SERVICE_DIR / "astra_api.py")
api = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(api)


class AstraApiTests(unittest.TestCase):
    def test_loopback_health_endpoint(self):
        with tempfile.TemporaryDirectory() as directory:
            api.ApiHandler.store = api.AstraStore(directory)
            api.ApiHandler.store.initialize()
            server = ThreadingHTTPServer(("127.0.0.1", 0), api.ApiHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/health", timeout=5) as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(json.load(response), {"audit_valid": True, "status": "ok"})
            finally:
                server.shutdown()
                server.server_close()
                api.ApiHandler.store.close()

    def test_invalid_session_does_not_authenticate(self):
        with tempfile.TemporaryDirectory() as directory:
            api.ApiHandler.store = api.AstraStore(directory)
            api.ApiHandler.store.initialize()
            api.ApiHandler.store.add_user("bootstrap", "admin", "system-administrator", "admin-password-123")
            server = ThreadingHTTPServer(("127.0.0.1", 0), api.ApiHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                request = urllib.request.Request(
                    f"http://127.0.0.1:{server.server_port}/v1/sessions",
                    data=json.dumps({"username": "admin", "password": "wrong-password-123"}).encode(),
                    headers={"Content-Type": "application/json"}, method="POST")
                with self.assertRaises(Exception) as result:
                    urllib.request.urlopen(request, timeout=5)
                self.assertIn("401", str(result.exception))
            finally:
                server.shutdown(); server.server_close(); api.ApiHandler.store.close()


if __name__ == "__main__":
    unittest.main()
