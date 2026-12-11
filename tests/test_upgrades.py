"""Offline tests for backtest, daemon diffing and the exit simulator."""

import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent import demo_watchlist, run, run_watchlist  # noqa: E402
from backtest import (collect_samples, evaluate, load_demo_history,  # noqa: E402
                      make_synthetic_history, render_backtest_markdown)
from coingecko import CoinGeckoClient  # noqa: E402
from daemon import (OverlayClient, diff_snapshots, load_gen2_overlay,  # noqa: E402
                    memo_snapshot, render_digest_telegram, scan_once)
from exit_sim import (cp_price_factor, cp_proceeds, dump_scenario,  # noqa: E402
                      estimate_exit, exit_markdown)


class ExitSimTests(unittest.TestCase):
    def setUp(self):
        self.memo = run(CoinGeckoClient(demo=True), "aurora-cat", None)

    def test_constant_product_math(self):
        # depth = reserve/2 = 50k; sell 50k at spot -> proceeds 25k.
        self.assertAlmostEqual(cp_proceeds(50_000, 100_000), 25_000)
        self.assertAlmostEqual(cp_price_factor(50_000, 100_000), 0.25)
        # Tiny sell -> negligible slippage; huge sell -> proceeds < depth.
        self.assertGreater(cp_proceeds(10, 100_000), 9.99)
        self.assertLess(cp_proceeds(10_000_000, 100_000), 50_000)

    def test_estimate_exit_scales_with_size(self):
        small = estimate_exit(self.memo, 500)
        big = estimate_exit(self.memo, 50_000)
        self.assertLess(small.slippage_pct, big.slippage_pct)
        self.assertLess(small.days_to_exit, big.days_to_exit)
        self.assertIn("clip", small.verdict + big.verdict)

    def test_dump_scenario_uses_largest_wallet(self):
        dump = dump_scenario(self.memo)
        self.assertIsNotNone(dump.stack_usd)
        self.assertIn("Largest wallet", dump.seller_label)
        self.assertLess(dump.price_impact_pct, 0)

    def test_exit_markdown_section(self):
        text = "\n".join(exit_markdown(self.memo))
        self.assertIn("## Exit reality", text)
        self.assertIn("Dump scenario", text)
        self.assertIn("constant-product", text)


class BacktestTests(unittest.TestCase):
    def test_synthetic_fixture_is_labelled_and_deterministic(self):
        a, b = make_synthetic_history(), make_synthetic_history()
        self.assertEqual(a["series"]["synth-alpha"][10],
                         b["series"]["synth-alpha"][10])
        self.assertIn("SYNTHETIC", a["_note"])

    def test_harness_runs_and_reports_warts(self):
        samples = collect_samples(load_demo_history())
        self.assertGreater(len(samples), 100)
        metrics = evaluate(samples)
        for h in (7, 14, 30):
            self.assertIn(h, metrics)
            self.assertGreater(metrics[h]["n"], 0)
            # Signal-free DGP: no fabricated edge may appear.
            self.assertLess(metrics[h]["directional_hit_rate"], 0.65)
            self.assertGreater(metrics[h]["mae_model"],
                               metrics[h]["mae_persistence"])

    def test_demo_report_carries_synthetic_banner(self):
        metrics = evaluate(collect_samples(load_demo_history()))
        md = render_backtest_markdown(metrics, 14, demo=True)
        self.assertIn("SYNTHETIC DEMO DATA", md)
        self.assertIn("not** model performance", md.replace("\n", " "))


class DaemonTests(unittest.TestCase):
    def _snapshots(self):
        client = CoinGeckoClient(demo=True)
        memos, failures = run_watchlist(client, demo_watchlist())
        self.assertFalse(failures)
        gen1 = [memo_snapshot(m, 0.0) for m in memos]
        overlay = OverlayClient(CoinGeckoClient(demo=True), load_gen2_overlay())
        memos2, failures2 = run_watchlist(overlay, demo_watchlist())
        self.assertFalse(failures2)
        gen2 = [memo_snapshot(m, 0.0) for m in memos2]
        return gen1, gen2

    def test_first_scan_is_baseline(self):
        gen1, _ = self._snapshots()
        diffs = diff_snapshots(None, gen1)
        self.assertEqual(len(diffs), len(gen1))
        self.assertTrue(all(d.severity == "info" for d in diffs))

    def test_gen2_diff_catches_story_and_skips_unchanged(self):
        gen1, gen2 = self._snapshots()
        diffs = diff_snapshots({"tokens": gen1}, gen2)
        by_id = {d.coin_id: d for d in diffs}
        self.assertNotIn("orbit-owl", by_id)          # unchanged -> silent
        self.assertEqual(by_id["puddle-frog"].severity, "alert")   # reserve -53%
        self.assertEqual(by_id["basalt-bear"].severity, "alert")   # mint authority
        self.assertEqual(by_id["velvet-whale"].severity, "alert")  # GT collapse
        aurora = " ".join(by_id["aurora-cat"].changes)
        self.assertIn("flag cleared", aurora)          # concentration dispersed
        solstice = " ".join(by_id["solstice-fox"].changes)
        self.assertIn("liquidity reserve", solstice)

    def test_flag_identity_ignores_numbers(self):
        gen1, gen2 = self._snapshots()
        diffs = diff_snapshots({"tokens": gen1}, gen2)
        puddle = next(d for d in diffs if d.coin_id == "puddle-frog")
        # Thin-liquidity flag existed in both gens ($9K -> $4.2K): it is
        # the same flag, not a new one.
        self.assertFalse(any("Thin onchain" in c for c in puddle.changes))

    def test_telegram_digest_format(self):
        gen1, gen2 = self._snapshots()
        diffs = diff_snapshots({"tokens": gen1}, gen2)
        tg = render_digest_telegram(diffs, 6, demo=True)
        self.assertLess(len(tg), 3500)
        self.assertNotIn("|", tg)                     # no markdown tables
        self.assertIn("DEMO DATA", tg)
        self.assertIn("CoinGecko", tg)

    def test_scan_once_persists_and_diffs(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            md1, _, diffs1 = scan_once(CoinGeckoClient(demo=True),
                                       demo_watchlist(), None, state,
                                       demo=True, generation=1)
            self.assertIn("baseline", md1)
            overlay = OverlayClient(CoinGeckoClient(demo=True),
                                    load_gen2_overlay())
            md2, tg2, diffs2 = scan_once(overlay, demo_watchlist(), None,
                                         state, demo=True, generation=2)
            self.assertIn("Alerts", md2)
            self.assertTrue(any(d.severity == "alert" for d in diffs2))
            self.assertEqual(len(list(state.glob("snapshot-*.json"))), 2)


if __name__ == "__main__":
    unittest.main()


class LiveShapeRegressionTests(unittest.TestCase):
    def test_authority_yes_no_strings(self):
        # Live /info returns "no"/"unknown" strings; they must NOT flag.
        from diligence import analyse
        detail = {"id": "x", "name": "X", "symbol": "x", "categories": [],
                  "platforms": {"solana": "mint"}, "links": {"homepage": ["h"]},
                  "market_data": {
                      "current_price": {"usd": 1.0},
                      "market_cap": {"usd": 10_000_000},
                      "fully_diluted_valuation": {"usd": 10_000_000},
                      "total_volume": {"usd": 1_000_000},
                      "circulating_supply": 10_000_000,
                      "ath_change_percentage": {"usd": -10}}}
        info = {"data": {"attributes": {
            "gt_score": 80, "mint_authority": "no",
            "freeze_authority": "no", "is_honeypot": "unknown",
            "holders": {"count": 1000,
                        "distribution_percentage": {"top_10": "10.0"}}}}}
        peers = [{"name": f"P{i}", "symbol": "p", "market_cap": 20_000_000,
                  "total_volume": 2_000_000,
                  "fully_diluted_valuation": 20_000_000} for i in range(6)]
        memo = analyse(detail, {"prices": []}, None, info, peers, sources=[])
        joined = " ".join(memo.risk_flags)
        self.assertNotIn("Mint authority", joined)
        self.assertNotIn("Freeze authority", joined)
        self.assertNotIn("honeypot", joined)
        info["data"]["attributes"]["mint_authority"] = "yes"
        memo2 = analyse(detail, {"prices": []}, None, info, peers, sources=[])
        self.assertIn("Mint authority", " ".join(memo2.risk_flags))
