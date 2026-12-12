"""v1.19.0: Wallet balance tracker - manual balances only (coin + amount), valued at live fiat prices.

* No wallet addresses: a row is a coin symbol, an amount and an optional short note. A note that looks like a
  crypto address (or an xpub) is refused, so nothing that identifies a wallet is ever stored or shown.
* For personal tracking, not trading: Swarm Hub never connects to a wallet or an exchange.
* Prices come from the existing coin-price feed (nk_prices.PriceTracker, public CoinGecko data). The request always
  asks for the whole list of supported coins, so it doesn't reveal which coins are held (and never the amounts).
* Stored in the settings file (userdata/swarm_hub.json, key "wallet_balances"); ships as an empty list [].
"""
from __future__ import annotations

import math
import re
from typing import Any, Optional

MAX_ROWS = 100
MAX_AMOUNT = 1e15
NOTE_MAX = 40

# Coins the tracker can price (symbol, name, CoinGecko id). None = no price source (the row still counts its amount,
# its value shows as unavailable). Coins from the price feed's selectable list are added at run time.
WALLET_COINS: list[dict[str, Any]] = [
    {"symbol": "BTC", "name": "Bitcoin", "cg": "bitcoin"},
    {"symbol": "BCH", "name": "Bitcoin Cash", "cg": "bitcoin-cash"},
    {"symbol": "BSV", "name": "Bitcoin SV", "cg": "bitcoin-cash-sv"},
    {"symbol": "XEC", "name": "eCash", "cg": "ecash"},
    {"symbol": "ZEC", "name": "Zcash", "cg": "zcash"},
    {"symbol": "LTC", "name": "Litecoin", "cg": "litecoin"},
    {"symbol": "DOGE", "name": "Dogecoin", "cg": "dogecoin"},
    {"symbol": "ETH", "name": "Ethereum", "cg": "ethereum"},
    {"symbol": "ETC", "name": "Ethereum Classic", "cg": "ethereum-classic"},
    {"symbol": "SOL", "name": "Solana", "cg": "solana"},
    {"symbol": "KAS", "name": "Kaspa", "cg": "kaspa"},
    {"symbol": "XMR", "name": "Monero", "cg": "monero"},
    {"symbol": "DGB", "name": "DigiByte", "cg": "digibyte"},
    {"symbol": "RVN", "name": "Ravencoin", "cg": "ravencoin"},
    {"symbol": "ERG", "name": "Ergo", "cg": "ergo"},
    {"symbol": "ALPH", "name": "Alephium", "cg": "alephium"},
    {"symbol": "XRP", "name": "XRP", "cg": "ripple"},
    {"symbol": "ADA", "name": "Cardano", "cg": "cardano"},
    {"symbol": "BNB", "name": "BNB", "cg": "binancecoin"},
    {"symbol": "USDT", "name": "Tether", "cg": "tether"},
    {"symbol": "USDC", "name": "USD Coin", "cg": "usd-coin"},
    {"symbol": "GRLC", "name": "Garlicoin", "cg": "garlicoin"},
    {"symbol": "FIX", "name": "FixedCoin", "cg": "fixedcoin"},
    {"symbol": "CHTA", "name": "CheetahCoin", "cg": None},
    {"symbol": "WJK", "name": "WojakCoin", "cg": None},
]
WALLET_BY_SYMBOL = {c["symbol"]: c for c in WALLET_COINS}

_SYM = re.compile(r"^[A-Z0-9]{2,10}$")
# Address-like strings: base58 (legacy BTC / LTC / DOGE ...), bech32 / cashaddr, 0x hex, extended public keys,
# long base58 / hex blobs (Monero, Solana, Kaspa ...).
_ADDRESS_RX = re.compile(
    r"(?i)\b(?:bc1|tb1|ltc1|bitcoincash:|ecash:|kaspa:|zs1|t1|t3)[a-z0-9]{8,}|\b0x[0-9a-f]{16,}|\b[xyzt]pub[1-9A-HJ-NP-Za-km-z]{20,}"
    r"|\b[13LMDQ9][1-9A-HJ-NP-Za-km-z]{25,}|\b[1-9A-HJ-NP-Za-km-z]{32,}\b|\b[0-9a-f]{32,}\b")


def default_balances() -> list[dict[str, Any]]:
    return []


def looks_like_address(text: str) -> bool:
    return bool(_ADDRESS_RX.search(str(text or "")))


def _amount(v: Any) -> Optional[float]:
    try:
        f = float(str(v).replace(",", "").strip()) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f) or f < 0 or f > MAX_AMOUNT:
        return None
    return round(f, 12)


def normalize_balances(raw: Any) -> list[dict[str, Any]]:
    """Clean a list of rows. Bad rows are dropped; address-like notes are blanked. Never raises."""
    out: list[dict[str, Any]] = []
    for r in raw if isinstance(raw, list) else []:
        if not isinstance(r, dict):
            continue
        sym = str(r.get("symbol") or "").strip().upper()
        amt = _amount(r.get("amount"))
        if not _SYM.match(sym) or amt is None:
            continue
        note = re.sub(r"\s+", " ", str(r.get("note") or "")).strip()[:NOTE_MAX]
        if looks_like_address(note):
            note = ""
        out.append({"symbol": sym, "amount": amt, "note": note})
        if len(out) >= MAX_ROWS:
            break
    return out


def validate_balances(raw: Any) -> tuple[bool, str, list[dict[str, Any]]]:
    """Like normalize_balances, but tells the user what was wrong (used by the API)."""
    if not isinstance(raw, list):
        return False, "balances must be a list", []
    if len(raw) > MAX_ROWS:
        return False, f"at most {MAX_ROWS} rows", []
    for i, r in enumerate(raw, 1):
        if not isinstance(r, dict):
            return False, f"row {i}: not an object", []
        if any(k in r for k in ("address", "addr", "xpub", "wallet_address")):
            return False, f"row {i}: wallet addresses are not accepted; enter only the coin and the amount", []
        sym = str(r.get("symbol") or "").strip().upper()
        if not _SYM.match(sym):
            return False, f"row {i}: pick a coin", []
        if _amount(r.get("amount")) is None:
            return False, f"row {i}: the amount must be a number from 0 to {MAX_AMOUNT:.0e}", []
        if looks_like_address(str(r.get("note") or "")):
            return False, f"row {i}: the note looks like a wallet address; addresses are not stored", []
    return True, "", normalize_balances(raw)


def coin_choices(extra: Optional[list[dict[str, Any]]] = None) -> list[dict[str, Any]]:
    out = [dict(c) for c in WALLET_COINS]
    have = {c["symbol"] for c in out}
    for c in extra or []:
        s = str(c.get("symbol") or "").upper()
        if s and s not in have and _SYM.match(s):
            have.add(s)
            out.append({"symbol": s, "name": c.get("name") or s, "cg": c.get("cg")})
    return out


def valuation(balances: list[dict[str, Any]], prices: dict[str, Any], currency: str,
              btc_price: Optional[float] = None, choices: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """Value each row at the live price. prices = {SYMBOL: {"price": float, "change_24h": float}} in `currency`."""
    by_sym = {c["symbol"]: c for c in (choices or coin_choices())}
    rows, total, priced = [], 0.0, 0
    for r in normalize_balances(balances):
        p = (prices or {}).get(r["symbol"]) or {}
        price = p.get("price")
        if price is None and r["symbol"] == "BTC" and btc_price:
            price = btc_price
        value = r["amount"] * float(price) if price is not None else None
        if value is not None:
            total += value
            priced += 1
        c = by_sym.get(r["symbol"]) or {}
        rows.append({"symbol": r["symbol"], "name": c.get("name") or r["symbol"], "amount": r["amount"], "note": r["note"],
                     "price": price, "change_24h": p.get("change_24h"), "value": value,
                     "note_price": "" if price is not None else ("no price source" if r["symbol"] in by_sym and not c.get("cg") else "price not loaded yet")})
    coins = len({r["symbol"] for r in rows})
    return {"rows": rows, "total": round(total, 2), "currency": (currency or "USD").upper(), "coins": coins,
            "priced_rows": priced, "row_count": len(rows), "complete": priced == len(rows)}
