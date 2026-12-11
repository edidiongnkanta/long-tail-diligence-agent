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


class TestWatchlistRanking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from agent import demo_watchlist, run_watchlist
        from shortlist import rank_memos
        memos, failures = run_watchlist(CoinGeckoClient(demo=True),
                                        demo_watchlist())
        assert not failures, failures
        cls.ranked = rank_memos(memos)

    def test_six_tokens_ranked_and_discriminating(self):
        self.assertEqual(len(self.ranked), 6)
        scores = [r.score for r in self.ranked]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertGreater(scores[0] - scores[-1], 80)  # real spread

    def test_clean_cheap_token_wins(self):
        self.assertEqual(self.ranked[0].memo.symbol, "SFOX")
        self.assertEqual(self.ranked[0].severe_flags, 0)

    def test_structural_risk_sinks(self):
        bottom_two = {r.memo.symbol for r in self.ranked[-2:]}
        self.assertEqual(bottom_two, {"PFROG", "VWHL"})
        for r in self.ranked[-2:]:
            self.assertGreaterEqual(r.severe_flags, 2)

    def test_shortlist_renders(self):
        from report import render_shortlist_html, render_shortlist_markdown
        md = render_shortlist_markdown(self.ranked, "T", demo=True)
        self.assertIn("Solstice Fox", md)
        self.assertIn("CoinGecko", md)
        self.assertIn("DEMO MODE", md)
        page = render_shortlist_html(self.ranked, "T", demo=True)
        self.assertIn("<table>", page)
        self.assertIn("CoinGecko", page)


class TestCompareAndDiscover(unittest.TestCase):
    def test_compare_verdict(self):
        from report import render_compare_html, render_compare_markdown
        client = CoinGeckoClient(demo=True)
        a = run(client, token="solstice-fox")
        b = run(client, token="velvet-whale")
        md = render_compare_markdown(a, b)
        self.assertIn("Verdict: Solstice Fox", md)
        self.assertIn("Largest wallet", md)
        self.assertIn("Verdict", render_compare_html(a, b))

    def test_discover_pipeline(self):
        from agent import discover_candidates, run_watchlist
        client = CoinGeckoClient(demo=True)
        mints, notes = discover_candidates(client, 4)
        self.assertEqual(len(mints), 4)
        self.assertTrue(any("megafilter" in n for n in notes))
        memos, failures = run_watchlist(client, [f"mint:{m}" for m in mints])
        self.assertEqual(len(memos), 4)
        self.assertEqual(failures, [])

    def test_wallet_intel_and_memo_sections(self):
        memo = run(CoinGeckoClient(demo=True), token="velvet-whale")
        self.assertGreater(memo.wallet_intel["top1_holder_pct"], 20)
        self.assertIn("severe", memo.risk_severities)
        md = render_markdown(memo)
        for section in ("Bull / bear", "Wallet intel",
                        "What would change this grade", "Position sizing",
                        "Source endpoint"):
            self.assertIn(section, md)
