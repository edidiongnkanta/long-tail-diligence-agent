"""CoinGecko API client for the Long Tail Diligence Agent.

Two modes:
  * live  -- reads COINGECKO_API_KEY from the environment and calls the
             CoinGecko Pro API (Analyst plan during the hackathon).
  * demo  -- serves recorded JSON fixtures from ./fixtures so the full
             agent pipeline runs end-to-end offline with no key.

The API key is only ever read from the environment. It is never logged,
never written to disk, and never included in any report output.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PRO_BASE = "https://pro-api.coingecko.com/api/v3"
PUBLIC_BASE = "https://api.coingecko.com/api/v3"
FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"

# Map an API path template to the fixture file that answers it in demo mode.
_FIXTURE_ROUTES = [
    ("/coins/solana/contract/", "coin_by_contract.json"),
    ("/market_chart", "market_chart.json"),
    ("/coins/markets", "category_peers.json"),
    ("/onchain/networks/solana/tokens/", None),  # handled below (info vs token)
    ("/coins/", "coin_detail.json"),
]


class CoinGeckoError(RuntimeError):
    pass


class CoinGeckoClient:
    """Minimal, dependency-free CoinGecko client (stdlib urllib only)."""

    def __init__(self, demo: bool = False, api_key: str | None = None):
        self.demo = demo
        self.api_key = api_key if api_key is not None else os.environ.get(
            "COINGECKO_API_KEY", ""
        ).strip()
        self.base = PRO_BASE if self.api_key else PUBLIC_BASE
        self.calls: list[str] = []  # endpoint paths hit (for the memo's source list)

    # ------------------------------------------------------------------ core
    def get(self, path: str, params: dict | None = None) -> dict | list:
        """GET a CoinGecko endpoint. `path` starts with '/'."""
        self.calls.append(path)
        if self.demo:
            return self._fixture(path)
        if not self.api_key:
            raise CoinGeckoError(
                "COINGECKO_API_KEY is not set. Copy .env.example to .env and "
                "add your key, or run with --demo for offline fixtures."
            )
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(
            url,
            headers={
                "accept": "application/json",
                "x-cg-pro-api-key": self.api_key,
                "user-agent": "long-tail-diligence-agent/0.1",
            },
        )
        last_err: Exception | None = None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < 2:  # rate limited: back off
                    time.sleep(2 * (attempt + 1))
                    last_err = exc
                    continue
                raise CoinGeckoError(
                    f"CoinGecko API returned HTTP {exc.code} for {path}"
                ) from exc
            except urllib.error.URLError as exc:
                last_err = exc
                if attempt < 2:
                    time.sleep(1 + attempt)
        raise CoinGeckoError(f"CoinGecko API unreachable for {path}: {last_err}")

    def _fixture(self, path: str) -> dict | list:
        name = None
        if path.startswith("/onchain/networks/solana/tokens/"):
            name = "onchain_token_info.json" if path.endswith("/info") else "onchain_token.json"
        else:
            for prefix, fname in _FIXTURE_ROUTES:
                if fname and prefix in path:
                    name = fname
                    break
        if not name:
            raise CoinGeckoError(f"No demo fixture recorded for {path}")
        fpath = FIXTURE_DIR / name
        if not fpath.exists():
            raise CoinGeckoError(f"Demo fixture missing: {fpath}")
        return json.loads(fpath.read_text(encoding="utf-8"))

    # ------------------------------------------------------------- endpoints
    def coin_by_solana_mint(self, mint: str) -> dict:
        """Resolve a Solana mint address to its CoinGecko coin record."""
        return self.get(f"/coins/solana/contract/{mint}")

    def coin_detail(self, coin_id: str) -> dict:
        return self.get(
            f"/coins/{coin_id}",
            {
                "localization": "false",
                "tickers": "false",
                "market_data": "true",
                "community_data": "true",
                "developer_data": "false",
                "sparkline": "false",
            },
        )

    def market_chart(self, coin_id: str, days: int = 30) -> dict:
        return self.get(
            f"/coins/{coin_id}/market_chart",
            {"vs_currency": "usd", "days": str(days)},
        )

    def category_peers(self, category_id: str, per_page: int = 50) -> list:
        return self.get(
            "/coins/markets",
            {
                "vs_currency": "usd",
                "category": category_id,
                "order": "market_cap_desc",
                "per_page": str(per_page),
                "page": "1",
                "sparkline": "false",
                "price_change_percentage": "24h,7d,30d",
            },
        )

    def onchain_token(self, mint: str) -> dict:
        """Onchain (GeckoTerminal-powered) token data for a Solana mint."""
        return self.get(f"/onchain/networks/solana/tokens/{mint}")

    def onchain_token_info(self, mint: str) -> dict:
        """Onchain token metadata incl. GT score / security signals."""
        return self.get(f"/onchain/networks/solana/tokens/{mint}/info")
