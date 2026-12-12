"""v1.19.0 dashboard additions: Wallet balance tracker panel and the Discord support spot.

Injected on top of the v1.18.1.9 page (before the layout editor, which then treats the wallet like any other panel).
"""
from __future__ import annotations

DISCORD_ID = "bubba_82"  # the maintainer's Discord ID, shipped on purpose (support contact)

NK1190_CSS = r"""
.sh-sch{margin:8px 0 10px;padding:8px 10px;border:1px solid var(--border,#333);border-radius:8px;background:var(--bg-soft,rgba(255,255,255,.04))}
.sh-sch-bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.sh-sch-bar select{max-width:100%}
.sh-sch a.icon-btn{text-decoration:none;display:inline-block}
.sh-sch-viewer iframe{width:100%;height:68vh;min-height:360px;margin-top:8px;border:1px solid var(--border,#333);border-radius:6px;background:#fff}
.sh-sch-attr{margin-top:6px}
/* v1.19.0: support spot + wallet tracker */
.sh-support{display:inline-flex;align-items:center;gap:6px;padding:3px 10px;border-radius:999px;border:1px solid #5865f2;background:rgba(88,101,242,.16);color:var(--text);font-size:.78rem;font-weight:600;white-space:nowrap}
.sh-support b{color:#aab2ff}
.sh-support .icon-btn{font-size:.72rem;padding:1px 7px}
.sh-support-foot{display:block;margin:2px 0 14px;text-align:right;font-size:12px;color:var(--muted)}
.sh-support-foot b{color:var(--text)}
.sh-wallet .sh-wal-total{font-size:1.35rem;font-weight:700;font-variant-numeric:tabular-nums}
.sh-wallet table{width:100%;border-collapse:collapse;font-size:.85rem;margin-top:8px}
.sh-wallet th,.sh-wallet td{padding:5px 8px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums}
.sh-wallet th:first-child,.sh-wallet td:first-child{text-align:left}
.sh-wallet th{color:var(--muted);font-weight:600;font-size:.72rem;text-transform:uppercase;letter-spacing:.05em}
.sh-wal-up{color:var(--ok)} .sh-wal-down{color:var(--danger)}
.sh-wal-edit{display:grid;gap:6px;margin-top:8px}
.sh-wal-edit[hidden]{display:none}
.sh-wal-erow{display:grid;grid-template-columns:minmax(120px,1.2fr) minmax(100px,1fr) minmax(100px,1.2fr) auto;gap:6px;align-items:center}
.sh-wal-erow input,.sh-wal-erow select{min-width:0}
"""

NK1190_SUPPORT_HTML = (
    '<span class="sh-support" id="shSupport" title="Questions or problems? Message the developer on Discord">'
    '&#128172; Help &amp; support: Discord <b id="shDiscordId">' + DISCORD_ID + '</b>'
    '<button class="icon-btn nk-ro-ok" id="shDiscordCopy" type="button" onclick="shCopyDiscord()" aria-label="Copy the Discord ID">Copy</button>'
    '<span class="nk-copied" id="shDiscordCopied" role="status" aria-live="polite"></span></span>'
)

NK1190_WALLET_HTML = """  <section class="nk-panel sh-wallet" id="shWallet" aria-label="Wallet balance tracker">
    <div class="nk-panel-head"><h2>Wallet balances</h2><span class="nk-tiny" id="shWalNote">Enter only a coin and an amount (no addresses) to see what your holdings are worth at live prices. For personal tracking, not trading.</span>
      <button class="icon-btn" type="button" id="shWalEditBtn" onclick="shWalEdit(true)">Edit balances</button></div>
    <div class="sh-wal-total" id="shWalTotal">—</div><div class="nk-tiny" id="shWalSub"></div>
    <div id="shWalBody"></div>
    <form class="sh-wal-edit" id="shWalForm" hidden onsubmit="return shWalSave(event)">
      <div id="shWalRows"></div>
      <div><button class="icon-btn" type="button" onclick="shWalAddRow()">+ Add coin</button>
        <button class="add-btn" type="submit">Save</button> <button class="icon-btn" type="button" onclick="shWalEdit(false)">Cancel</button>
        <span class="mini-note" id="shWalMsg" role="status" aria-live="polite"></span></div>
    </form>
  </section>
"""

NK1190_JS = r"""
/* ================= Swarm Hub v1.19.0: support spot + wallet balance tracker ================= */
/* ---- open-source board schematics (Board test points tab) ---- */
const SHSCH = {open: {}, sel: {}};
function shSchLink(url, label, cls) { return /^https:\/\//.test(url || "") ? `<a${cls ? ` class="${cls}"` : ""} href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>` : ""; }
function shSchemHtml(b) {
  const sc = b.schematics || {items: [], note: ""};
  const items = (sc.items || []).filter(i => i.available);
  if (!items.length) {
    if (sc.note) return `<div class="nk-tiny sh-sch-note">${esc(sc.note)}</div>`;
    if ((sc.items || []).length) return `<div class="nk-tiny sh-sch-note">Schematic (not included in this install; online): ${(sc.items || []).map(i => shSchLink(i.source_url, i.title)).join(" · ")}</div>`;
    return "";
  }
  const id = b.board_id;
  const cur = items.find(i => i.id === SHSCH.sel[id]) || items[0];
  const open = !!SHSCH.open[id];
  const pick = items.length > 1 ? `<select aria-label="Schematic version" onchange="shSchPick('${esc(id)}', this.value)">${items.map(i => `<option value="${esc(i.id)}"${i.id === cur.id ? " selected" : ""}>${esc(i.title)}</option>`).join("")}</select>` : `<b>${esc(cur.title)}</b>`;
  const kb = Math.max(1, Math.round(cur.size / 1024));
  return `<div class="sh-sch" id="shSch"><div class="sh-sch-bar">${pick}`
    + `<button type="button" class="icon-btn" id="shSchToggle" aria-expanded="${open}" onclick="shSchToggle('${esc(id)}')">${open ? "Hide schematic" : "View schematic"}</button>`
    + `<a class="icon-btn" id="shSchNewTab" href="${esc(cur.url)}" target="_blank" rel="noopener">Open schematic in new tab</a>`
    + `<span class="nk-tiny">${cur.pages} pages · ${kb} KB · works offline</span></div>`
    + (open ? `<div class="sh-sch-viewer" data-sch="${esc(cur.id)}"><iframe title="${esc(cur.title)}" src="${esc(cur.url)}#view=FitH"></iframe>`
      + `<div class="nk-tiny">If the page above stays blank, your browser can't show PDFs inline: use <b>Open schematic in new tab</b>.</div></div>` : "")
    + `<div class="nk-tiny sh-sch-attr">${esc(cur.title)}: by ${esc(cur.author)}, from ${shSchLink(cur.source_url, cur.repo + " @ " + cur.commit)}. Licence: ${shSchLink(cur.license_url, cur.license)} (${esc(cur.license_name)}); the licence text and attributions are in the <code>schematics</code> folder. Bundled unchanged.${cur.note ? " " + esc(cur.note) : ""}</div></div>`;
}
function shSchToggle(id) { SHSCH.open[id] = !SHSCH.open[id]; nk110RenderModal(true); }
function shSchPick(id, sid) { SHSCH.sel[id] = sid; nk110RenderModal(true); }
(function () {
  // The Details window is rebuilt on every refresh; rebuilding would reload an open PDF every 3 seconds. The test point
  // tab has no live data, so leave it alone while a schematic is open (user actions pass keepFocus and still redraw).
  const orig = nk110RenderModal;
  nk110RenderModal = function (keepFocus) {
    const body = document.getElementById("nk110Body");
    if (!keepFocus && body && NK110.tab === "testpoints" && body.dataset.shSch === NK110.open && body.querySelector(".sh-sch-viewer iframe")) return;
    orig(keepFocus);
    if (body) body.dataset.shSch = NK110.tab === "testpoints" ? NK110.open : "";
  };
})();
function shCopyDiscord() {
  const id = (document.getElementById("shDiscordId") || {}).textContent || "bubba_82";
  const done = ok => { const e = $("shDiscordCopied"); if (e) { e.textContent = ok ? "Copied" : "Copy failed"; setTimeout(() => { e.textContent = ""; }, 1800); } };
  try { navigator.clipboard.writeText(id).then(() => done(true), () => done(false)); } catch (_) { done(false); }
}
const SHW = {editing: false, last: null};
function shFmtAmt(a) { const n = Number(a); if (!isFinite(n)) return "—"; return n.toLocaleString(undefined, {maximumFractionDigits: n >= 1000 ? 2 : 8}); }
function shFmtPrice(p) { if (p == null) return null; const n = Number(p); return n >= 1 ? n.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2}) : n.toPrecision(4); }
function shWalRender(data) {
  const el = $("shWallet"); if (!el) return;
  const w = (data && data.nk && data.nk.wallet) || null; if (!w) return;
  SHW.last = w;
  const cur = w.currency || "USD";
  if (w.remote_hidden) { $("shWalTotal").textContent = "—"; $("shWalSub").textContent = "Wallet balances are only shown on the computer running Swarm Hub."; $("shWalBody").innerHTML = ""; $("shWalEditBtn").hidden = true; return; }
  $("shWalEditBtn").hidden = false;
  $("shWalTotal").textContent = w.row_count ? nkMoney(w.total, cur) : "No balances yet";
  $("shWalSub").textContent = w.row_count ? `${w.coins} coin${w.coins === 1 ? "" : "s"} · ${w.row_count} row${w.row_count === 1 ? "" : "s"}${w.complete ? "" : " · some prices unavailable (not counted)"}${w.updated_ts ? " · prices " + nkWhen(w.updated_ts) : ""}` : "Press Edit balances to add a coin and the amount you hold.";
  const rows = (w.rows || []).map(r => {
    const ch = r.change_24h == null ? "" : `<span class="${r.change_24h >= 0 ? "sh-wal-up" : "sh-wal-down"}">${r.change_24h >= 0 ? "+" : ""}${Number(r.change_24h).toFixed(2)}%</span>`;
    return `<tr><td><b>${esc(r.symbol)}</b> <span class="nk-tiny">${esc(r.name)}${r.note ? " · " + esc(r.note) : ""}</span></td><td>${esc(shFmtAmt(r.amount))}</td>
      <td>${r.price == null ? `<span class="nk-tiny">${esc(r.note_price || "—")}</span>` : esc(shFmtPrice(r.price)) + " " + esc(cur)}</td><td>${ch || "—"}</td><td><b>${r.value == null ? "—" : esc(nkMoney(r.value, cur))}</b></td></tr>`;
  }).join("");
  $("shWalBody").innerHTML = rows ? `<table><thead><tr><th>Coin</th><th>Amount</th><th>Price</th><th>24 h</th><th>Value</th></tr></thead><tbody>${rows}</tbody></table>` : "";
}
function shWalOptions(sel) {
  const ch = (SHW.last && SHW.last.choices) || [{symbol: "BTC", name: "Bitcoin", priced: true}];
  return ch.map(c => `<option value="${esc(c.symbol)}" ${c.symbol === sel ? "selected" : ""}>${esc(c.symbol)} · ${esc(c.name)}${c.priced ? "" : " (no price)"}</option>`).join("");
}
function shWalRowHtml(r) {
  return `<div class="sh-wal-erow"><select aria-label="Coin">${shWalOptions(r.symbol || "BTC")}</select>
    <input type="text" inputmode="decimal" aria-label="Amount" placeholder="Amount" value="${r.amount != null ? esc(String(r.amount)) : ""}">
    <input type="text" aria-label="Note (optional, no addresses)" placeholder="Note (optional)" maxlength="40" value="${esc(r.note || "")}">
    <button class="icon-btn" type="button" aria-label="Delete this row" onclick="this.parentElement.remove()">Delete</button></div>`;
}
function shWalAddRow() { $("shWalRows").insertAdjacentHTML("beforeend", shWalRowHtml({})); }
function shWalEdit(on) {
  SHW.editing = !!on; $("shWalForm").hidden = !on; $("shWalMsg").textContent = "";
  if (on) { $("shWalRows").innerHTML = ((SHW.last && SHW.last.rows) || []).map(shWalRowHtml).join("") || shWalRowHtml({}); const f = $("shWalRows").querySelector("select"); if (f) f.focus(); }
}
async function shWalSave(ev) {
  ev.preventDefault();
  const balances = Array.from($("shWalRows").children).map(r => { const [s, a, n] = r.querySelectorAll("select, input"); return {symbol: s.value, amount: a.value.trim(), note: n.value.trim()}; }).filter(b => b.amount !== "");
  try {
    const r = await post("/api/nk/wallet", {balances});
    if (r && r.wallet && NK.last) NK.last.wallet = r.wallet;
    if (lastStatus && lastStatus.nk) lastStatus.nk.wallet = r.wallet;
    shWalEdit(false); shWalRender({nk: {wallet: r.wallet}});
  } catch (e) { $("shWalMsg").textContent = "Not saved: " + e.message; }
  return false;
}
"""


def inject1190(html: str) -> str:
    def rep(old: str, new: str, count: int = 1) -> None:
        nonlocal html
        if old not in html:
            raise RuntimeError(f"v1.19.0 dashboard injection point missing: {old[:70]!r}")
        if count and html.count(old) != count:
            raise RuntimeError(f"v1.19.0 dashboard injection point found {html.count(old)} times, expected {count}: {old[:70]!r}")
        html = html.replace(old, new)

    rep("</style>", NK1190_CSS + "</style>")
    rep('<span class="nk-copied" id="nkCopied" role="status" aria-live="polite">Copied</span></span>',
        '<span class="nk-copied" id="nkCopied" role="status" aria-live="polite">Copied</span></span> ' + NK1190_SUPPORT_HTML)
    rep('  <div class="nk-banners" id="nkBanners"></div>\n', NK1190_WALLET_HTML + '  <div class="nk-banners" id="nkBanners"></div>\n')
    rep('<span id="mhFooterVersion">', '<span id="mhFooterVersion">', 1)
    html = html.replace('</span></footer>', '</span></footer><div class="sh-support-foot" id="shSupportFoot">Questions or problems? Message <b>'
                        + DISCORD_ID + '</b> on Discord.</div>', 1)
    rep('  if (typeof nk11818Render === "function") nk11818Render(data);',
        '  if (typeof shWalRender === "function") shWalRender(data);\n  if (typeof nk11818Render === "function") nk11818Render(data);')
    rep("\nrefresh();\nsetInterval(refresh, 3000);\n</script>", NK1190_JS + "\nrefresh();\nsetInterval(refresh, 3000);\n</script>")
    return html
