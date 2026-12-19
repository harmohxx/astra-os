#!/usr/bin/env python3
"""Unit tests for real local telemetry, Sentinel posture, and Control Center."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "applications" / "astra-command"))
sys.path.insert(0, str(ROOT / "applications" / "astra-sentinel"))

import astra_command  # noqa: E402
import astra_dashboard  # noqa: E402
import sentinel_status  # noqa: E402


class CommandSentinelDashboardTests(unittest.TestCase):
    def test_command_collects_real_host_metrics(self):
        data = astra_command.collect()
        self.assertTrue(data["hostname"])
        self.assertTrue(data["platform"])
        self.assertGreater(data["storage"]["total_bytes"], 0)
        self.assertIn("used_percent", data["storage"])
        self.assertIsInstance(data["local_addresses"], list)
        if sys.platform == "win32":
            self.assertIsNotNone(data["memory"])
            self.assertGreater(data["memory"]["total_bytes"], 0)
            self.assertIsNotNone(data["uptime_seconds"])

    def test_sentinel_reports_real_hardening_baseline(self):
        report = sentinel_status.inspect()
        summary = report["_summary"]
        self.assertEqual(summary["hardening_configs_total"], 3)
        self.assertEqual(summary["hardening_configs_present"], 3)
        self.assertGreaterEqual(summary["total_tools"], 20)
        for key in ("nftables_policy", "sysctl_hardening", "auditd_rules"):
            self.assertEqual(report["_hardening_configs"][key]["status"], "present")
        if sys.platform == "win32":
            self.assertIsNotNone(report["_windows_firewall"])

    def test_dashboard_renders_html_with_real_data(self):
        snapshot = astra_dashboard.collect_snapshot()
        rendered = astra_dashboard.render_html(snapshot)
        self.assertIn("ASTRA OS Control Center", rendered)
        self.assertIn(snapshot["system"]["hostname"], rendered)
        self.assertIn("Hardening Baseline", rendered)
        self.assertIn("Defensive &amp; Security Tooling", rendered)

    def test_dashboard_writes_output_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "dashboard.html"
            rendered = astra_dashboard.render_html(astra_dashboard.collect_snapshot())
            out.write_text(rendered, encoding="utf-8")
            self.assertTrue(out.is_file())
            self.assertGreater(out.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()
