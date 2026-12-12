"""v1.18.1.8: prices for several cryptocurrencies in the network-stats bar (public CoinGecko data, no API key).

* Selectable coins = the mined coins (BTC, BCH, XEC, ZEC, DGB and the other HeliosPool coins CHTA, GRLC, FIX, WJK,
  as far as the price source covers them) + the ten highest-PRICED coins (price per coin, not market cap).
* Ranking by unit price pulls in junk, so the ranking leaves out wrapped / bridged / staked / liquid-staking tokens,
  stablecoins, tokenized stocks / funds / commodities, and anything below MIN_VOLUME_USD (24 h volume) or
  MIN_MARKET_CAP_USD (market cap). Those constants are documented in the user guide.
* Default selection: BTC only - the bar shows what it showed before.
* Light request rate: at most one refresh every REFRESH_SEC (10 min), in a background thread; the last good data is
  kept in userdata/coin_prices_cache.json so a restart (or being offline) still shows the last prices.
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any, Callable, Optional

CG_MARKETS = "https://api.coingecko.com/api/v3/coins/markets"
REFRESH_SEC = 600            # 10 min between refreshes
RETRY_SEC = 120              # after a failed refresh
MIN_VOLUME_USD = 1_000_000   # 24 h trading volume floor for the "top ten by price" ranking
MIN_MARKET_CAP_USD = 100_000_000  # market-cap floor for the ranking
TOP_N = 10
PAGES = 2                    # 2 x 250 coins by market cap covers every coin above the market-cap floor

# Mined coins. cg = CoinGecko id (None = the price source doesn't list it -> shown as "unavailable").
# Add a new mined coin here (symbol, name, CoinGecko id) and it appears in the selectable list.
MINED_COINS: list[dict[str, Any]] = [
    {"symbol": "BTC", "name": "Bitcoin", "cg": "bitcoin"},
    {"symbol": "BCH", "name": "Bitcoin Cash", "cg": "bitcoin-cash"},
    {"symbol": "XEC", "name": "eCash", "cg": "ecash"},
    {"symbol": "ZEC", "name": "Zcash", "cg": "zcash"},
    {"symbol": "DGB", "name": "DigiByte", "cg": "digibyte"},
    {"symbol": "CHTA", "name": "CheetahCoin", "cg": None},
    {"symbol": "GRLC", "name": "Garlicoin", "cg": "garlicoin"},
    {"symbol": "FIX", "name": "FixedCoin", "cg": "fixedcoin"},
    {"symbol": "WJK", "name": "WojakCoin", "cg": None},
]
MINED_BY_SYMBOL = {c["symbol"]: c for c in MINED_COINS}

# Built-in fallback for the "top ten by price" when CoinGecko can't be reached and nothing is cached.
FALLBACK_TOP: list[dict[str, str]] = [
    {"symbol": "BTC", "name": "Bitcoin", "cg": "bitcoin"},
    {"symbol": "ETH", "name": "Ethereum", "cg": "ethereum"},
    {"symbol": "ZEC", "name": "Zcash", "cg": "zcash"},
    {"symbol": "BNB", "name": "BNB", "cg": "binancecoin"},
    {"symbol": "XMR", "name": "Monero", "cg": "monero"},
    {"symbol": "BCH", "name": "Bitcoin Cash", "cg": "bitcoin-cash"},
    {"symbol": "TAO", "name": "Bittensor", "cg": "bittensor"},
    {"symbol": "QNT", "name": "Quant", "cg": "quant-network"},
    {"symbol": "AAVE", "name": "Aave", "cg": "aave"},
    {"symbol": "OKB", "name": "OKB", "cg": "okb"},
]

# Tokens excluded from the "top ten by price" (by name / id / symbol).
_EXCLUDE_RX = re.compile(
    r"(?i)\bwrapped\b|bridged|\bstaked\b|staking|restaked|liquid[\s-]*stak|tokeni[sz]ed|\bxstock|\bbstocks?\b|ondo\b|"
    r"\betf\b|\bfund\b|\bstock\b|\bgold\b|\bsilver\b|stablecoin|\busd\b|\beur\b|tether|usd coin|treasury|heloc")
_EXCLUDE_IDS = {"wrapped-bitcoin", "coinbase-wrapped-btc", "staked-ether", "wrapped-steth", "coinbase-wrapped-staked-eth",
                "rocket-pool-eth", "binance-peg-weth", "tether", "usd-coin", "dai", "ethena-usde", "usds", "first-digital-usd",
                "paypal-usd", "tether-gold", "pax-gold", "figure-heloc", "blackrock-usd-institutional-digital-liquidity-fund"}
_PEGGED_BAND = (0.90, 1.10)  # a coin priced within 10 % of 1 unit of the fiat is treated as a stablecoin


def default_settings() -> dict[str, Any]:
    return {"tracked": ["BTC"], "show_market_cap": False}


def normalize_settings(raw: Any) -> dict[str, Any]:
    d = default_settings()
    if not isinstance(raw, dict):
        return d
    t = raw.get("tracked")
    if isinstance(t, list):
        out = []
        for x in t:
            sym = str(x or "").strip().upper()
            if re.fullmatch(r"[A-Z0-9]{2,12}", sym) and sym not in out:
                out.append(sym)
        d["tracked"] = out[:30] or ["BTC"]  # never an empty price area
    d["show_market_cap"] = bool(raw.get("show_market_cap", False))
    return d


def _num(v: Any) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x else None


def is_excluded(row: dict[str, Any], usd_price: Optional[float] = None) -> bool:
    cid = str(row.get("id") or "").lower()
    if cid in _EXCLUDE_IDS:
        return True
    blob = f"{row.get('name') or ''} {cid.replace('-', ' ')}"
    if _EXCLUDE_RX.search(blob):
        return True
    p = usd_price if usd_price is not None else _num(row.get("current_price"))
    if p is not None and _PEGGED_BAND[0] <= p <= _PEGGED_BAND[1] and "usd" in (str(row.get("symbol") or "").lower() + blob.lower()):
        return True
    return False


def rank_top_by_price(rows_usd: list[dict[str, Any]], n: int = TOP_N) -> list[dict[str, Any]]:
    """The n highest-priced coins from CoinGecko /coins/markets rows (USD), after the junk filters."""
    out = []
    for r in rows_usd or []:
        if not isinstance(r, dict):
            continue
        p = _num(r.get("current_price"))
        vol = _num(r.get("total_volume")) or 0.0
        mc = _num(r.get("market_cap")) or 0.0
        if p is None or p <= 0 or vol < MIN_VOLUME_USD or mc < MIN_MARKET_CAP_USD or is_excluded(r, p):
            continue
        out.append({"symbol": str(r.get("symbol") or "").upper(), "name": str(r.get("name") or ""), "cg": str(r.get("id") or ""),
                    "price_usd": p})
    out.sort(key=lambda x: -x["price_usd"])
    seen, res = set(), []
    for x in out:
        if x["cg"] in seen:
            continue
        seen.add(x["cg"])
        res.append(x)
    return res[:n]


def selectable(top: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mined coins first, then the top-by-price coins that aren't already mined."""
    out = [dict(c, group="mined", available=bool(c.get("cg"))) for c in MINED_COINS]
    have = {c["symbol"] for c in out}
    for t in top:
        if t["symbol"] in have:
            continue
        have.add(t["symbol"])
        out.append({"symbol": t["symbol"], "name": t["name"], "cg": t["cg"], "group": "top", "available": True})
    return out


class PriceTracker:
    def __init__(self, fetch: Callable[[str, float], bytes], cache_path: Optional[Path] = None, clock: Callable[[], float] = time.time):
        self.fetch = fetch
        self.cache_path = Path(cache_path) if cache_path else None
        self.clock = clock
        self._lock = threading.Lock()
        self.busy = False
        self.last_try = 0.0
        self.data: dict[str, Any] = {"top": [], "top_source": "built-in", "prices": {}, "currency": "", "updated_ts": None, "error": ""}
        # v1.19.0: coins the wallet balance tracker needs priced (the whole supported list, not only the held ones)
        self.extra_coins: list[dict[str, Any]] = []
        self.want_extra = False
        if self.cache_path and self.cache_path.exists():
            try:
                raw = json.loads(self.cache_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self.data.update({k: raw[k] for k in ("top", "top_source", "prices", "currency", "updated_ts") if k in raw})
                    if self.data.get("top") and self.data.get("top_source") == "coingecko":
                        self.data["top_source"] = "cached"
            except (OSError, ValueError):
                pass

    # -- fetching -------------------------------------------------------------
    def _get(self, params: dict[str, Any]) -> Any:
        url = CG_MARKETS + "?" + urllib.parse.urlencode(params)
        return json.loads(self.fetch(url, 10.0).decode("utf-8"))

    def due(self, now: float, tracked: list[str]) -> bool:
        if not [t for t in tracked if t != "BTC"] and not self.want_extra:
            return False  # BTC only: the existing BTC price is used, no extra request
        age = now - float(self.data.get("updated_ts") or 0)
        if self.data.get("error") and now - self.last_try < RETRY_SEC:
            return False
        return age >= REFRESH_SEC or not self.data.get("updated_ts")

    def refresh(self, currency: str, tracked: list[str]) -> None:
        cur = (currency or "USD").upper()
        self.last_try = self.clock()
        err = ""
        top: list[dict[str, Any]] = []
        rows_usd: list[dict[str, Any]] = []
        try:
            for page in range(1, PAGES + 1):
                d = self._get({"vs_currency": "usd", "order": "market_cap_desc", "per_page": 250, "page": page})
                if not isinstance(d, list):
                    raise ValueError("unexpected response")
                rows_usd += [r for r in d if isinstance(r, dict)]
                if d and min((_num(r.get("market_cap")) or 0) for r in d if isinstance(r, dict)) < MIN_MARKET_CAP_USD:
                    break
            top = rank_top_by_price(rows_usd)
        except Exception as exc:  # noqa: BLE001
            err = f"price list unavailable ({exc.__class__.__name__})"
        # prices in the user's currency for the selectable coins (mined + top)
        choices = selectable(top or self.data.get("top") or FALLBACK_TOP)
        have = {c["symbol"] for c in choices}
        choices += [dict(c) for c in self.extra_coins if c.get("cg") and c["symbol"] not in have]
        ids = sorted({c["cg"] for c in choices if c.get("cg")})
        prices: dict[str, Any] = {}
        try:
            d = self._get({"vs_currency": cur.lower(), "ids": ",".join(ids), "price_change_percentage": "24h"})
            by_id = {str(r.get("id")): r for r in d if isinstance(r, dict)} if isinstance(d, list) else {}
            for c in choices:
                r = by_id.get(c.get("cg") or "")
                if not r:
                    continue
                prices[c["symbol"]] = {"price": _num(r.get("current_price")),
                                       "change_24h": _num(r.get("price_change_percentage_24h_in_currency")
                                                         if r.get("price_change_percentage_24h_in_currency") is not None
                                                         else r.get("price_change_percentage_24h")),
                                       "market_cap": _num(r.get("market_cap")), "name": c["name"]}
        except Exception as exc:  # noqa: BLE001
            err = err or f"prices unavailable ({exc.__class__.__name__})"
        with self._lock:
            if top:
                self.data["top"], self.data["top_source"] = top, "coingecko"
            elif not self.data.get("top"):
                self.data["top"], self.data["top_source"] = [dict(t) for t in FALLBACK_TOP], "built-in"
            if prices:
                self.data["prices"] = prices
                self.data["currency"] = cur
                self.data["updated_ts"] = self.clock()
            self.data["error"] = err
            snap = dict(self.data)
        if self.cache_path and prices:
            try:
                self.cache_path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.cache_path.with_name(self.cache_path.name + ".tmp")
                tmp.write_text(json.dumps(snap), encoding="utf-8")
                tmp.replace(self.cache_path)
            except OSError:
                pass

    def refresh_async(self, currency: str, tracked: list[str]) -> None:
        if self.busy:
            return
        self.busy = True

        def run() -> None:
            try:
                self.refresh(currency, tracked)
            finally:
                self.busy = False
        threading.Thread(target=run, name="mh-coin-prices", daemon=True).start()

    # -- output -----------------------------------------------------------------
    def payload(self, settings: dict[str, Any], currency: str, btc_price: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        s = normalize_settings(settings)
        with self._lock:
            d = json.loads(json.dumps(self.data))
        top = d.get("top") or [dict(t) for t in FALLBACK_TOP]
        choices = selectable(top)
        by_sym = {c["symbol"]: c for c in choices}
        cur = (currency or "USD").upper()
        rows = []
        for sym in s["tracked"]:
            c = by_sym.get(sym) or {"symbol": sym, "name": sym, "cg": None, "group": "other"}
            p = (d.get("prices") or {}).get(sym) if d.get("currency") == cur else None
            row = {"symbol": sym, "name": c.get("name") or sym, "group": c.get("group", "other"),
                   "price": (p or {}).get("price"), "change_24h": (p or {}).get("change_24h"), "market_cap": (p or {}).get("market_cap"),
                   "available": bool(c.get("cg"))}
            if sym == "BTC" and row["price"] is None and btc_price and btc_price.get("price") and str(btc_price.get("currency") or "USD").upper() == cur:
                row["price"] = btc_price.get("price")  # the existing BTC price (mempool.space / Coinbase)
                row["source"] = btc_price.get("source")
            if not row["available"]:
                row["note"] = "no price source"
            elif row["price"] is None:
                row["note"] = "price not loaded yet" if not d.get("error") else "price unavailable"
            rows.append(row)
        return {"tracked": rows, "choices": choices, "top_source": d.get("top_source") or "built-in", "currency": cur,
                "updated_ts": d.get("updated_ts"), "error": d.get("error", ""), "show_market_cap": s["show_market_cap"],
                "filters": {"min_volume_usd": MIN_VOLUME_USD, "min_market_cap_usd": MIN_MARKET_CAP_USD}}

    def ai_lines(self, settings: dict[str, Any], currency: str, btc_price: Optional[dict[str, Any]] = None) -> list[str]:
        p = self.payload(settings, currency, btc_price)
        rows = p["tracked"]
        if len(rows) <= 1 and (not rows or rows[0]["symbol"] == "BTC"):
            return []
        out = [f"Coin prices ({p['currency']}, CoinGecko):"]
        for r in rows:
            if r["price"] is None:
                out.append(f"- {r['symbol']} ({r['name']}): {r.get('note') or 'unavailable'}")
                continue
            s = f"- {r['symbol']} ({r['name']}): {fmt_price(r['price'])} {p['currency']}"
            if r["change_24h"] is not None:
                s += f", 24 h {r['change_24h']:+.2f}%"
            out.append(s)
        return out


def fmt_price(p: Optional[float]) -> str:
    if p is None:
        return "–"
    if p >= 1000:
        return f"{p:,.0f}"
    if p >= 1:
        return f"{p:,.2f}"
    return f"{p:.8f}".rstrip("0").rstrip(".")
