import json
import tempfile
import unittest
from pathlib import Path

from scripts.gpsr_check import evaluate_product, main

GOOD_SKU = {
    "product_name": "USB-C Mini Desk Fan",
    "model_sku": "HZ-FAN-2027",
    "batch_or_gtin": "6971234567890",
    "category": "electronics",
    "specs": {"voltage_or_battery": "5V DC / Li-ion"},
    "manufacturer": {
        "name": "Hangzhou Breeze Tech Co., Ltd.",
        "address": "No. 88 Wenyi West Rd, Hangzhou 310012",
        "contact": "qa@breezetech.example",
    },
    "eu_rp": {
        "name": "EuroRep GmbH",
        "address": "Königsallee 15, 40212 Düsseldorf",
        "country": "DE",
        "contact": "rp@eurorep.example",
    },
}

BAD_SKU = {
    "product_name": "Kids Blocks",
    "model_sku": "TOY-BAD-1",
    "category": "toys_kids",
    "manufacturer": {"name": "Demo", "address": "Yiwu", "contact": "not-an-email"},
    "eu_rp": {"name": "US Rep", "address": "NYC", "country": "US", "contact": "rp@example.com"},
}


class GpsrCheckTests(unittest.TestCase):
    def test_valid_sku_passes(self) -> None:
        r = evaluate_product(GOOD_SKU)
        self.assertEqual(r["score"], 100)
        self.assertTrue(r["amazon_100632_ready"])

    def test_bad_sku_flags_100632_and_country(self) -> None:
        r = evaluate_product(BAD_SKU)
        codes = {i["code"] for i in r["issues"]}
        self.assertIn("GPSR-TRACEABILITY", codes)
        self.assertIn("GPSR-MFG-CONTACT", codes)
        self.assertIn("AMZ-100632-COUNTRY", codes)
        self.assertFalse(r["amazon_100632_ready"])

    def test_cli_json_and_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ok_p = Path(tmp) / "ok.json"
            ok_p.write_text(json.dumps([GOOD_SKU]), encoding="utf-8")
            bad_p = Path(tmp) / "bad.json"
            bad_p.write_text(json.dumps([GOOD_SKU, BAD_SKU]), encoding="utf-8")
            self.assertEqual(main(["--path", str(ok_p), "--fail-on-error", "true"]), 0)
            self.assertEqual(main(["--path", str(bad_p), "--fail-on-error", "true"]), 1)
            self.assertEqual(main(["--path", str(bad_p), "--fail-on-error", "false"]), 0)


if __name__ == "__main__":
    unittest.main()
