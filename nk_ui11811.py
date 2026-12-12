"""Swarm Hub v1.18.1.1 (test build) dashboard additions: pool user stats.

* A "Pool user stats" section: one card per pool account (pool + shortened address) with the pool's hashrate
  (5 min / 1 h / 1 day where it has them), workers, best share, shares, unpaid balance, last payout, blocks found
  and a worker list; when a check fails the last good values stay, with their age.
* Machine cards: "Pool sees 410 GH/s · 1 h · −3 % vs miner".
* Settings > Pool user stats: on/off (off by default), interval, the pools found on the machines, and
  "Other pool (paste a stats link)" with Test (format detection / field mapping) and Save."""

from __future__ import annotations

NK11811_PANEL_HTML = r"""
  <section class="nk-panel" id="nkUserStats" hidden>
    <div class="nk-panel-head"><h2>Pool user stats</h2><span class="nk-tiny" id="nkUsNote">What your pools see from your addresses, fetched by Swarm Hub on this computer.</span>
      <button class="icon-btn" type="button" onclick="nk11811Refresh()" style="margin-left:auto">Check now</button></div>
    <div class="nk-us-grid" id="nkUsBody"></div>
    <div class="mini-note" id="nkUsMissing"></div>
  </section>
"""

NK11811_SETTINGS_HTML = r"""
      <div class="settings-box nk-set" id="nkSetUserStats">
        <h3>Pool user stats</h3>
        <div class="mini-note">Optional: show what your mining pool sees from your machines: the pool's hashrate for your address, workers, best share, unpaid balance, payouts and blocks. Swarm Hub reads each machine's pool and address and asks the pool's public stats page, from this computer, every few minutes (machines on the same address share one request). Works without any setup for HeliosPool, solo.ckpool.org, solo.cat, OCEAN, solopool.org and Public Pool; for other pools paste their stats link below. Your address is only sent to the pool it already mines on and is shown shortened. Off by default.</div>
        <div class="nk-row">
          <label class="field-check"><input type="checkbox" id="nk_us_enabled"><span>Show pool user stats</span></label>
          <label class="field-check"><input type="checkbox" id="nk_us_cards" checked><span>"Pool sees" line on machine cards</span></label>
        </div>
        <div class="pool-grid">
          <div class="field"><label>Check every (seconds, at least 60)</label><input id="nk_us_interval" type="number" min="60" max="3600" placeholder="300"></div>
        </div>
        <div class="row-actions"><button class="add-btn" type="button" onclick="nk11811SaveSettings()">Save</button><button class="icon-btn" type="button" onclick="nk11811Refresh()">Check now</button><button class="icon-btn" type="button" onclick="nk11812CheckPools()" title="Opens each pool's stats server over HTTPS without your address and shows what happens">Test pool connections</button></div>
        <div class="mini-note" id="nkUsSetNote"></div>
        <div class="nk-us-test" id="nkUsCheckOut"></div>
        <h4 style="margin:10px 0 4px">Pools on your machines</h4>
        <div id="nkUsDetected" class="mini-note">Turn it on to see which pools were found.</div>
        <h4 style="margin:10px 0 4px">Other pool (paste a stats link)</h4>
        <div class="mini-note">For a pool Swarm Hub doesn't know: open your stats page on the pool's website and look for its API / JSON link (often under "API"). Use <code>{address}</code> where your address goes (and <code>{worker}</code> for a worker name), e.g. <code>https://pool.example.com/api/accounts/{address}</code>, and enter the pool's stratum host as set on your miners. Test shows what Swarm Hub found; for a plain JSON page you can correct the field mapping (one <code>field = path</code> per line).</div>
        <div id="nkUsCustomList" class="nk-pool-list"></div>
        <form id="nkUsForm" onsubmit="return nk11811Save(event)" autocomplete="off">
          <input type="hidden" id="nk_us_id">
          <div class="pool-grid">
            <div class="field"><label>Name</label><input id="nk_us_name" type="text" maxlength="60" placeholder="e.g. My pool"></div>
            <div class="field"><label>Stratum host (as on the miners)</label><input id="nk_us_host" type="text" maxlength="200" placeholder="pool.example.com or *.example.com"></div>
            <div class="field" style="grid-column:1/-1"><label>Stats link</label><input id="nk_us_url" type="text" maxlength="500" placeholder="https://pool.example.com/api/accounts/{address}"></div>
            <div class="field"><label>Format</label><select id="nk_us_format"></select></div>
            <div class="field"><label>Test with address (optional)</label><input id="nk_us_test_addr" type="text" maxlength="120" placeholder="blank = a matching machine's address"></div>
            <div class="field" style="grid-column:1/-1"><label>Field mapping (plain JSON only; filled in by Test)</label><textarea id="nk_us_mapping" rows="4" maxlength="3000" placeholder="hashrate_1h = data.hashrate1h&#10;workers = data.workers&#10;hashrate_unit = GH/s"></textarea></div>
          </div>
          <label class="field-check"><input type="checkbox" id="nk_us_on" checked><span>Enabled</span></label>
          <div class="row-actions"><button class="icon-btn" type="button" onclick="nk11811Test()">Test</button><button class="add-btn" type="submit" id="nk_us_submit">Add pool</button><button class="icon-btn" type="button" onclick="nk11811ClearForm()">Clear</button></div>
          <div class="mini-note" id="nkUsCustomNote"></div>
          <div class="nk-us-test" id="nkUsTestOut"></div>
        </form>
      </div>
"""

NK11811_CSS = r"""
.nk-us-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(430px,100%),1fr));gap:8px}
.nk-us{border:1px solid var(--border,#333);border-radius:8px;padding:8px 10px}
.nk-us.ok{border-color:#2e7d32}.nk-us.warn{border-color:#f9a825}.nk-us.bad{border-color:#c62828}
.nk-us h4{margin:0 0 2px;font-size:.9rem;display:flex;justify-content:space-between;gap:6px;flex-wrap:wrap}
.nk-us h4 small{font-weight:400;color:var(--muted);font-size:.72rem}
.nk-us .nk-us-sub{font-size:.72rem;color:var(--muted);margin-bottom:4px}
.nk-us .nk-us-kv{font-size:.77rem;display:grid;grid-template-columns:auto 1fr;gap:1px 8px}
.nk-us .nk-us-kv span:nth-child(odd){color:var(--muted)}
.nk-us .nk-us-warn{font-size:.73rem;color:#f9a825;margin-top:4px}
.nk-us .nk-us-note{font-size:.7rem;color:var(--muted);margin-top:3px}
.nk-us details{font-size:.74rem;margin-top:4px}
.nk-us .nk-ws-off{background:none;border:0;color:var(--muted);font:inherit;font-size:.7rem;text-decoration:underline;cursor:pointer;padding:0 0 2px}
.nk-us table{width:100%;border-collapse:collapse;font-size:.72rem}
.nk-us td{padding:1px 4px 1px 0}.nk-us td.r{text-align:right;white-space:nowrap}.nk-us tr.off{color:var(--muted)}
.nk-us-test{font-size:.74rem;white-space:pre-wrap;margin-top:4px}
.nk-us-pos{color:#66bb6a}.nk-us-neg{color:#ef9a9a}
"""

NK11811_JS = r"""
/* ================= Swarm Hub v1.18.1.1: pool user stats ================= */
const NK11811 = {custom: [], formats: {}, loaded: false, settingsFilled: false, open: {}, showOff: {}};
// v1.18.1.3: the workers list stays open across refreshes once clicked (a second click closes it);
// inactive workers are hidden behind a small "show N inactive" toggle.
function nk11813WsToggle(ev, el) {
  ev.preventDefault();
  const k = el.dataset.k; NK11811.open[k] = !NK11811.open[k];
  const det = el.closest("details"); if (det) det.open = !!NK11811.open[k];
}
function nk11813WsOff(ev, el) {
  ev.preventDefault(); ev.stopPropagation();
  const k = el.dataset.k; NK11811.showOff[k] = !NK11811.showOff[k];
  if (typeof lastStatus !== "undefined" && lastStatus) nk11811Render(lastStatus);
}
function nk11811Hs(v) { if (v == null || !isFinite(v)) return "–"; const u = [["EH/s",1e18],["PH/s",1e15],["TH/s",1e12],["GH/s",1e9],["MH/s",1e6],["kH/s",1e3]];
  for (const [s, m] of u) if (Math.abs(v) >= m) return (v / m).toFixed(2) + " " + s; return Math.round(v) + " H/s"; }
function nk11811Num(v) { if (v == null || !isFinite(v)) return null; const a = Math.abs(v); return a >= 1e12 ? (v/1e12).toFixed(2)+"T" : a >= 1e9 ? (v/1e9).toFixed(2)+"G" : a >= 1e6 ? (v/1e6).toFixed(2)+"M" : a >= 1e3 ? (v/1e3).toFixed(1)+"K" : String(Math.round(v * 100) / 100); }
function nk11811Ago(sec) { if (sec == null || !isFinite(sec)) return ""; const s = Math.max(0, sec); return s < 90 ? Math.round(s) + " s ago" : s < 5400 ? Math.round(s / 60) + " min ago" : s < 172800 ? Math.round(s / 3600) + " h ago" : Math.round(s / 86400) + " d ago"; }
function nk11811AgoTs(ts) { return ts ? nk11811Ago(Date.now() / 1000 - ts) : ""; }
function nk11811Coin(v, unit) { if (v == null || !isFinite(v)) return null; const t = Math.abs(v) >= 1000 ? v.toFixed(2) : v.toFixed(8).replace(/0+$/, "").replace(/\.$/, ""); return t + (unit ? " " + unit : ""); }
function nk11811Kv(rows) { return `<div class="nk-us-kv">${rows.filter(r => r[1] !== undefined && r[1] !== null && r[1] !== "").map(r => `<span>${esc(r[0])}</span><span${r[2] ? ` class="${esc(r[2])}"` : ""}>${esc(r[1])}</span>`).join("")}</div>`; }
function nk11811Card(a) {
  const st = a.stats, age = a.age_sec;
  const cls = st ? (a.ok === false ? "warn" : "ok") : (a.ok === false ? "bad" : "");
  const head = `<h4><span>${esc(a.pool)} <small>· ${esc(a.address)}</small></span><small>${st ? "updated " + esc(nk11811Ago(age)) : (a.pending ? "waiting for the first check…" : "")}</small></h4>
    <div class="nk-us-sub">${esc((a.devices || []).length)} machine${(a.devices || []).length === 1 ? "" : "s"}: ${esc((a.devices || []).join(", "))}</div>`;
  const when = a.ok === false ? ` (${a.fails > 1 ? a.fails + " tries, " : ""}last ${esc(nk11811Ago(a.tried_ago_sec))}${a.next_try_sec != null ? ", next in " + esc(nk11811Ago(a.next_try_sec).replace(" ago", "")) : ""})` : "";
  if (!st) return `<div class="nk-us ${cls}">${head}${a.ok === false ? `<div class="nk-us-warn">⚠ Couldn't read the pool: ${esc(a.error || "no answer")}${when}</div>${typeof nk11812UsHint === "function" ? nk11812UsHint(a) : ""}` : ""}</div>`;
  const hr = (st.hashrates || []).map(x => `${x[0]} ${nk11811Hs(x[1])}`).join(" · ");
  const wk = st.workers_online != null ? `${st.workers_online} online${st.workers_total != null && st.workers_total !== st.workers_online ? " (of " + st.workers_total + ")" : ""}` : (st.workers_total != null ? String(st.workers_total) : null);
  const best = (st.best_session != null || st.best_ever != null) ? `${nk11811Num(st.best_session) ?? "–"} this session / ${nk11811Num(st.best_ever) ?? "–"} ever` : null;
  const lp = st.last_payout ? `${st.last_payout.amount != null ? nk11811Coin(st.last_payout.amount, st.unit) + " · " : ""}${nk11811AgoTs(st.last_payout.ts)}` : null;
  const blk = st.blocks_found != null ? `${st.blocks_found}${st.last_block_ts ? " (last " + nk11811AgoTs(st.last_block_ts) + ")" : ""}` : null;
  const rows = [["Hashrate", hr || null], ["Workers", wk], ["Best share", best, "mh-best"], [st.shares_label || "Shares", nk11811Num(st.shares)],
    ["Unpaid", nk11811Coin(st.unpaid, st.unit)], ["Est. next block", nk11811Coin(st.est_next_block, st.unit)], ["Paid in total", nk11811Coin(st.paid_total, st.unit)],
    ["Last payout", lp], ["Blocks found", blk], ["Last share", nk11811AgoTs(st.last_share_ts) || null]];
  let list = "";
  const ws = st.workers || [];
  const wkey = `${a.pool || ""}|${a.address || ""}`;
  const off = ws.filter(w => w.online === false), showOff = !!NK11811.showOff[wkey];
  const shown = showOff ? ws : ws.filter(w => w.online !== false);
  const offBtn = off.length ? `<button type="button" class="nk-ws-off" data-k="${esc(wkey)}" onclick="nk11813WsOff(event, this)">${showOff ? "hide inactive" : "show " + off.length + " inactive"}</button>` : "";
  if (ws.length) list = `<details class="nk-ws"${NK11811.open[wkey] ? " open" : ""}><summary data-k="${esc(wkey)}" onclick="nk11813WsToggle(event, this)">${ws.length - off.length} active worker${ws.length - off.length === 1 ? "" : "s"}${off.length ? " · " + off.length + " inactive" : ""}</summary>${offBtn}<table>${shown.map(w => `<tr class="${w.online ? "" : "off"}"><td>${esc(w.name)}</td><td class="r">${esc(nk11811Hs(w.hashrate))}</td><td class="r">${esc(w.hashrate_cmp != null && w.hashrate_cmp !== w.hashrate ? nk11811Hs(w.hashrate_cmp) + " (" + (st.hashrate_cmp_label || "avg") + ")" : "")}</td><td class="r">${esc(nk11811AgoTs(w.last_share_ts))}</td></tr>`).join("")}</table></details>`;
  const warn = a.ok === false ? `<div class="nk-us-warn">⚠ Couldn't update: ${esc(a.error || "no answer")}${when} · showing values from ${esc(nk11811Ago(age))}</div>` : "";
  return `<div class="nk-us ${cls}">${head}${nk11811Kv(rows)}${list}${warn}${st.note ? `<div class="nk-us-note">${esc(st.note)}</div>` : ""}</div>`;
}
function nk11811Missing(u) {
  if (!u || !u.length) return "";
  return "No automatic stats for: " + u.map(x => `${esc(x.host)}${x.port ? ":" + esc(x.port) : ""} (${esc(x.devices.join(", "))})`).join("; ") + ". Add it under Settings → Pool user stats → Other pool.";
}
function nk11811Tile(d) {
  const nk = lastStatus && lastStatus.nk; const us = nk && nk.userstats;
  if (!us || !us.enabled || !us.show_on_cards) return "";
  const p = (us.devices || {})[d.name]; if (!p) return "";
  if (p.pending) return `<div class="metric"><label>Pool sees${p.pool ? " (" + esc(p.pool) + ")" : ""}</label><div class="val" style="font-size:.9rem">…</div><div class="chips">waiting for the pool</div></div>`;
  if (!p.matched) return `<div class="metric"><label>Pool sees (${esc(p.pool)})</label><div class="val" style="font-size:.9rem">–</div><div class="chips">${p.worker ? "worker \"" + esc(p.worker) + "\" not listed by the pool" : "pool lists several workers; set a worker name on this miner"}</div></div>`;
  const dp = p.diff_pct; const dcls = dp == null ? "" : (dp <= -20 ? "nk-us-neg" : (dp >= -10 ? "nk-us-pos" : ""));
  const dtxt = dp == null ? "" : ` · <span class="${dcls}">${dp > 0 ? "+" : (dp < 0 ? "−" : "±")}${esc(Math.abs(dp).toFixed(0))} % vs miner</span>`;
  return `<div class="metric" title="${esc(p.how === "worker" ? "The pool's figure for this worker" : "The pool's figure for the whole address (this is the only machine on it)")}"><label>Pool sees (${esc(p.pool)})</label><div class="val" style="font-size:.95rem">${esc(nk11811Hs(p.hashrate_hs))}</div><div class="chips">${esc(p.window || "")}${dtxt}${p.age_sec != null ? " · " + esc(nk11811Ago(p.age_sec)) : ""}${p.ok === false ? " · ⚠ old" : ""}</div></div>`;
}
function nk11811Detected(us) {
  const el = $("nkUsDetected"); if (!el || !us) return;
  if (!us.enabled) { el.textContent = "Turn it on to see which pools were found."; return; }
  const rows = (us.accounts || []).map(a => `<div>${a.ok === false ? "⚠" : "✓"} ${esc(a.pool)} · ${esc(a.address)} — ${esc((a.devices || []).join(", "))}${a.ok === false ? " · " + esc(a.error) : (a.pending ? " · waiting for the first check" : (a.ok ? " · OK " + esc(nk11811Ago(a.age_sec)) : ""))}</div>`);
  for (const u of us.unsupported || []) rows.push(`<div>✗ ${esc(u.host)}${u.port ? ":" + esc(u.port) : ""} — ${esc(u.devices.join(", "))}: no automatic stats (add it as Other pool)</div>`);
  el.innerHTML = rows.join("") || "No machine has reported its pool yet.";
}
function nk11811Render(data) {
  if (!NK11811.loaded) nk11811Load();
  const nk = data && data.nk; if (!nk) return;
  if (nk.settings) nk11811FillSettings(nk.settings.userstats);
  const us = nk.userstats, panel = $("nkUserStats"), body = $("nkUsBody");
  nk11811Detected(us);
  if (!panel || !body) return;
  const show = !!(us && us.enabled && ((us.accounts || []).length || (us.unsupported || []).length));
  panel.hidden = !show;
  if (!show) return;
  body.innerHTML = (us.accounts || []).map(nk11811Card).join("");
  $("nkUsMissing").innerHTML = nk11811Missing(us.unsupported);
  $("nkUsNote").textContent = `What your pools see from your addresses, fetched by Swarm Hub on this computer every ${Math.round((us.interval_sec || 300) / 60)} min.`;
}
function nk11811FillSettings(s) {
  if (!s || NK11811.settingsFilled || !$("nk_us_enabled")) return;
  NK11811.settingsFilled = true;
  $("nk_us_enabled").checked = !!s.enabled; $("nk_us_cards").checked = s.show_on_cards !== false; $("nk_us_interval").value = s.interval_sec ?? 300;
}
function nk11811SaveSettings() {
  const v = Number($("nk_us_interval").value);
  nkSave({userstats: {enabled: $("nk_us_enabled").checked, show_on_cards: $("nk_us_cards").checked, interval_sec: Number.isFinite(v) && $("nk_us_interval").value !== "" ? Math.max(60, v) : 300}}, "nkUsSetNote", "Pool user stats saved");
  NK11811.settingsFilled = false;
}
async function nk11811Refresh() { try { await post("/api/nk/userstats/refresh", {}); nkShowToast && nkShowToast("Checking the pools…"); } catch (e) { nkNote("nkUsSetNote", e.message, "err"); } }
async function nk11811Load() {
  NK11811.loaded = true;
  try {
    const r = await (await fetch("/api/nk/userstats")).json();
    NK11811.custom = r.custom || []; NK11811.formats = r.formats || {};
    const f = $("nk_us_format");
    if (f && !f.childElementCount) f.innerHTML = Object.keys(NK11811.formats).map(k => `<option value="${esc(k)}">${esc(NK11811.formats[k])}</option>`).join("");
    nk11811RenderList();
  } catch (e) { NK11811.loaded = false; }
}
function nk11811RenderList() {
  const el = $("nkUsCustomList"); if (!el) return;
  if (!NK11811.custom.length) { el.innerHTML = `<div class="mini-note">No other pools added.</div>`; return; }
  el.innerHTML = NK11811.custom.map(c => `<div class="nk-pool-item"><div class="nk-pool-main"><b>${esc(c.name)}</b> <span class="badge">${esc(NK11811.formats[c.detected_format] || NK11811.formats[c.format] || c.format)}</span>${c.enabled ? "" : ` <span class="badge">off</span>`}
      <div class="nk-pool-sub">${esc(c.match_host || "(no stratum host)")} · ${esc(c.url)}</div></div>
      <div class="row-actions" style="flex-wrap:nowrap"><button class="icon-btn" type="button" data-id="${esc(c.id)}" onclick="nk11811Edit(this.dataset.id)">Edit</button>
      <button class="icon-btn" type="button" data-id="${esc(c.id)}" onclick="nk11811Delete(this.dataset.id)">Delete</button></div></div>`).join("");
}
function nk11811Body() {
  return {id: $("nk_us_id").value || undefined, name: $("nk_us_name").value.trim(), match_host: $("nk_us_host").value.trim(), url: $("nk_us_url").value.trim(),
          format: $("nk_us_format").value || "auto", mapping: $("nk_us_mapping").value, enabled: $("nk_us_on").checked, test_address: $("nk_us_test_addr").value.trim()};
}
function nk11811ClearForm() {
  for (const k of ["id", "name", "host", "url", "mapping", "test_addr"]) $("nk_us_" + k).value = "";
  $("nk_us_format").value = "auto"; $("nk_us_on").checked = true; $("nk_us_submit").textContent = "Add pool"; $("nkUsTestOut").textContent = "";
}
function nk11811Edit(id) {
  const c = NK11811.custom.find(x => x.id === id); if (!c) return;
  $("nk_us_id").value = c.id; $("nk_us_name").value = c.name; $("nk_us_host").value = c.match_host || ""; $("nk_us_url").value = c.url;
  $("nk_us_format").value = c.format || "auto"; $("nk_us_mapping").value = c.mapping_text || ""; $("nk_us_on").checked = c.enabled !== false;
  $("nk_us_submit").textContent = "Save pool";
}
async function nk11811Delete(id) {
  if (!confirm("Delete this pool link?")) return;
  try { const r = await post("/api/nk/userstats/custom/delete", {id}); NK11811.custom = r.custom || []; nk11811RenderList(); } catch (e) { nkNote("nkUsCustomNote", e.message, "err"); }
}
async function nk11811Save(ev) {
  ev.preventDefault();
  try { const r = await post("/api/nk/userstats/custom/save", nk11811Body()); NK11811.custom = r.custom || []; nk11811RenderList(); nk11811ClearForm(); nkNote("nkUsCustomNote", `Saved "${r.entry.name}".`, "ok"); }
  catch (e) { nkNote("nkUsCustomNote", e.message, "err"); }
  return false;
}
async function nk11811Test() {
  nkNote("nkUsCustomNote", "Testing…", ""); $("nkUsTestOut").textContent = "";
  try {
    const r = await post("/api/nk/userstats/custom/test", nk11811Body());
    if (!r.ok) { nkNote("nkUsCustomNote", "Failed: " + (r.error || "no answer"), "err"); return; }
    nkNote("nkUsCustomNote", `Found: ${r.format_label}${r.address ? " (tested with " + r.address + ")" : ""}${r.note ? ". " + r.note : ""}`, "ok");
    if (r.mapping_text) $("nk_us_mapping").value = r.mapping_text;
    const st = r.stats || {};
    $("nkUsTestOut").textContent = [(st.hashrates || []).map(x => x[0] + " " + nk11811Hs(x[1])).join(" · "), st.workers_online != null ? "workers " + st.workers_online : "",
      st.best_ever != null || st.best_session != null ? "best " + (nk11811Num(st.best_session) ?? "–") + " / " + (nk11811Num(st.best_ever) ?? "–") : "",
      st.unpaid != null ? "unpaid " + nk11811Coin(st.unpaid, st.unit) : "", st.blocks_found != null ? "blocks " + st.blocks_found : "",
      (st.workers || []).length ? (st.workers || []).length + " workers listed" : ""].filter(Boolean).join("\n");
  } catch (e) { nkNote("nkUsCustomNote", e.message, "err"); }
}
setTimeout(nk11811Load, 1100);
"""


def inject11811(html: str) -> str:
    """Apply the v1.18.1.1 UI (pool user stats) on top of the v1.18.0 dashboard HTML."""
    def rep(old: str, new: str, count: int = 1) -> None:
        nonlocal html
        if old not in html:
            raise RuntimeError(f"v1.18.1.1 dashboard injection point missing: {old[:70]!r}")
        html = html.replace(old, new, count)

    rep('      <div class="settings-box nk-set" id="nkSetUpdates">', NK11811_SETTINGS_HTML + '      <div class="settings-box nk-set" id="nkSetUpdates">')
    rep('  <section class="nk-panel" id="nkPools" hidden>', NK11811_PANEL_HTML.lstrip("\n") + '  <section class="nk-panel" id="nkPools" hidden>')
    rep("</style>", NK11811_CSS + "</style>")
    rep('  if (typeof nk117Render === "function") nk117Render(data);', '  if (typeof nk117Render === "function") nk117Render(data);\n  if (typeof nk11811Render === "function") nk11811Render(data);')
    rep('  if (isFieldVisible("ambient_temp") && ex.ambient) {', '  if (typeof nk11811Tile === "function") { const pt = nk11811Tile(d); if (pt) t.push(pt); }\n  if (isFieldVisible("ambient_temp") && ex.ambient) {')
    rep("\nrefresh();\nsetInterval(refresh, 3000);\n</script>", NK11811_JS + "\nrefresh();\nsetInterval(refresh, 3000);\n</script>")
    return html
