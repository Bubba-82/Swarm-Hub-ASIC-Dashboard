"""v1.18.1.8 dashboard additions: tracked coin prices in the network-stats bar (BTC by default) and the
"Coins to track" multi-select in Settings → Network Stats & Firmware Notices."""
from __future__ import annotations

NK11818_CSS = r"""
.nk-coinbar { display:flex; flex-wrap:wrap; gap:4px 14px; align-items:baseline; }
.nk-coin { white-space:nowrap; }
.nk-coin .nk-up { color: var(--ok, #3fb950); }
.nk-coin .nk-down { color: var(--bad, #f85149); }
.nk-coin .nk-tiny { opacity:.75; margin-left:3px; }
.nk-coinpick { display:grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap:2px 12px; margin:4px 0; }
.nk-coinpick .grp { grid-column: 1 / -1; font-weight:600; margin-top:6px; opacity:.85; }
"""

NK11818_SETTINGS_HTML = r"""        <h4 style="margin:10px 0 4px">Coins to track (prices)</h4>
        <div class="mini-note">Shown in the network-stats bar at the top: price, 24 h change and, if ticked, market cap, in the currency from Settings &rarr; Power Cost &amp; Profit. Default: BTC only. The list has the coins people mine on HeliosPool plus the ten highest-priced coins (by price per coin, filtered to leave out wrapped, bridged and staked tokens, stablecoins and thinly traded coins). Prices from CoinGecko, refreshed at most every 10 min; coins the source doesn't list show "unavailable".</div>
        <div id="nkCoinPick" class="nk-coinpick"><span class="nk-tiny">loading…</span></div>
        <div class="row"><label><input type="checkbox" id="nk_p_mcap"> Also show market cap</label></div>
        <div class="row-actions"><button class="add-btn" type="button" onclick="nk11818SaveCoins()">Save coins to track</button></div>
        <div id="nkCoinNote" class="mini-note"></div>
"""

NK11818_JS = r"""
// ---- v1.18.1.8: tracked coin prices ----
function nk11818Price(p, cur) {
  if (p === null || p === undefined) return "–";
  const d = p >= 1000 ? 0 : (p >= 1 ? 2 : 8);
  let s = Number(p).toLocaleString(undefined, {minimumFractionDigits: d >= 8 ? 2 : d, maximumFractionDigits: d});
  try { s = Number(p).toLocaleString(undefined, {style: "currency", currency: cur || "USD", minimumFractionDigits: d >= 8 ? 2 : d, maximumFractionDigits: d}); } catch (_) {}
  return s;
}
function nk11818Big(v) {
  if (v === null || v === undefined) return "";
  const a = Math.abs(v);
  if (a >= 1e12) return (v / 1e12).toFixed(2) + "T";
  if (a >= 1e9) return (v / 1e9).toFixed(2) + "B";
  if (a >= 1e6) return (v / 1e6).toFixed(1) + "M";
  if (a >= 1e3) return (v / 1e3).toFixed(0) + "K";
  return String(Math.round(v));
}
function nk11818CoinHtml(cp) {
  const rows = (cp && cp.tracked) || [];
  if (!rows.length) return "";
  const cur = cp.currency || "USD";
  return `<span class="nk-coinbar" data-nkf="price">` + rows.map(r => {
    if (r.price === null || r.price === undefined) return `<span class="nk-coin" title="${esc(r.name || r.symbol)}">${esc(r.symbol)} <span class="nk-tiny">${esc(r.note || "unavailable")}</span></span>`;
    const ch = r.change_24h;
    const chs = (ch === null || ch === undefined) ? "" : ` <span class="${ch >= 0 ? "nk-up" : "nk-down"}">${ch >= 0 ? "+" : ""}${Number(ch).toFixed(2)}%</span>`;
    const mc = (cp.show_market_cap && r.market_cap) ? ` <span class="nk-tiny">mcap ${nk11818Big(r.market_cap)}</span>` : "";
    return `<span class="nk-coin" title="${esc(r.name || r.symbol)}">${esc(r.symbol)} <b>${nk11818Price(r.price, cur)}</b>${chs}${mc}</span>`;
  }).join("") + `</span>`;
}
const NK11818 = {pickKey: ""};
function nk11818Render(data) {
  const nk = (data && data.nk) || {};
  const cp = nk.coin_prices || {};
  const bar = $("nkNetBar");
  if (bar && !bar.hidden) {
    const old = bar.querySelector(".nk-coinbar");
    if (old) old.remove();
    const rows = cp.tracked || [];
    const onlyBtc = rows.length === 1 && rows[0].symbol === "BTC";
    if (!onlyBtc && rows.length) {
      // replace the single "BTC price" span with the tracked coins
      for (const sp of Array.from(bar.children)) { if (/^\s*BTC\s/.test(sp.textContent || "") && sp.querySelector("b")) sp.remove(); }
      bar.insertAdjacentHTML("beforeend", nk11818CoinHtml(cp));
    }
  }
  const pick = $("nkCoinPick");
  if (pick && cp.choices) {
    const key = JSON.stringify([cp.choices.map(c => c.symbol), (nk.settings && nk.settings.prices) || {}]);
    if (key !== NK11818.pickKey && !pick.contains(document.activeElement)) {
      NK11818.pickKey = key;
      const sel = new Set(((nk.settings && nk.settings.prices && nk.settings.prices.tracked) || ["BTC"]).map(String));
      const box = c => `<label title="${esc(c.name)}"><input type="checkbox" class="nk-coin-cb" value="${esc(c.symbol)}"${sel.has(c.symbol) ? " checked" : ""}> ${esc(c.symbol)} <span class="nk-tiny">${esc(c.name)}${c.available === false ? " · unavailable" : ""}</span></label>`;
      const mined = cp.choices.filter(c => c.group === "mined"), top = cp.choices.filter(c => c.group === "top");
      const src = cp.top_source === "coingecko" ? "CoinGecko, now" : (cp.top_source === "cached" ? "last saved list" : "built-in list");
      pick.innerHTML = `<div class="grp">Mined coins</div>` + mined.map(box).join("") + `<div class="grp">Top ten by price (${esc(src)})</div>` + top.map(box).join("");
      const mc = $("nk_p_mcap"); if (mc) mc.checked = !!(nk.settings && nk.settings.prices && nk.settings.prices.show_market_cap);
    }
  }
}
function nk11818SaveCoins() {
  const syms = Array.from(document.querySelectorAll(".nk-coin-cb")).filter(c => c.checked).map(c => c.value);
  const mc = $("nk_p_mcap");
  nkSave({prices: {tracked: syms.length ? syms : ["BTC"], show_market_cap: !!(mc && mc.checked)}}, "nkCoinNote");
  NK11818.pickKey = "";
}
"""


def inject11818(html: str) -> str:
    def rep(old: str, new: str, count: int = 1) -> None:
        nonlocal html
        if old not in html:
            raise RuntimeError(f"v1.18.1.8 dashboard injection point missing: {old[:70]!r}")
        if count and html.count(old) != count:
            raise RuntimeError(f"v1.18.1.8 dashboard injection point found {html.count(old)} times, expected {count}: {old[:70]!r}")
        html = html.replace(old, new)

    rep("</style>", NK11818_CSS + "</style>")
    rep('        <div class="row-actions">\n          <button class="add-btn" type="button" onclick="nkSaveMisc()">Save</button>',
        NK11818_SETTINGS_HTML + '        <div class="row-actions">\n          <button class="add-btn" type="button" onclick="nkSaveMisc()">Save</button>')
    rep('  if (typeof nk11817Render === "function") nk11817Render(data);',
        '  if (typeof nk11817Render === "function") nk11817Render(data);\n  if (typeof nk11818Render === "function") nk11818Render(data);')
    rep("\nrefresh();\nsetInterval(refresh, 3000);\n</script>", NK11818_JS + "\nrefresh();\nsetInterval(refresh, 3000);\n</script>")
    return html
