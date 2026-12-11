"""Offline tests: the full pipeline runs on recorded fixtures, no key needed."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent import run
from coingecko import CoinGeckoClient
from diligence import winsorised_geo_mean
from report import render_html, render_markdown


class TestDemoPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.memo = run(CoinGeckoClient(demo=True), token="aurora-cat", mint=None)

    def test_memo_fields(self):
        m = self.memo
        self.assertEqual(m.symbol, "ACAT")
        self.assertTrue(m.demo)
        self.assertIsNotNone(m.fair_value_mid)
        self.assertLess(m.fair_value_low, m.fair_value_mid)
        self.assertLess(m.fair_value_mid, m.fair_value_high)
        self.assertIn(m.confidence_grade, "ABCD")
        self.assertTrue(m.risk_flags)
        self.assertGreaterEqual(len(m.peer_rows), 10)

    def test_markdown_render(self):
        md = render_markdown(self.memo)
        self.assertIn("Due-Diligence Memo", md)
        self.assertIn("CoinGecko", md)  # attribution present
        self.assertIn("DEMO MODE", md)
        self.assertNotIn("COINGECKO_API_KEY", md)

    def test_html_render(self):
        page = render_html(self.memo)
        self.assertIn("<!DOCTYPE html>", page)
        self.assertIn("CoinGecko", page)
        self.assertIn("<svg", page)  # sparkline rendered


class TestWinsorisedGeoMean(unittest.TestCase):
    def test_outlier_is_clipped(self):
        stats = winsorised_geo_mean([10, 11, 12, 13, 14, 15, 16, 17, 18, 10_000])
        self.assertIsNotNone(stats)
        self.assertLess(stats["shrunk_estimate"], 30)

    def test_too_few_values(self):
        self.assertIsNone(winsorised_geo_mean([5, 6]))


if __name__ == "__main__":
    unittest.main()
