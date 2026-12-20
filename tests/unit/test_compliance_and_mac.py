import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERVICES_PATH = ROOT / "applications" / "astra-services" / "astra_services.py"
COMPLIANCE_PATH = ROOT / "applications" / "astra-sentinel" / "astra_compliance.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestComplianceAndMAC(unittest.TestCase):
    def test_classification_labels_enforce_no_read_up(self):
        svc = load_module("astra_services_mac", SERVICES_PATH)
        with tempfile.TemporaryDirectory() as tmp:
            store = svc.AstraStore(tmp)
            try:
                store.initialize()
                store.add_user("bootstrap", "admin", "system-administrator", clearance="SENSITIVE")
                store.add_user("admin", "analyst_low", "investigator", clearance="UNCLASSIFIED")
                store.add_user("admin", "analyst_high", "investigator", clearance="RESTRICTED")

                # High-clearance user creates a RESTRICTED case
                case_id = store.create_case("analyst_high", "Restricted Op", "authorized", classification="RESTRICTED")
                report_path = Path(tmp) / "report.json"

                # Low-clearance user cannot create RESTRICTED case or read its report
                with self.assertRaises(PermissionError):
                    store.create_case("analyst_low", "Too High", "authorized", classification="RESTRICTED")
                with self.assertRaises(PermissionError):
                    store.case_report("analyst_low", case_id, report_path)

                # High-clearance user can export the report
                out = store.case_report("analyst_high", case_id, report_path)
                self.assertTrue(out.is_file())
            finally:
                store.close()

    def test_compliance_assessment_reports_truthfully(self):
        comp = load_module("astra_compliance", COMPLIANCE_PATH)
        report = comp.run_assessment()
        self.assertEqual(report["certification_claim"], "none")
        ids = {c["control_id"] for c in report["checks"]}
        self.assertIn("SC-7 / CIS-3.5", ids)
        self.assertIn("CM-6 / CIS-1.5", ids)
        self.assertIn("AC-4 / AC-16", ids)
        self.assertIn("CERT-01", ids)
        cert_check = next(c for c in report["checks"] if c["control_id"] == "CERT-01")
        self.assertEqual(cert_check["status"], "NOT_APPLICABLE")
        # Baseline repo security checks should not fail
        self.assertEqual(report["summary"].get("FAIL", 0), 0, report["checks"])

    def test_compliance_prefers_astra_policy_over_stock_host_file(self):
        comp = load_module("astra_compliance_pref", COMPLIANCE_PATH)
        with tempfile.TemporaryDirectory() as tmp:
            stock = Path(tmp) / "stock_nftables.conf"
            stock.write_text("policy accept;\n", encoding="utf-8")
            astra = Path(tmp) / "astra_nftables.conf"
            astra.write_text("policy drop;\n", encoding="utf-8")

            chosen = comp._find_security_file(str(stock), "system/security/nftables.conf", astra_path=str(astra))
            self.assertEqual(chosen, astra)
            chosen_repo = comp._find_security_file(str(stock), "system/security/nftables.conf")
            self.assertEqual(chosen_repo, ROOT / "system" / "security" / "nftables.conf")

    def test_env_template_has_no_embedded_secrets_and_monitor_doctor_runs(self):
        env_template = ROOT / "runtime" / "env.template"
        self.assertTrue(env_template.is_file())
        for line in env_template.read_text(encoding="utf-8").splitlines():
            clean = line.strip()
            if not clean or clean.startswith("#") or "=" not in clean:
                continue
            key, value = clean.split("=", 1)
            if any(tok in key for tok in ("KEY", "TOKEN", "PASSWORD", "SECRET")):
                self.assertEqual(value, "", f"Secret field {key} must be empty in env.template")

        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        ctl = load_module("astra_ctl_test", ROOT / "astra_ctl.py")
        doctor = ctl.monitor_doctor()
        self.assertTrue(doctor["env_template_present"])
        self.assertIn("shodan", doctor["external_feeds"])
        self.assertIn("wazuh", doctor["monitoring_tools"])
        self.assertIn("opencti", doctor["monitoring_tools"])
        self.assertIn("misp", doctor["monitoring_tools"])


if __name__ == "__main__":
    unittest.main()
