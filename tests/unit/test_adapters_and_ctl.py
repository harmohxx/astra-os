import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps"))
sys.path.insert(0, str(ROOT))

import usgs_seismic
import noaa_alerts
import astra_ctl


class TestFeedAdaptersAndCtl(unittest.TestCase):
    def test_usgs_parse_features(self):
        sample_geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "id": "us7000m123",
                    "properties": {
                        "mag": 6.2,
                        "place": "120 km E of Tokyo, Japan",
                        "time": 1698750000000,
                        "tsunami": 1,
                        "url": "https://earthquake.usgs.gov/earthquakes/eventpage/us7000m123",
                        "alert": "yellow"
                    },
                    "geometry": {
                        "type": "Point",
                        "coordinates": [141.5, 36.2, 35.0]
                    }
                },
                {
                    "type": "Feature",
                    "id": "us7000m124",
                    "properties": {
                        "mag": 3.1,
                        "place": "10 km N of Ridgecrest, CA",
                        "time": 1698751000000,
                        "tsunami": 0,
                        "url": "https://earthquake.usgs.gov/earthquakes/eventpage/us7000m124",
                        "alert": None
                    },
                    "geometry": {
                        "type": "Point",
                        "coordinates": [-117.6, 35.7, 8.0]
                    }
                }
            ]
        }
        # With min_mag=4.5, only the M6.2 should be returned
        parsed = usgs_seismic.parse_features(sample_geojson, min_mag=4.5)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["magnitude"], 6.2)
        self.assertEqual(parsed[0]["place"], "120 km E of Tokyo, Japan")
        self.assertTrue(parsed[0]["tsunami"])
        self.assertEqual(parsed[0]["alert"], "yellow")
        self.assertEqual(parsed[0]["latitude"], 36.2)
        self.assertEqual(parsed[0]["longitude"], 141.5)

    def test_noaa_parse_alerts(self):
        sample_alerts = {
            "features": [
                {
                    "properties": {
                        "id": "NWS-ALERT-1",
                        "event": "Tsunami Warning",
                        "headline": "Tsunami Warning in effect for Coastal Areas",
                        "severity": "Extreme",
                        "urgency": "Immediate",
                        "certainty": "Observed",
                        "areaDesc": "Coastal Zone A",
                        "effective": "2026-10-31T12:00:00Z",
                        "expires": "2026-10-31T18:00:00Z",
                        "instruction": "Evacuate inland immediately."
                    }
                }
            ]
        }
        parsed = noaa_alerts.parse_alerts(sample_alerts)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["event"], "Tsunami Warning")
        self.assertEqual(parsed[0]["severity"], "Extreme")
        self.assertEqual(parsed[0]["instruction"], "Evacuate inland immediately.")

    def test_evidence_hash_cmd(self):
        with tempfile.NamedTemporaryFile("wb", delete=False) as tf:
            tf.write(b"astra evidence test payload")
            tf_path = tf.name

        try:
            class Args:
                file = tf_path

            with patch("sys.stdout") as mock_stdout:
                ret = astra_ctl.cmd_evidence_hash(Args())
                self.assertEqual(ret, 0)
        finally:
            pathlib.Path(tf_path).unlink(missing_ok=True)

    def test_astra_eye_html_generation(self):
        sys.path.insert(0, str(ROOT / "applications" / "astra-eye"))
        import astra_eye
        mock_features = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [36.8, -1.2]},
                    "properties": {"title": "Test Point", "type": "geo_record", "severity": "low"}
                }
            ]
        }
        html_out = astra_eye.generate_offline_html(mock_features, title="Test Tactical Map")
        self.assertIn("Test Tactical Map", html_out)
        self.assertIn("Test Point", html_out)
        self.assertIn("svg-map", html_out)
        self.assertIn("NASA Blue Marble", html_out)
        self.assertIn("data:image/jpeg;base64", html_out)

    def test_astra_connect_profiles(self):
        sys.path.insert(0, str(ROOT / "applications" / "astra-connect"))
        import astra_connect
        with tempfile.NamedTemporaryFile("w", delete=False) as tf:
            tf_path = pathlib.Path(tf.name)

        try:
            profiles = astra_connect.load_profiles(tf_path)
            self.assertIn("cisa_feed", profiles)
            self.assertIn("sdr_adsb", profiles)
            profiles["sdr_adsb"]["enabled"] = True
            astra_connect.save_profiles(profiles, tf_path)
            reloaded = astra_connect.load_profiles(tf_path)
            self.assertTrue(reloaded["sdr_adsb"]["enabled"])
        finally:
            tf_path.unlink(missing_ok=True)

    def test_domain_awareness_normalizes_ais_and_preserves_zero_coordinates(self):
        import domain_awareness
        sample = {"ships": [{"MMSI": "123456789", "NAME": "TEST VESSEL", "LAT": 0, "LON": 0, "sog": 0}]}
        with patch.object(domain_awareness, "fetch_json", return_value=sample), \
             patch.object(domain_awareness, "require_target") as allowed:
            records = domain_awareness.ship_records("https://ais.example.test/v1/ships", "test-token")
        allowed.assert_called_once_with("https://ais.example.test/v1/ships")
        self.assertEqual(records[0]["mmsi"], "123456789")
        self.assertEqual(records[0]["latitude"], 0)
        self.assertEqual(records[0]["longitude"], 0)


if __name__ == "__main__":
    unittest.main()
