import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from build_layers import (
    normalize_ubigeo,
    parse_number,
    parse_year,
    classify_src01,
    classify_src02,
    classify_src03
)


class TestCruzaDataRules(unittest.TestCase):

    def test_ubigeo_five_digits(self):
        self.assertEqual(normalize_ubigeo("50101"), "050101")

    def test_ubigeo_six_digits(self):
        self.assertEqual(normalize_ubigeo("050116"), "050116")

    def test_invalid_ubigeo(self):
        self.assertIsNone(normalize_ubigeo("ABC"))

    def test_decimal_comma(self):
        self.assertEqual(parse_number("61,37"), Decimal("61.37"))

    def test_year(self):
        self.assertEqual(parse_year("2024"), 2024)
        self.assertIsNone(parse_year("2024.5"))

    def test_src01_2017_anomaly(self):
        status, reason = classify_src01("050101", 2017, "61.37")
        self.assertEqual(status, "QUARANTINE")
        self.assertEqual(reason, "ANOMALOUS_LOW_VALUE_2017")

    def test_src01_2014_zero(self):
        status, reason = classify_src01("050116", 2014, "0")
        self.assertEqual(status, "QUARANTINE")
        self.assertEqual(reason, "AMBIGUOUS_ZERO_2014")

    def test_src02_valid(self):
        self.assertEqual(classify_src02("31032.97")[0], "CURATED")

    def test_src03_2024_quarantine(self):
        status, reason = classify_src03(2024, "100", ["40", "60"])
        self.assertEqual(status, "QUARANTINE")
        self.assertEqual(reason, "UNIT_INCONSISTENCY_2024")

    def test_src03_coherent(self):
        status, reason = classify_src03(2020, "100", ["40", "60"])
        self.assertEqual(status, "CURATED")
        self.assertEqual(reason, "")

    def test_src03_incoherent(self):
        status, reason = classify_src03(2020, "100", ["40", "50"])
        self.assertEqual(status, "QUARANTINE")
        self.assertEqual(reason, "COMPOSITION_TOTAL_MISMATCH")


if __name__ == "__main__":
    unittest.main()