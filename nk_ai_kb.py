"""v1.18.1.3: small built-in beginner knowledge base for the AI helper.

Short, generic explanations (no personal data). Only the topics whose keywords match the question are sent to
the model, so the prompt stays small enough for little local (Ollama) models."""

from __future__ import annotations

import re

# id: (keywords, text). Keep each text short: a few plain sentences.
TOPICS: dict[str, tuple[tuple[str, ...], str]] = {
    "hashrate": (("hashrate", "hash rate", "th/s", "gh/s", "ph/s", "eh/s", "hashes", "speed", "unit"),
        "Hashrate = how many guesses (hashes) a miner tries per second. Units step by 1000: 1 TH/s = 1000 GH/s, "
        "1 PH/s = 1000 TH/s, 1 EH/s = 1000 PH/s. A Bitaxe does about 0.5-1.5 TH/s, an Antminer S19 about 90-140 TH/s; "
        "the whole Bitcoin network runs at several hundred EH/s. The 5-minute value jumps around; the 1 h / 24 h averages are steadier."),
    "shares": (("share", "difficulty", "diff", "accepted", "rejected", "stale"),
        "A share is a 'nearly good enough' hash the miner sends to the pool to prove it is working. Its difficulty says how rare "
        "it was: difficulty 1G (1 billion) means about 1 in 4.3 billion hashes is that good. Accepted shares count; "
        "rejected/stale ones arrived too late or were wrong (a few % is normal, more points at network or pool trouble)."),
    "best_share": (("best share", "best diff", "highest", "session best", "all-time", "all time"),
        "Best share = the highest difficulty any single hash reached. Session best counts since the later of the miner's last "
        "boot and its last pool switch; all-time is the record Swarm Hub has seen. A block needs a share at or above the "
        "network difficulty, so the best share shows how close you came."),
    "blocks": (("block", "found", "solve", "solved", "reward", "coinbase"),
        "A block is found when one hash meets the network difficulty. The finder's pool (or the solo miner) gets the block "
        "reward plus fees. Swarm Hub logs blocks from your machines and can check them on a block explorer or your own node."),
    "solo_pool": (("solo", "pool", "pplns", "fpps", "lottery"),
        "Pool mining: many miners share the work and the rewards, so you get small, regular payouts. Solo mining: you only get "
        "paid if your own machine finds a whole block - rare for home miners (a lottery ticket), but you keep the full reward. "
        "Solo pools like solo.ckpool run the node for you and pay the finder."),
    "odds": (("odds", "chance", "probability", "expected", "how long", "time to block", "luck"),
        "Odds of a block per day ≈ your hashrate ÷ network hashrate × 144 blocks per day. Expected time = 1 ÷ that. Example: "
        "1 TH/s against 600 EH/s is about 1 in 4 million per day, i.e. thousands of years on average - every hash has the "
        "same chance, so it could still happen any day. Luck has no memory."),
    "efficiency": (("w/th", "j/th", "efficien", "watts per", "joule"),
        "W/TH (same as J/TH) = power ÷ hashrate: lower is better. Bitaxe-class machines are around 15-25 J/TH, an S19 Pro "
        "about 29-34 J/TH, newer S21 models below 20. Lowering power usually improves J/TH but lowers hashrate."),
    "electricity": (("electric", "kwh", "cost", "bill", "tariff", "time-of-use", "tou", "price", "profit"),
        "Daily cost = watts × 24 ÷ 1000 × price per kWh. Example: 3000 W at 0.15/kWh ≈ 10.80 per day. Time-of-use windows in "
        "Swarm Hub lower the power target or frequency during expensive hours and restore it afterwards."),
    "temps": (("temp", "hot", "heat", "cool", "fan", "°c", "thermal", "overheat"),
        "Chips run hotter than boards. Typical: Bitaxe ASIC under ~65 °C is comfortable, 70+ °C is warm; Antminer chips "
        "about 60-75 °C are fine, above ~85 °C the miner throttles or protects itself. Better airflow, lower room temperature, "
        "clean filters or a lower power target bring temps down. Fans at 100 % mean the miner is at its cooling limit."),
    "nodes": (("node", "bitcoind", "bitcoin core", "fulcrum", "rpc", "sync"),
        "A node keeps its own copy of the blockchain and checks every block. Swarm Hub can read your node to confirm blocks "
        "and show sync status. A node that is still syncing or behind can't confirm new blocks yet."),
    "orphan": (("orphan", "stale block", "invalidat", "avalanche", "reorg"),
        "An orphaned (stale) block was valid but another block at the same height won the race, so it earns nothing. On eCash, "
        "Avalanche finalization can also reject (invalidate) a block the network didn't accept in time. Both happen; "
        "neither means your miner is broken."),
    "payouts": (("payout", "paid", "unpaid", "balance", "wallet", "address", "withdraw"),
        "Pools pay to the wallet address in your miner's username. Small balances wait until the pool's minimum payout. "
        "Solo pools pay only when you find a block. Check the address on the miner is one you control - Swarm Hub never "
        "shows full addresses to the AI."),
    "braiins": (("braiins", "power target", "dps", "dynamic power", "tuner", "autotun", "capping", "capped", "s19", "antminer"),
        "Braiins OS+ tunes each chip for a power target. Its Dynamic Power Scaling (DPS) lowers power when the hottest sensor "
        "reaches Braiins' Hot temperature and raises it again slowly once below its own target temperature (BOOST mode: "
        "about 5 °C below Hot). After a big target change the tuner may re-profile for several minutes. Swarm Hub nudges "
        "the target in small steps and shows on the card why Braiins holds a lower value."),
    "failover": (("failover", "backup pool", "fallback", "switch", "pool down", "primary"),
        "Miners keep a list of pools: if the first one stops answering they switch to the next (failover) and go back when it "
        "returns. Shares and best share 'since the pool switch' restart then. Frequent switching points at network or pool problems."),
    "errors": (("error", "offline", "not responding", "unreachable", "timeout", "refused", "reject", "fault", "problem", "warning"),
        "Common causes: 'offline / timeout' - the miner lost power or network, or its IP changed; 'refused' - wrong port or "
        "the API is turned off; high rejects - pool latency or wrong difficulty; hashboard/chain missing - a board failed or "
        "is loose; very low hashrate with high temps - cooling. Restarting the miner fixes many short glitches."),
}

MAX_TOPICS = 3


def select(question: str, max_topics: int = MAX_TOPICS) -> list[str]:
    """Topic ids whose keywords appear in the question, best matches first."""
    q = " " + re.sub(r"\s+", " ", str(question or "").lower()) + " "
    scored = []
    for tid, (kws, _t) in TOPICS.items():
        n = sum(1 for k in kws if re.search(r"(?<![a-z0-9])" + re.escape(k) + (r"s?(?![a-z])" if len(k) <= 4 else ""), q))
        if n:
            scored.append((-n, list(TOPICS).index(tid), tid))
    return [t for _a, _b, t in sorted(scored)[:max_topics]]


def notes_for(question: str, max_topics: int = MAX_TOPICS) -> str:
    ids = select(question, max_topics)
    if not ids:
        return ""
    return "Background notes (explain in your own plain words if useful):\n" + "\n".join(f"- {TOPICS[t][1]}" for t in ids)
