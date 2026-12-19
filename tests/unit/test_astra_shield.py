#!/usr/bin/env python3
"""Unit tests for ASTRA Shield real status and firewall policy checks."""
import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "applications" / "astra-sentinel"))

import astra_shield  # noqa: E402


class AstraShieldTests(unittest.TestCase):
    def test_status_reports_real_policy_and_tools(self):
        status = astra_shield.get_status()
        self.assertIsNotNone(status["firewall_policy_file"])
        self.assertTrue(Path(status["firewall_policy_file"]).is_file())
        for tool in ("nftables", "tor", "torsocks", "macchanger", "usbguard"):
            self.assertIn(tool, status)
            self.assertIn(status[tool]["status"], ("available", "not-installed", "error"))

    def test_firewall_policy_prints_default_drop(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = astra_shield.cmd_firewall_policy(None)
        self.assertEqual(rc, 0)
        text = buf.getvalue()
        self.assertIn("table inet astra_filter", text)
        self.assertIn("policy drop", text)


if __name__ == "__main__":
    unittest.main()
