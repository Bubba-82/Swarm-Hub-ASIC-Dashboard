"""v1.18.1.9 dashboard additions: the Troubleshoot button on every machine card (guided steps from the shipped data, skipping
steps that don't apply to the machine), the "Board test points" tab in Details (per board / device type: mode, expected value,
tolerance, what an abnormal reading means, confidence, source; safety banners first) and the "Troubleshoot a machine" quick
question in the AI helper. All steps and values come from Swarm Hub's tables; the AI only explains them."""
from __future__ import annotations

NK11819_CSS = r"""
.mh-ts-safety{border:1px solid var(--bad,#e5534b);background:rgba(229,83,75,.10);border-radius:8px;padding:6px 10px;margin:0 0 8px;font-size:.84rem}
.mh-ts-safety b{display:block;margin-bottom:2px}
.mh-ts-safety ul{margin:2px 0 0 18px;padding:0}
.mh-ts-note{border:1px solid var(--warn,#d9a400);background:rgba(217,164,0,.10);border-radius:8px;padding:6px 10px;margin:0 0 8px;font-size:.84rem}
.mh-ts-step{border:1px solid var(--border,#333);border-radius:8px;padding:6px 10px;margin:6px 0;font-size:.86rem}
.mh-ts-step h5{margin:0 0 3px;font-size:.9rem}
.mh-ts-badge{display:inline-block;font-size:.7rem;font-weight:700;padding:1px 7px;border-radius:9px;margin-right:6px;border:1px solid var(--border,#555)}
.mh-ts-badge.found{border-color:var(--bad,#e5534b);color:var(--bad,#e5534b)}
.mh-ts-badge.ok{border-color:var(--ok,#3fb950);color:var(--ok,#3fb950)}
.mh-ts-badge.nodata{border-color:var(--warn,#d9a400);color:var(--warn,#d9a400)}
.mh-ts-badge.manual{border-color:var(--accent,#4aa3ff);color:var(--accent,#4aa3ff)}
.mh-ts-live{font-size:.78rem;opacity:.85;margin:2px 0}
.mh-ts-links{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0}
.mh-tp-tbl{width:100%;border-collapse:collapse;font-size:.8rem;margin:4px 0 10px}
.mh-tp-tbl th,.mh-tp-tbl td{border-bottom:1px solid var(--border,#333);padding:3px 5px;text-align:left;vertical-align:top}
.mh-tp-r{margin:0 0 4px}
.mh-tp-o{display:inline-block;font-size:.68rem;padding:0 6px;border-radius:8px;border:1px solid var(--border,#555);margin-right:4px}
.mh-tp-o.o-bitmain{border-color:#d9a400;color:#d9a400}
.mh-tp-o.o-community{border-color:#a371f7;color:#a371f7}
.mh-tp-o.o-design{border-color:var(--ok,#3fb950);color:var(--ok,#3fb950)}
.mh-tp-nv{opacity:.8;font-style:italic}
.mh-tp-pill{display:inline-block;font-size:.68rem;padding:0 6px;border-radius:8px;border:1px solid var(--border,#555)}
.mh-tp-pill.pw{border-color:var(--bad,#e5534b)}
.mh-tp-pill.un{border-color:var(--accent,#4aa3ff)}
.mh-tp-conf{font-size:.74rem;opacity:.9}
"""

NK11819_QUICK_HTML = """      <button class="icon-btn" type="button" onclick="nk11816Quick('troubleshoot', this.textContent)">Troubleshoot a machine</button>
"""

NK11819_MODAL_HTML = r"""
<div class="nk110-modal" id="nk11819Modal" hidden onclick="if (event.target === this) nk11819Close()">
  <div class="nk110-dlg" role="dialog" aria-modal="true" aria-labelledby="nk11819Title" style="width:min(980px,96vw)">
    <div class="nk110-head"><h2 id="nk11819Title">Troubleshoot</h2><button class="icon-btn" type="button" onclick="nk11819Close()">Close</button></div>
    <div class="nk110-body" id="nk11819Body"></div>
  </div>
</div>

"""

NK11819_JS = r"""
// ---- v1.18.1.9: Troubleshoot button, guided steps and the Board test points tab ----
const NK11819 = {cat: null, catLoading: false, guides: {}, res: {}, open: "", gid: "", expl: {}, tpBoard: {}, tpDev: {}};
const NK11819_STATUS = {found: "FOUND", ok: "OK", nodata: "NO DATA", manual: "CHECK", skipped: "SKIPPED"};
const NK11819_TYPES = {gamma: "Bitaxe Gamma", nerdoctaxe: "NerdOCTAxe", nerdaxe: "NerdAxe family", "axeos-generic": "Other AxeOS machines", antminer: "Antminer (hashboards and PSU)"};
const NK11819_CONF = {design_file: "design file", schematic: "design file", "schematic+datasheet": "design file + datasheet", official_guide: "official guide", datasheet: "datasheet", derived: "derived from the design", firmware: "firmware source", community: "community report", no_verified_value: "no verified value"};

function nk11819Btn(d) {
  if (!isFieldVisible("troubleshoot_button")) return "";
  const n = esc(d.name).replace(/'/g, "\\'");
  return `<button class="btn nk-ro-ok" type="button" onclick="nk11819Open('${n}')" title="Guided troubleshooting from Swarm Hub's own tables; steps that don't apply to this machine are skipped">Troubleshoot</button>`;
}
if (typeof nk110DetailsBtn === "function") {
  const nk11819OrigDetailsBtn = nk110DetailsBtn;
  nk110DetailsBtn = function (d) { return nk11819OrigDetailsBtn(d) + nk11819Btn(d); };
}
function nk11819Link(u, text) { return u ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(text)}</a>` : esc(text); }
function nk11819Safety(list) {
  if (!list || !list.length) return "";
  return `<div class="mh-ts-safety"><b>Safety first</b><ul>${list.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>`;
}
function nk11819Notes(list) { return (list || []).map(x => `<div class="mh-ts-note">${esc(x)}</div>`).join(""); }
function nk11819Src(s) {
  const t = (s.title || "").split(" (")[0].split(": ")[0];
  return nk11819Link(s.url, t + (s.ref ? ", " + s.ref : ""));
}
function nk11819Reading(r) {
  const o = `<span class="mh-tp-o o-${esc(r.origin)}">${esc(r.origin_label)}</span>`;
  const src = (r.sources || []).map(nk11819Src).join("; ");
  if (r.hidden) {
    const pg = Array.from(new Set((r.sources || []).map(s => s.page).filter(Boolean))).join("; ");
    const link = (r.sources || []).find(s => s.url);
    return `<div class="mh-tp-r">${o} <span class="mh-tp-nv">value is in Bitmain's guide${pg ? " (" + esc(pg) + ")" : ""}, not copied here</span> ${link ? nk11819Link(link.url, "open the guide") : ""}</div>`;
  }
  if (!r.expected_text) return `<div class="mh-tp-r">${o} <span class="mh-tp-nv">no verified value: compare with a known-good board</span> <span class="mh-tp-conf">(${esc(NK11819_CONF[r.confidence] || r.confidence)})</span></div>`;
  const tol = r.tolerance && !/^(no verified value|no tolerance given)$/i.test(r.tolerance) ? `<div class="nk-tiny">tolerance: ${esc(r.tolerance)}</div>` : "";
  const ex = r.extra ? `<div class="nk-tiny">${esc(r.extra)}</div>` : "";
  return `<div class="mh-tp-r">${o} <b>${esc(r.expected_text)}</b>${tol}${ex}<div class="mh-tp-conf">confidence: ${esc(NK11819_CONF[r.confidence] || r.confidence)} · source: ${src}</div></div>`;
}
function nk11819Row(t) {
  const pill = `<span class="mh-tp-pill ${t.powered ? "pw" : "un"}">${esc(t.mode_label)}</span>`;
  const both = new Set((t.readings || []).filter(r => r.has_value).map(r => r.expected_text)).size > 1 ? `<div class="nk-tiny"><b>Sources differ: both values are shown.</b></div>` : "";
  const abn = (t.abnormal || []).map(x => `<div>${esc(x)}</div>`).join("") || '<span class="nk-tiny">–</span>';
  return `<tr><td><b>${esc(t.name)}</b><div class="nk-tiny">${esc(t.location)}${t.net ? " · net: " + esc(t.net) : ""}${t.reference ? " · probe reference: " + esc(t.reference) : ""}</div></td>`
    + `<td>${pill}</td><td>${(t.readings || []).map(nk11819Reading).join("")}${both}</td><td>${abn}</td></tr>`;
}
function nk11819Conflicts(list) {
  if (!list || !list.length) return "";
  return `<h4 style="margin:8px 0 4px">Where sources disagree</h4>` + list.map(c => `<div class="mh-ts-step"><b>${esc(c.topic)}</b>${c.values.map(v =>
    `<div class="mh-tp-r"><span class="mh-tp-o o-${esc(v.origin)}">${esc(v.origin_label)}</span> ${esc(v.text)}${v.hidden && v.source && v.source.url ? " " + nk11819Link(v.source.url, "open the guide") : ""}</div>`).join("")}</div>`).join("");
}
function nk11819Board(b, cat, pre) {
  return nk11819Safety((cat.banner || []).concat(b.safety || [])) + (pre || "") + nk11819Notes(b.notes)
    + `<div class="nk-tiny" style="margin:2px 0 6px">${esc(b.revision)}${b.input ? " · input: " + esc(b.input) : ""}${b.topology ? " · " + esc(b.topology) : ""}</div>`
    + (b.firmware_note ? `<div class="nk-tiny">${esc(b.firmware_note)}</div>` : "")
    + (typeof shSchemHtml === "function" ? shSchemHtml(b) : "")
    + `<div class="nk-table-wrap"><table class="mh-tp-tbl"><thead><tr><th>Test point</th><th>Mode</th><th>Expected value, tolerance, confidence, source</th><th>If the reading is abnormal</th></tr></thead><tbody>${b.test_points.map(nk11819Row).join("")}</tbody></table></div>`
    + nk11819Conflicts(b.conflicts);
}
async function nk11819LoadCat(name) {
  const key = name || "";
  if (NK11819.catLoading) return;
  if (NK11819.cat && NK11819.tpDev[key]) return;
  NK11819.catLoading = true;
  try {
    const r = await (await fetch("/api/nk/testpoints" + (name ? "?device=" + encodeURIComponent(name) : ""))).json();
    if (r.ok) { NK11819.cat = r; NK11819.tpDev[key] = {ids: r.device_boards || [], exact: r.board_exact, why: r.board_why || ""}; }
  } catch (e) { /* shown as "not available" below */ }
  NK11819.catLoading = false;
  if (typeof NK110 !== "undefined" && NK110.open === name && NK110.tab === "testpoints") nk110RenderModal(true);
}
function nk11819TpTab(d) {
  const name = d.name;
  if (!NK11819.cat || !NK11819.tpDev[name]) { nk11819LoadCat(name); return '<div class="nk-tiny">Loading the board test points…</div>'; }
  const cat = NK11819.cat, dv = NK11819.tpDev[name];
  const cur = NK11819.tpBoard[name] || (dv.ids[0] || (cat.boards[0] || {}).board_id);
  const groups = Object.keys(cat.by_type || {}).map(t => `<optgroup label="${esc(NK11819_TYPES[t] || t)}">${(cat.by_type[t] || []).map(id => {
    const b = cat.boards.find(x => x.board_id === id); return b ? `<option value="${esc(id)}"${id === cur ? " selected" : ""}>${esc(b.name)}${dv.ids.includes(id) ? " (this machine)" : ""}</option>` : "";
  }).join("")}</optgroup>`).join("");
  const b = cat.boards.find(x => x.board_id === cur) || cat.boards[0];
  const why = dv.ids.length ? (dv.exact ? `Board for this machine: ${esc(b ? b.name : "")}.` : `Swarm Hub can't tell which board revision this machine has (${esc(dv.why)}). Pick yours; compare part numbers.`) : "Pick the board you want to look at.";
  const lo = "";
  return `<div class="nk110-box"><h4>Board test points</h4><div class="nk-tiny" style="margin-bottom:6px">${why} Choose a device type / board: `
    + `<select onchange="NK11819.tpBoard['${esc(name).replace(/'/g, "\\'")}'] = this.value; nk110RenderModal(true)">${groups}</select></div>${b ? nk11819Board(b, cat, lo) : ""}</div>`;
}

// ---- the Troubleshoot drawer ----
async function nk11819Open(name, gid) {
  NK11819.open = name; NK11819.gid = gid || ""; $("nk11819Modal").hidden = false;
  $("nk11819Title").textContent = "Troubleshoot — " + name;
  $("nk11819Body").innerHTML = '<div class="nk-tiny">Checking this machine…</div>';
  try {
    const r = await (await fetch("/api/nk/troubleshoot?device=" + encodeURIComponent(name))).json();
    if (!r.ok) throw new Error(r.error || "failed");
    NK11819.guides[name] = r.guides || [];
    if (!NK11819.gid) { const s = (r.guides || []).find(g => g.suggested); NK11819.gid = s ? s.id : ((r.guides || [])[0] || {}).id || ""; }
    await nk11819Run();
  } catch (e) { $("nk11819Body").innerHTML = `<div class="mh-ts-note">Troubleshooting is not available: ${esc(e.message)}</div>`; }
}
function nk11819Close() { NK11819.open = ""; $("nk11819Modal").hidden = true; }
async function nk11819Run() {
  const name = NK11819.open, gid = NK11819.gid; if (!name || !gid) { nk11819Render(null); return; }
  try {
    const r = await (await fetch("/api/nk/troubleshoot?device=" + encodeURIComponent(name) + "&guide=" + encodeURIComponent(gid))).json();
    NK11819.res[name + "|" + gid] = r;
    nk11819Render(r);
  } catch (e) { $("nk11819Body").innerHTML = `<div class="mh-ts-note">${esc(e.message)}</div>`; }
}
function nk11819Pick(sel) { NK11819.gid = sel.value; nk11819Run(); }
function nk11819Links(ui) {
  if (!ui || !ui.length) return "";
  return `<div class="mh-ts-links">${ui.map(u => `<button class="mh-link" type="button" data-a="${esc(u.anchor)}" data-d="${esc(u.device || "")}" title="${esc(u.where)}" onclick="nk11819Go(this.dataset.a, this.dataset.d)">Open ${esc(u.label)}</button>`).join("")}</div>`;
}
function nk11819Go(a, d) { nk11819Close(); if (typeof nk11816Open === "function") nk11816Open(a, d); }
function nk11819Step(st, n) {
  const live = Object.keys(st.values || {}).length ? `<div class="mh-ts-live">Live: ${Object.entries(st.values).map(([k, v]) => esc(k) + " " + esc(String(v))).join(" · ")}</div>` : "";
  const boards = (st.boards || []).map(b => `<div class="nk-tiny" style="margin-top:4px"><b>Test points on ${esc(b.board)}</b></div>${nk11819Notes(b.notes)}<div class="nk-table-wrap"><table class="mh-tp-tbl"><thead><tr><th>Test point</th><th>Mode</th><th>Expected value, tolerance, confidence, source</th><th>If abnormal</th></tr></thead><tbody>${b.rows.map(nk11819Row).join("")}</tbody></table></div>`).join("");
  return `<div class="mh-ts-step"><h5><span class="mh-ts-badge ${esc(st.status)}">${esc(NK11819_STATUS[st.status] || st.status)}</span>${n}. ${esc(st.title)}</h5>${st.text ? `<div>${esc(st.text)}</div>` : ""}${live}${boards}${nk11819Links(st.ui)}</div>`;
}
function nk11819Render(r) {
  const name = NK11819.open; const gl = NK11819.guides[name] || [];
  const sel = `<select onchange="nk11819Pick(this)">${gl.map(g => `<option value="${esc(g.id)}"${g.id === NK11819.gid ? " selected" : ""}>${esc(g.title)}${g.suggested ? " (suggested)" : ""}</option>`).join("")}</select>`;
  const aiOn = !!(typeof NK !== "undefined" && NK.last && NK.last.ai && NK.last.ai.enabled);
  let html = `<div class="row-actions" style="margin-bottom:6px">${sel}<button class="icon-btn" type="button" onclick="nk11819Run()">Check again</button>`
    + `<button class="icon-btn" type="button" onclick="nk11819Copy()">Copy as text</button>`
    + `<button class="icon-btn" type="button" onclick="nk11819Close(); nk110OpenDetails('${esc(name).replace(/'/g, "\\'")}', 'testpoints')">Board test points</button>`
    + (aiOn ? `<button class="icon-btn" type="button" onclick="nk11819Explain()">Explain in plain words (AI)</button>` : "") + `</div>`;
  if (!r || !r.ok) { $("nk11819Body").innerHTML = html + '<div class="nk-tiny">Pick a guide.</div>'; return; }
  const sg = (gl.find(g => g.id === NK11819.gid) || {}).why || [];
  html += nk11819Safety(r.safety);
  html += `<div class="nk-tiny" style="margin-bottom:6px">${esc(r.guide.intro || "")}${sg.length ? " <b>Suggested because: " + esc(sg.join("; ")) + ".</b>" : ""}`
    + (r.board_ids && r.board_ids.length ? ` Board: ${esc(r.board_ids.join(", "))}${r.board_exact ? "" : " (not certain: " + esc(r.board_why) + ")"}.` : "") + `</div>`;
  let n = 0; const skipped = [];
  for (const st of r.steps) { if (st.status === "skipped") { skipped.push(st); continue; } n += 1; html += nk11819Step(st, n); }
  if (skipped.length) html += `<details><summary class="nk-tiny">${skipped.length} step${skipped.length > 1 ? "s" : ""} skipped (don't apply to this machine right now)</summary>${skipped.map(s => `<div class="nk-tiny">• ${esc(s.title)} — ${esc(s.skip_reason)}</div>`).join("")}</details>`;
  html += `<div id="nk11819Expl"></div><div class="mini-note">Steps and values come from Swarm Hub's tables and this machine's live readings. The AI (if you turn it on) only explains them. ${r.bitmain_mode === "link-only" ? "Bitmain guide values are link-only in this build." : ""}</div>`;
  $("nk11819Body").innerHTML = html;
  const ex = NK11819.expl[name + "|" + NK11819.gid]; if (ex) nk11819ShowExpl(ex);
}
function nk11819ShowExpl(x) {
  const el = $("nk11819Expl"); if (!el) return;
  el.innerHTML = x.explanation ? `<div class="mh-ts-step"><h5>In plain words (written by the AI from the steps above)</h5><div style="white-space:pre-wrap">${esc(x.explanation)}</div></div>` : `<div class="mh-ts-note">${esc(x.note || "No explanation.")}</div>`;
}
async function nk11819Explain() {
  const name = NK11819.open, gid = NK11819.gid; const el = $("nk11819Expl"); if (el) el.innerHTML = '<div class="nk-tiny">The AI is writing an explanation…</div>';
  try {
    const r = await (await fetch("/api/nk/troubleshoot?device=" + encodeURIComponent(name) + "&guide=" + encodeURIComponent(gid) + "&explain=1")).json();
    const x = r.ok ? r : {explanation: "", note: r.error || "failed"}; NK11819.expl[name + "|" + gid] = x; nk11819ShowExpl(x);
  } catch (e) { nk11819ShowExpl({explanation: "", note: e.message}); }
}
function nk11819Copy() {
  const r = NK11819.res[NK11819.open + "|" + NK11819.gid]; if (!r || !r.text) return;
  try { navigator.clipboard.writeText(r.text); if (typeof nkShowToast === "function") nkShowToast("Copied", "ok"); } catch (_) {}
}
"""


def inject11819(html: str) -> str:
    """Apply the v1.18.1.9 UI on top of the v1.18.1.8 dashboard HTML."""
    def rep(old: str, new: str, count: int = 1) -> None:
        nonlocal html
        if old not in html:
            raise RuntimeError(f"v1.18.1.9 dashboard injection point missing: {old[:70]!r}")
        if count and html.count(old) != count:
            raise RuntimeError(f"v1.18.1.9 dashboard injection point found {html.count(old)} times, expected {count}: {old[:70]!r}")
        html = html.replace(old, new)

    rep("</style>", NK11819_CSS + "</style>")
    # Details: a "Board test points" tab
    rep('["repairs", "Repair log"]];', '["repairs", "Repair log"], ["testpoints", "Board test points"]];')
    rep('body.innerHTML = NK110.tab === "repairs" ? nk11817RepTab(d) :', 'body.innerHTML = NK110.tab === "testpoints" ? nk11819TpTab(d) : NK110.tab === "repairs" ? nk11817RepTab(d) :')
    # quick question chip
    rep("""onclick="nk11816Quick('check', this.textContent)">What should I check today?</button>\n""",
        """onclick="nk11816Quick('check', this.textContent)">What should I check today?</button>\n""" + NK11819_QUICK_HTML)
    rep('<div class="nk-ctx-menu" id="nkCtxMenu" hidden>', NK11819_MODAL_HTML.lstrip("\n") + '<div class="nk-ctx-menu" id="nkCtxMenu" hidden>')
    rep("\nrefresh();\nsetInterval(refresh, 3000);\n</script>", NK11819_JS + "\nrefresh();\nsetInterval(refresh, 3000);\n</script>")
    return html
