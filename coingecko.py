"""CoinGecko API client for the Long Tail Diligence Agent.

Modes:
  * live  -- calls the CoinGecko Pro API (Analyst plan during the
             hackathon). Two auth routes: (1) COINGECKO_API_KEY from the
             environment/.env (the route for anyone cloning this repo);
             (2) if no env key is set, an optional vault surrogate
             (Muse custom-connector dynamic credentials, provider
             "custom.coingecko") if that helper is importable on this
             machine. The surrogate path is import-guarded: on a plain
             clone it simply isn't present and route (1) applies.
  * demo  -- serves recorded JSON fixtures from ./fixtures so the full
             agent pipeline runs end-to-end offline with no key.

The API key is never hardcoded, logged, written to disk by this code, or
included in any report output. With the surrogate route the real key
never enters this process at all.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PRO_BASE = "https://pro-api.coingecko.com/api/v3"
PUBLIC_BASE = "https://api.coingecko.com/api/v3"
FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"

def _demo_index() -> dict:
    """Map demo coin ids / mints to their fixture directories."""
    path = FIXTURE_DIR / "tokens" / "index.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"tokens": {}, "mints": {}}


class CoinGeckoError(RuntimeError):
    pass


_SURROGATE = "unset"


def _load_surrogate():
    """Return (add_surrogate_to_request, read_json_response) or None.

    Optional Muse vault bridge: only present on the author's machine.
    Any import failure means "not available" — never an error.
    """
    global _SURROGATE
    if _SURROGATE != "unset":
        return _SURROGATE
    _SURROGATE = None
    try:
        helper_dir = "/opt/muse/skills/custom-connector-setup/bin"
        if helper_dir not in sys.path:
            sys.path.insert(0, helper_dir)
        from dynamic_credentials import (  # type: ignore
            add_surrogate_to_request,
            read_json_response,
        )
        _SURROGATE = (add_surrogate_to_request, read_json_response)
    except Exception:
        _SURROGATE = None
    return _SURROGATE


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


class CoinGeckoClient:
    """Minimal, dependency-free CoinGecko client (stdlib urllib only)."""

    def __init__(self, demo: bool = False, api_key: str | None = None):
        self.demo = demo
        self.api_key = api_key if api_key is not None else os.environ.get(
            "COINGECKO_API_KEY", ""
        ).strip()
        self._surrogate = None if (demo or self.api_key) else _load_surrogate()
        self.base = PRO_BASE if (self.api_key or self._surrogate) else PUBLIC_BASE
        self.calls: list[str] = []  # endpoint paths hit (for the memo's source list)

    # ------------------------------------------------------------------ core
    def get(self, path: str, params: dict | None = None) -> dict | list:
        """GET a CoinGecko endpoint. `path` starts with '/'."""
        self.calls.append(path)
        if self.demo:
            return self._fixture(path)
        if not self.api_key and not self._surrogate:
            raise CoinGeckoError(
                "COINGECKO_API_KEY is not set. Copy .env.example to .env and "
                "add your key, or run with --demo for offline fixtures."
            )
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        last_err: Exception | None = None
        for attempt in range(4):
            headers = {
                "accept": "application/json",
                "user-agent": "long-tail-diligence-agent/0.1",
            }
            if self.api_key:
                headers["x-cg-pro-api-key"] = self.api_key
            req = urllib.request.Request(url, headers=headers)
            opener = urllib.request.urlopen
            if self._surrogate:
                add_surrogate, read_json = self._surrogate
                add_surrogate(
                    req,
                    "custom.coingecko",
                    allowed_hosts=["pro-api.coingecko.com", "api.coingecko.com"],
                )
                opener = urllib.request.build_opener(_NoRedirect()).open
            try:
                with opener(req, timeout=30) as resp:
                    if self._surrogate:
                        return read_json(resp)
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < 3:  # rate limited: back off
                    time.sleep(5 * (attempt + 1))
                    last_err = exc
                    continue
                body = ""
                try:
                    body = exc.read().decode("utf-8", "replace")[:300]
                except Exception:
                    pass
                raise CoinGeckoError(
                    f"CoinGecko API returned HTTP {exc.code} for {path}: {body}"
                ) from exc
            except urllib.error.URLError as exc:
                last_err = exc
                if attempt < 3:
                    time.sleep(1 + attempt)
        raise CoinGeckoError(f"CoinGecko API unreachable for {path}: {last_err}")

    def _fixture(self, path: str) -> dict | list:
        """Serve a recorded fixture, routed by coin id / mint in the path.

        Per-token fixtures live in fixtures/tokens/<coin-id>/; shared
        fixtures (peer comp set, megafilter pools) live in fixtures/.
        Unknown demo tokens fall back to the original aurora-cat fixtures
        so single-token demo mode keeps working for any --token value.
        """
        index = _demo_index()
        parts = [seg for seg in path.split("/") if seg]

        def token_file(coin_id: str | None, fname: str) -> Path:
            if coin_id and coin_id in index["tokens"]:
                return FIXTURE_DIR / "tokens" / coin_id / fname
            return FIXTURE_DIR / fname

        fpath: Path | None = None
        if path == "/coins/markets":
            fpath = FIXTURE_DIR / "category_peers.json"
        elif path == "/onchain/pools/megafilter":
            fpath = FIXTURE_DIR / "megafilter_pools.json"
        elif path.startswith("/coins/solana/contract/"):
            mint = parts[-1]
            fpath = token_file(index["mints"].get(mint), "coin_by_contract.json")
        elif path.startswith("/onchain/networks/solana/tokens/"):
            mint = parts[4]
            coin_id = index["mints"].get(mint)
            tail = parts[5] if len(parts) > 5 else ""
            fname = {
                "info": "onchain_token_info.json",
                "top_traders": "top_traders.json",
                "top_holders": "top_holders.json",
            }.get(tail, "onchain_token.json")
            fpath = token_file(coin_id, fname)
            if not fpath.exists():  # e.g. wallet fixtures only exist per-token
                raise CoinGeckoError(f"No demo fixture recorded for {path}")
        elif path.startswith("/coins/"):
            coin_id = parts[1]
            fname = ("market_chart.json" if path.endswith("/market_chart")
                     else "coin_detail.json")
            fpath = token_file(coin_id, fname)
        if fpath is None or not fpath.exists():
            raise CoinGeckoError(f"No demo fixture recorded for {path}")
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

    # ------------------------------------------- Analyst-plan endpoints
    # The three endpoints below are Analyst plan and above — exactly what
    # the hackathon's complimentary Analyst access unlocks.
    def megafilter_pools(self, min_reserve_usd: float = 25_000,
                         min_volume_24h_usd: float = 25_000,
                         sort: str = "h24_volume_usd_desc",
                         page: int = 1) -> dict:
        """Screen Solana DEX pools by reserve depth / volume (discovery).

        Analyst+ only. `include=base_token,dex` embeds the subject token
        (with its CoinGecko coin id when listed) so candidates can go
        straight into the diligence pipeline.
        """
        return self.get("/onchain/pools/megafilter", {
            "networks": "solana",
            "include": "base_token,dex",
            "sort": sort,
            "reserve_in_usd_min": str(int(min_reserve_usd)),
            "h24_volume_usd_min": str(int(min_volume_24h_usd)),
            "page": str(page),
        })

    def top_traders(self, mint: str, traders: int = 10) -> dict:
        """Top wallets by realised PnL for a Solana token (Analyst+, beta)."""
        return self.get(
            f"/onchain/networks/solana/tokens/{mint}/top_traders",
            {"traders": str(traders), "sort": "realized_pnl_usd_desc"},
        )

    def top_holders(self, mint: str, holders: int = 10) -> dict:
        """Largest holder wallets for a Solana token (Analyst+, beta).

        Solana supports at most 40 holders; PnL details requested so the
        memo can tell dormant whales from profitable ones.
        """
        return self.get(
            f"/onchain/networks/solana/tokens/{mint}/top_holders",
            {"holders": str(min(holders, 40)), "include_pnl_details": "true"},
        )
