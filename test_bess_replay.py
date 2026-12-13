import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bess_replay import replay

ROOT = Path(__file__).resolve().parent


def fixture(name="flat"):
    return json.loads((ROOT / f"examples/{name}.json").read_text(encoding="utf-8"))


class ReplayTests(unittest.TestCase):
    def test_flat(self):
        self.assertEqual(replay(fixture()), {
            "currency": "USD", "da_reserve_credit": "120.00", "rt_reserve_true_up": "-180.00",
            "rt_energy_imbalance": "750.00", "net": "690.00",
        })

    def test_variable_entrypoint(self):
        proc = subprocess.run([sys.executable, str(ROOT / "bess_replay.py"),
                               str(ROOT / "examples/variable.json")],
                              check=True, capture_output=True, text=True)
        self.assertEqual(json.loads(proc.stdout), {
            "currency": "USD", "da_reserve_credit": "120.00", "rt_reserve_true_up": "-165.00",
            "rt_energy_imbalance": "737.50", "net": "692.50",
        })

    def test_order_independent(self):
        case = fixture("variable")
        case["rt"].reverse()
        self.assertEqual(replay(case), replay(fixture("variable")))

    def test_missing_quarter(self):
        case = fixture()
        case["rt"].pop()
        with self.assertRaisesRegex(ValueError, "exactly four"):
            replay(case)

    def test_duplicate_quarter(self):
        case = fixture()
        case["rt"][3] = case["rt"][0]
        with self.assertRaisesRegex(ValueError, "duplicate rt quarter"):
            replay(case)

    def test_misaligned_quarter(self):
        case = fixture()
        case["rt"][3]["start_utc"] = "2026-01-01T18:46:00Z"
        with self.assertRaisesRegex(ValueError, "does not align"):
            replay(case)

    def test_reject_non_utc_literal(self):
        case = fixture()
        case["da"]["start_utc"] = "2026-01-01T18:00:00+00:00"
        with self.assertRaisesRegex(ValueError, "must be UTC"):
            replay(case)

    def test_reject_float(self):
        case = fixture()
        case["rt"][0]["energy_price_usd_per_mwh"] = 50.0
        with self.assertRaisesRegex(ValueError, "decimal string"):
            replay(case)

    def test_retains_sign_for_negative_prices_and_imbalance(self):
        case = fixture()
        case["rt"][0]["energy_price_usd_per_mwh"] = "-50"
        case["rt"][1]["energy_imbalance_mw"] = "-15"
        self.assertEqual(replay(case)["rt_energy_imbalance"], "0.00")

    def test_round_line_total_not_quarters(self):
        case = fixture()
        for row in case["rt"]:
            row["energy_imbalance_mw"] = "0.01"
            row["energy_price_usd_per_mwh"] = "1"
        self.assertEqual(replay(case)["rt_energy_imbalance"], "0.01")

    def test_invalid_cli_has_no_partial_statement(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duplicate.json"
            path.write_text('{"da": {}, "da": {}, "rt": []}', encoding="utf-8")
            proc = subprocess.run([sys.executable, str(ROOT / "bess_replay.py"), str(path)],
                                  capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, "")
        self.assertIn("duplicate JSON key: da", proc.stderr)


if __name__ == "__main__":
    unittest.main()
