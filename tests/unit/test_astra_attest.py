import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "applications" / "astra-attest" / "astra_attest.py"


def load_attest():
    spec = importlib.util.spec_from_file_location("astra_attest", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestAstraAttest(unittest.TestCase):
    def test_parse_efivar_bool(self):
        mod = load_attest()
        self.assertEqual(mod.parse_efivar_bool(b"\x07\x00\x00\x00\x01"), 1)
        self.assertEqual(mod.parse_efivar_bool(b"\x07\x00\x00\x00\x00"), 0)
        self.assertIsNone(mod.parse_efivar_bool(b"\x01\x02"))

    def test_parse_tpm2_pcrread(self):
        mod = load_attest()
        sample = """
sha256:
  0 : 0xDEADBEEF
  7 : 0x0123456789ABCDEF
  11: 0xAABBCC
"""
        parsed = mod.parse_tpm2_pcrread(sample)
        self.assertEqual(parsed, {"0": "deadbeef", "7": "0123456789abcdef", "11": "aabbcc"})

    def test_collect_and_verify_baseline_detects_tampering(self):
        mod = load_attest()
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "policy.conf"
            sample.write_text("kernel.kptr_restrict = 2\n", encoding="utf-8")

            baseline = mod.collect_attestation(paths=[sample], efivars_dir=tmp, tpm_devices=())
            signed = mod.sign_bundle_hmac(baseline, "operator-test-secret")
            self.assertTrue(mod.verify_bundle_hmac(signed, "operator-test-secret"))
            self.assertFalse(mod.verify_bundle_hmac(signed, "wrong-secret"))

            # Clean check passes
            current = mod.collect_attestation(paths=[sample], efivars_dir=tmp, tpm_devices=())
            ok = mod.verify_baseline(current, signed, hmac_key="operator-test-secret")
            self.assertTrue(ok["verified"], ok["errors"])

            # Tamper file -> must fail closed
            sample.write_text("kernel.kptr_restrict = 0\n", encoding="utf-8")
            drifted = mod.collect_attestation(paths=[sample], efivars_dir=tmp, tpm_devices=())
            bad = mod.verify_baseline(drifted, signed, hmac_key="operator-test-secret")
            self.assertFalse(bad["verified"])
            self.assertTrue(any("hash drift" in e for e in bad["errors"]))

            # Missing file -> must fail closed
            sample.unlink()
            missing = mod.collect_attestation(paths=[sample], efivars_dir=tmp, tpm_devices=())
            bad2 = mod.verify_baseline(missing, signed, hmac_key="operator-test-secret")
            self.assertFalse(bad2["verified"])
            self.assertTrue(any("missing" in e for e in bad2["errors"]))

    def test_secure_boot_downgrade_and_pcr_mismatch_fail_closed(self):
        mod = load_attest()
        baseline = {
            "secure_boot": {"state": "enabled"},
            "tpm": {"state": "measured", "pcrs": {"0": "aaa", "7": "bbb"}},
            "measured_files": {},
        }
        current = {
            "secure_boot": {"state": "disabled"},
            "tpm": {"state": "measured", "pcrs": {"0": "aaa", "7": "ccc"}},
            "measured_files": {},
        }
        res = mod.verify_baseline(current, baseline, require_secure_boot=True, require_tpm=True)
        self.assertFalse(res["verified"])
        self.assertTrue(any("downgrade" in e for e in res["errors"]))
        self.assertTrue(any("PCR 7" in e for e in res["errors"]))

    def test_cli_round_trip(self):
        mod = load_attest()
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "item.txt"
            sample.write_text("astra-integrity-check\n", encoding="utf-8")
            base_path = Path(tmp) / "baseline.json"
            prev_key = os.environ.get("ASTRA_ATTEST_HMAC_KEY")
            os.environ["ASTRA_ATTEST_HMAC_KEY"] = "unit-test-hmac"
            try:
                rc1 = mod.main(["create-baseline", "--output", str(base_path), "--file", str(sample)])
                self.assertEqual(rc1, 0)
                data = json.loads(base_path.read_text(encoding="utf-8"))
                self.assertIn("hmac_sha256", data)
                rc2 = mod.main(["verify-baseline", "--baseline", str(base_path)])
                self.assertEqual(rc2, 0)
            finally:
                if prev_key is None:
                    os.environ.pop("ASTRA_ATTEST_HMAC_KEY", None)
                else:
                    os.environ["ASTRA_ATTEST_HMAC_KEY"] = prev_key


if __name__ == "__main__":
    unittest.main()
