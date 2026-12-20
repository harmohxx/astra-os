import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("astra_services", ROOT / "applications" / "astra-services" / "astra_services.py")
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class AstraStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = module.AstraStore(self.temp.name)
        self.store.initialize()
        self.store.add_user("bootstrap", "admin", "system-administrator", "admin-password-123")
        self.store.add_user("admin", "forensic", "digital-forensics-officer", "forensic-password-123")
        self.store.add_user("admin", "geo", "geospatial-analyst", "geo-password-123")
        self.store.add_user("admin", "analyst", "intelligence-analyst", "analyst-password-123")
        self.store.add_user("admin", "emergency", "emergency-operations-officer", "emergency-password-123")

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def test_case_evidence_and_audit_chain(self):
        case_id = self.store.create_case("forensic", "Disk image review", "Authorized case scope")
        source = pathlib.Path(self.temp.name, "source.bin")
        source.write_bytes(b"forensic evidence")
        evidence_id, digest = self.store.add_evidence("forensic", case_id, source)
        self.assertEqual(len(digest), 64)
        self.assertTrue(self.store.verify_evidence("forensic", evidence_id))
        report = self.store.case_report("forensic", case_id, pathlib.Path(self.temp.name, "case-report.json"))
        self.assertIn(evidence_id, report.read_text(encoding="utf-8"))
        self.assertTrue(self.store.verify_audit())

    def test_geo_and_incident_records(self):
        geojson = pathlib.Path(self.temp.name, "records.geojson")
        geojson.write_text(json.dumps({"type": "FeatureCollection", "features": [{
            "type": "Feature", "geometry": {"type": "Point", "coordinates": [36.8219, -1.2921]},
            "properties": {"category": "test", "source": "unit-test"}}]}), encoding="utf-8")
        self.assertEqual(self.store.import_geojson("geo", geojson), 1)
        incident_id = self.store.create_incident("emergency", "Test incident", "exercise", "low", "unit-test", -1.2921, 36.8219)
        self.assertTrue(incident_id.startswith("INC-"))
        self.assertTrue(self.store.verify_audit())

    def test_role_is_enforced(self):
        with self.assertRaises(PermissionError):
            self.store.create_case("geo", "Unauthorized", "none")

    def test_collection_is_hashed_audited_and_mapped(self):
        sources = [{"name": "test-feed", "limitations": "test data"}]
        records = [
            {"kind": "aircraft", "icao24": "abc123", "callsign": "TEST1", "latitude": -1.2921, "longitude": 36.8219},
            {"kind": "ship", "mmsi": "123456789", "name": "TEST VESSEL", "latitude": None, "longitude": None},
        ]
        collection_id, digest, mapped = self.store.record_collection("analyst", sources, records, "2026-12-20T00:00:00+00:00")
        self.assertTrue(collection_id.startswith("COL-"))
        self.assertEqual(len(digest), 64)
        self.assertEqual(mapped, 1)
        exported, verified = self.store.export_collection("analyst", collection_id)
        self.assertTrue(verified)
        self.assertEqual(exported["records"][0]["callsign"], "TEST1")
        self.assertTrue(self.store.verify_audit())

    def test_password_session_entities_and_timeline(self):
        session = self.store.authenticate("forensic", "forensic-password-123")
        self.assertEqual(self.store.actor_for_session(session), "forensic")
        case_id = self.store.create_case("forensic", "Timeline", "Authorized")
        first = self.store.add_entity("admin", "organization", "Example Org", "approved-record")
        second = self.store.add_entity("admin", "domain", "example.org", "approved-record")
        relation = self.store.relate_entities("admin", first, second, "operates", "approved-record")
        event = self.store.add_timeline_event("forensic", case_id, "2026-10-31T00:00:00+00:00", "Case opened", "case-record")
        self.assertTrue(relation.startswith("REL-"))
        self.assertTrue(event.startswith("EVT-"))
        self.assertTrue(self.store.verify_audit())


if __name__ == "__main__":
    unittest.main()
