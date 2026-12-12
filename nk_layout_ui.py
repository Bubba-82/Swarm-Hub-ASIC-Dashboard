"""v1.18.1.8 dashboard additions: "Edit layout". Show / hide, move, set the width of and collapse every top-level
panel, and show / hide the individual fields of the panels that have them. Display only: the classes added here never
change what a panel computes or whether it keeps updating. See nk_layout.py for the registry and how it is stored."""
from __future__ import annotations

import json

import nk_layout

NKL_CSS = r"""
.nk-lay-off{display:none!important}
.nk-lay-ghost{opacity:.4;outline:1px dashed var(--muted)}
body.nk-lay-edit .nk-lay-pnl{outline:2px dashed var(--accent);outline-offset:-2px}
body.nk-lay-edit .nk-lay-pnl.nk-lay-ghost{opacity:.4}
body.nk-flex.nk-lay-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);align-content:start;min-height:100vh}
body.nk-lay-grid > *{grid-column:1/-1;min-width:0}
body.nk-lay-grid > .nk-lay-half{grid-column:auto}
@media (max-width:900px){body.nk-lay-grid > .nk-lay-half{grid-column:1/-1}}
.nk-lay-editor{margin:16px 24px 0;max-height:72vh;overflow:auto}
.nk-lay-editor h2{margin:0}
.nk-lay-rows{list-style:none;margin:8px 0 0;padding:0;display:flex;flex-direction:column;gap:4px}
.nk-lay-prow{border:1px solid var(--border);border-radius:9px;background:var(--bg-soft);padding:5px 8px}
.nk-lay-prow.drag-over{outline:2px dashed var(--accent)}
.nk-lay-prow.nkl-hid .nkl-name label span{opacity:.55;text-decoration:line-through}
.nk-lay-main{display:grid;grid-template-columns:auto minmax(180px,1fr) auto auto auto auto;gap:4px 14px;align-items:center}
.nk-lay-main .nkl-moves{display:flex;gap:4px}
@media (max-width:800px){.nk-lay-main{grid-template-columns:auto 1fr}}
.nk-lay-grip{cursor:grab;color:var(--muted);user-select:none;padding:0 4px}
.nk-lay-main select{background:var(--bg-card);color:var(--text);border:1px solid var(--border);border-radius:6px;padding:2px 6px;font:inherit;font-size:.82rem}
.nk-lay-fields{border:1px solid var(--border);border-radius:8px;margin:6px 0 2px;padding:6px 10px;display:flex;flex-wrap:wrap;gap:2px 16px}
.nk-lay-fields legend{font-size:.78rem;color:var(--muted);padding:0 4px}
.nk-lay-fields[hidden]{display:none}

/* v1.18.1.9: collapse / expand */
.nk-panel-head, .nk-panel > .bar { display: flex; align-items: center; flex-wrap: wrap; column-gap: 8px; }
#logsSection > h2.nkl-title { display: flex; align-items: center; gap: 6px; }
.nkl-col-btn{flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;padding:0;margin:0 -4px 0 0;border:1px solid transparent;border-radius:6px;background:transparent;color:var(--muted);font:inherit;font-size:.8rem;line-height:1;cursor:pointer;vertical-align:middle}
.nkl-col-btn:hover{border-color:var(--border);color:var(--text);background:var(--bg-soft)}
.nkl-col-btn:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.nkl-title{cursor:pointer}
.nkl-chead{display:flex;align-items:center;gap:8px;box-sizing:border-box}
.nkl-chead-title{font-weight:650;font-size:.8rem;color:var(--muted);text-transform:uppercase;letter-spacing:.06em;cursor:pointer}
.nkl-sum{font-size:.78rem;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
/* panels without a header of their own: a generated strip whose chevron is anchored at the top-left corner, so the
   panel keeps its own layout (flex / grid) and its content is not moved. While collapsed the strip becomes the header
   bar: chevron + title (+ a short summary). */
.nkl-genhead{position:relative}
.nkl-genhead > .nkl-chead{position:absolute;z-index:2;top:0;left:0;display:flex;align-items:center;gap:8px;height:24px}
#nkNetBar.nkl-genhead > .nkl-chead, #nkTouBar.nkl-genhead > .nkl-chead{top:50%;transform:translateY(-50%)}
.nkl-genhead:not(.nkl-collapsed) .nkl-chead-title, .nkl-genhead:not(.nkl-collapsed) .nkl-sum{display:none}
.nkl-genhead:not(.nkl-collapsed){padding-left:44px!important}
#nkNetBar.nkl-genhead:not(.nkl-collapsed), #nkTouBar.nkl-genhead:not(.nkl-collapsed){padding-left:26px!important}
#cards.nkl-genhead:not(.nkl-collapsed){padding-left:48px!important;padding-top:10px}
#cards.nkl-genhead > .nkl-chead{left:24px}
.nk-lay-pnl.nkl-collapsed > *:not(.nkl-chead):not(.nk-panel-head):not(.bar):not(h2){display:none!important}
.nkl-genhead.nkl-collapsed > .nkl-chead{position:static;height:auto;min-height:24px}
#nkNetBar.nkl-genhead.nkl-collapsed:not([hidden]), #nkTouBar.nkl-genhead.nkl-collapsed:not([hidden]){display:block!important;padding:2px 0}
.nkl-genhead.nkl-collapsed:not(#cards){padding-top:8px!important;padding-bottom:8px!important}
#cards.nkl-genhead.nkl-collapsed{display:block!important;padding-top:0!important;padding-bottom:0!important}
#cards.nkl-collapsed > .nkl-chead{margin:0 24px;padding:7px 10px;background:var(--bg-card);border:1px solid var(--border);border-radius:12px}
#nkNetBar[hidden],#nkTouBar[hidden]{display:none!important}
#logsSection.nkl-collapsed > h2{margin-bottom:0}
"""

NKL_BUTTON_HTML = ('    <button class="toggle" id="nklCollapseAllBtn" type="button" onclick="nklCollapseAll(true)" title="Collapse every panel to its header">Collapse all</button>\n'
                   '    <button class="toggle" id="nklExpandAllBtn" type="button" onclick="nklCollapseAll(false)" title="Expand every panel">Expand all</button>\n'
                   '    <button class="toggle" id="nklEditBtn" type="button" aria-pressed="false" aria-controls="nkLayEditor" onclick="nklToggleEdit()">Edit layout</button>\n')

NKL_EDITOR_HTML = r"""  <section class="nk-panel nk-lay-editor" id="nkLayEditor" role="region" aria-label="Edit layout" hidden style="order:5"></section>
"""

NKL_SETTINGS_NOTE = r"""        <div class="mini-note">Show, hide, move, resize or collapse every panel, and pick the fields inside a panel: use <b>Edit layout</b> in the page header (or the button here). It changes only what is displayed; hidden panels keep working.</div>
        <div class="row-actions" style="margin-top:6px"><button class="add-btn" type="button" onclick="nklToggleEdit(true)">Edit layout on the dashboard</button></div>
"""

# Pure functions first: no DOM, so they can be tested with node.
NKL_PURE_JS = r"""
function nklSlug(t) { return String(t == null ? "" : t).replace(/\([^)]*\)/g, " ").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40); }
function nklSequence(sections, regKeys) {
  const seq = [];
  for (const k of Array.isArray(sections) ? sections : []) if (regKeys.includes(k) && !seq.includes(k)) seq.push(k);
  for (const k of regKeys) if (!seq.includes(k)) seq.push(k);  // a panel that is new in an update is appended (and visible)
  return seq;
}
function nklOrders(seq) { const m = {}; seq.forEach((k, i) => { m[k] = (i + 2) * 10; }); return m; }
function nklMoveBy(seq, key, dir, shown) {
  const i = seq.indexOf(key); if (i < 0) return seq.slice();
  let j = i + dir;
  while (j >= 0 && j < seq.length && !shown(seq[j])) j += dir;
  if (j < 0 || j >= seq.length) j = i + dir;
  if (j < 0 || j >= seq.length) return seq.slice();
  const out = seq.slice(); out.splice(i, 1); out.splice(j, 0, key); return out;
}
function nklMoveTo(seq, key, targetKey) {
  const i = seq.indexOf(key), j = seq.indexOf(targetKey); if (i < 0 || j < 0 || i === j) return seq.slice();
  const out = seq.slice(); out.splice(i, 1); out.splice(j, 0, key); return out;
}
function nklCleanPanels(raw, regKeys) {
  const out = {}, r = raw && typeof raw === "object" ? raw : {};
  for (const k of regKeys) { const e = r[k] && typeof r[k] === "object" ? r[k] : {}; out[k] = {hidden: e.hidden === true, width: e.width === "half" ? "half" : "full", collapsed: e.collapsed === true}; }
  return out;
}
function nklCleanHidden(raw, keys) {
  const out = {}, r = raw && typeof raw === "object" ? raw : {};
  for (const k of keys) { const l = Array.isArray(r[k]) ? r[k] : []; out[k] = l.map(String).filter((x, i, a) => /^[a-z0-9_]{1,40}$/.test(x) && a.indexOf(x) === i).slice(0, 60); }
  return out;
}
function nklToggleIn(list, key, on) { const s = (list || []).filter(x => x !== key); if (on) s.push(key); return s; }
"""

NKL_JS = r"""
/* ================= Swarm Hub v1.18.1.8: Edit layout ================= */
const NKL_REG = __REG__;
const NKL_FIXED = __FIXED__;
const NKL_LS = "nk_layout_v1";
const NKL = {edit: false, local: null, synced: false, inflight: 0, dirty: false, lastTry: 0, open: {}, drag: null, focusId: "", key: ""};
function nklReg() { const lk = NK.last && NK.last.layout_keys; return (lk && Array.isArray(lk.panels) && lk.panels.length) ? lk.panels : NKL_REG; }
function nklKeys() { return nklReg().map(p => p.key); }
function nklQ(sel) { return Array.from(document.querySelectorAll(sel)); }
function nklTxt(el) { return ((el && el.textContent) || "").trim(); }
function nklClone(o) { return JSON.parse(JSON.stringify(o)); }
function nklShape(l) {
  const keys = nklKeys(), hk = {};
  for (const p of nklReg()) if ((p.fields && p.fields.length) || p.fields_from) hk[p.key] = 1;
  l = l && typeof l === "object" ? l : {};
  return {sections: nklSequence(l.sections, keys), panels: nklCleanPanels(l.panels, keys), hidden_fields: nklCleanHidden(l.hidden_fields, Object.keys(hk))};
}
function nklLS() { try { return JSON.parse(localStorage.getItem(NKL_LS) || "null"); } catch (_) { return null; } }
function nklSaveLS(dirty) { try { localStorage.setItem(NKL_LS, JSON.stringify({layout: NKL.local, dirty: !!dirty})); } catch (_) {} }
function nklLayout() { if (!NKL.local) NKL.local = nklShape(null); return NKL.local; }

/* ---- the fields inside a panel: found in the page, so a new field shows up in the list by itself ---- */
function nklKv(sel) {
  const out = [];
  for (const kv of nklQ(sel)) { const k = Array.from(kv.children); for (let i = 0; i + 1 < k.length; i += 2) { const l = nklTxt(k[i]); if (l) out.push({key: nklSlug(l), label: l, els: [k[i], k[i + 1]]}); } }
  return out;
}
function nklCols(sel) {
  const t = document.querySelector(sel); if (!t) return [];
  const ths = Array.from(t.querySelectorAll("thead th")), rows = Array.from(t.querySelectorAll("tr")), out = [];
  ths.forEach((th, i) => { if (i === 0) return; out.push({key: nklSlug(nklTxt(th)), label: nklTxt(th), els: rows.map(r => r.children[i]).filter(Boolean)}); });
  return out;
}
const NKL_FIND = {
  summary: () => nklQ("#fleetSummary > .fleet-stat").map(el => ({key: el.dataset.nkf || nklSlug(nklTxt(el.querySelector("label"))), label: nklTxt(el.querySelector("label")), els: [el]})),
  net_bar: () => nklQ("#nkNetBar > [data-nkf]").map(el => ({key: el.dataset.nkf, label: nklTxt(el).slice(0, 28), els: [el]})),
  econ: () => nklQ("#nkEcon > div").map(el => ({key: nklSlug(nklTxt(el.querySelector("label"))), label: nklTxt(el.querySelector("label")), els: [el]})),
  fleet_health: () => nklQ("#mhFhBody > .mh-fh-box").map(el => ({key: nklSlug(nklTxt(el.querySelector("h4"))), label: nklTxt(el.querySelector("h4")), els: [el]})),
  host_pc: () => nklQ("#mhPcBody > .mh-pc-tile").map(el => { const h = nklTxt(el.querySelector("h4")); const k = /^gpu/i.test(h) ? "gpu" : (/^cpu/i.test(h) ? "cpu" : "local_miner"); return {key: k, label: h, els: [el]}; }),
  ai: () => [["report", "#mhAI .mh-ai-grid > div:first-child"], ["quick", "#mhQuick"], ["chat", "#mhAiChatBox"], ["diagnostics", "#mhDiagBox"]]
    .map(([k, s]) => ({key: k, label: k, els: nklQ(s)})).filter(x => x.els.length),
  user_stats: () => nklKv("#nkUsBody .nk-us-kv").concat(nklQ("#nkUsBody .nk-ws").length ? [{key: "worker_list", label: "Worker list", els: nklQ("#nkUsBody .nk-ws")}] : []),
  nodes: () => nklKv("#nkNodesBody .nk-node-kv"),
  compare: () => nklCols("#nkCompareTable"),
  pools: () => nklCols("#nkPoolsTable"),
};
function nklFound(pk) {
  const f = NKL_FIND[pk]; if (!f) return [];
  const by = {};
  for (const it of f()) { if (!it.key) continue; if (by[it.key]) by[it.key].els = by[it.key].els.concat(it.els); else by[it.key] = it; }
  return Object.values(by);
}
/* card fields are the existing "Visible Data Fields" (one setting, two places to change it) */
function nklCardFields() {
  const defs = (lastStatus && lastStatus.settings && lastStatus.settings.display_field_defs) || [], lay = (NK.last && NK.last.settings && NK.last.settings.layout) || {};
  const keys = (lay.card_fields || []).concat(["details_button", "troubleshoot_button"]), seen = {}, out = [];
  for (const k of keys) { const d = defs.find(x => x.key === k); if (d && !seen[k]) { seen[k] = 1; out.push({key: k, label: d.label}); } }
  return out;
}
function nklFieldList(p) {
  if (p.fields_from === "display_fields") return nklCardFields();
  const out = (p.fields || []).map(f => ({key: f.key, label: f.label})), have = {};
  out.forEach(f => { have[f.key] = 1; });
  for (const it of nklFound(p.key)) if (!have[it.key]) { have[it.key] = 1; out.push({key: it.key, label: it.label || it.key}); }
  return out;
}
function nklFieldOn(p, key) {
  if (p.fields_from === "display_fields") { const df = (lastStatus && lastStatus.settings && lastStatus.settings.display_fields) || {}; return df[key] !== false; }
  return !((nklLayout().hidden_fields[p.key] || []).includes(key));
}

/* ---- apply: classes only (nothing here touches the data a panel shows, or whether it keeps updating) ---- */
function nklShown(p) { const el = $(p.dom); return !!el && !el.hidden && !nklLayout().panels[p.key].hidden; }
/* ---- v1.18.1.9: collapse / expand. One persisted flag per panel (layout.panels[key].collapsed), the same one the
   Edit layout editor's "Collapsed" tick box sets. The panel keeps its own header; a panel without one (the bars, the
   machine cards) gets a small generated header, shown only while it is collapsed. ---- */
const NKL_OWN_HEAD = ".nk-panel-head, .bar";
function nklBtnHtml(p, collapsed) {
  return `<button class="nkl-col-btn" type="button" data-nkl-col="${p.key}" aria-expanded="${collapsed ? "false" : "true"}" aria-controls="${p.dom}" aria-label="${collapsed ? "Expand" : "Collapse"} ${esc(p.label)}" title="${collapsed ? "Expand" : "Collapse"} ${esc(p.label)}"><span class="nkl-chev" aria-hidden="true">${collapsed ? "&#9656;" : "&#9662;"}</span></button>`;
}
function nklOwnHead(el) { for (const c of el.children) if (c.matches && c.matches(NKL_OWN_HEAD)) return c; return null; }
function nklHeadOf(p, el) {
  const own = nklOwnHead(el); if (own) return own;
  for (const c of el.children) if (c.classList.contains("nkl-chead") || c.tagName === "H2") return c;
  return null;
}
function nklSummary(p) {
  const st = lastStatus || {}, f = st.fleet || {}, devs = st.devices || [], nk = st.nk || {};
  const on = f.online_count, tot = f.total_count;
  const online = (on != null && tot != null) ? `${on} of ${tot} online` : "";
  try {
    if (p.key === "cards" || p.key === "summary") return online;
    if (p.key === "wallet") { const w = nk.wallet || {}; return w.row_count ? `${nkMoney(w.total, w.currency || "USD")} · ${w.coins} coin${w.coins === 1 ? "" : "s"}` : ""; }
    if (p.key === "net_bar") { const n = st.nk && nk.network || {}; const bits = []; if (n.height) bits.push("block " + n.height); const cp = (nk.coin_prices || {}).tracked || []; if (cp.length > 1) bits.push(cp.length + " coins"); return bits.join(" · "); }
    if (p.key === "nodes") { const n = (nk.nodes || {}).nodes || (nk.nodes || {}).items || []; return n.length ? `${n.length} node${n.length === 1 ? "" : "s"}` : ""; }
    if (p.key === "user_stats") { const a = (nk.userstats || {}).accounts || []; return a.length ? `${a.length} pool account${a.length === 1 ? "" : "s"}` : ""; }
  } catch (_) {}
  return "";
}
function nklEnsureCollapse(p, el) {
  const collapsed = !!nklLayout().panels[p.key].collapsed;
  let head = nklHeadOf(p, el);
  if (!head) {  // a panel without a header of its own: a generated one, visible only while collapsed
    head = document.createElement("div"); head.className = "nkl-chead";
    head.innerHTML = `<span class="nkl-chead-title"></span><span class="nkl-sum"></span>`;
    el.insertBefore(head, el.firstChild);
    el.classList.add("nkl-genhead");
  }
  el.classList.toggle("nkl-genhead", head.classList.contains("nkl-chead"));
  let btn = head.querySelector(":scope > .nkl-col-btn");
  if (!btn) {
    head.insertAdjacentHTML("afterbegin", nklBtnHtml(p, collapsed));
    btn = head.querySelector(":scope > .nkl-col-btn");
    btn.onclick = ev => { ev.preventDefault(); ev.stopPropagation(); nklToggleCollapsed(p.key); };
  }
  btn.setAttribute("aria-expanded", collapsed ? "false" : "true");
  btn.setAttribute("aria-label", `${collapsed ? "Expand" : "Collapse"} ${p.label}`);
  btn.title = `${collapsed ? "Expand" : "Collapse"} ${p.label}`;
  btn.querySelector(".nkl-chev").innerHTML = collapsed ? "&#9656;" : "&#9662;";
  // clicking the title toggles (not the header's other controls)
  const title = head.matches("h2") ? head : head.querySelector("h2, .nkl-chead-title");
  if (title) {
    if (head.classList.contains("nkl-chead")) title.textContent = p.label;
    if (!title.dataset.nklTitle) {
      title.dataset.nklTitle = p.key; title.classList.add("nkl-title");
      title.addEventListener("click", ev => { if (ev.target.closest("button, a, input, select, textarea, label")) return; nklToggleCollapsed(p.key); });
    }
  }
  if (head.classList.contains("nkl-chead")) { const sm = head.querySelector(".nkl-sum"); const t = collapsed ? nklSummary(p) : ""; if (sm && sm.textContent !== t) sm.textContent = t; }
  el.classList.toggle("nkl-collapsed", collapsed);
}
function nklToggleCollapsed(k, force) {
  const L = nklLayout(), p = nklReg().find(x => x.key === k); if (!p) return;
  const v = force === undefined ? !L.panels[k].collapsed : !!force;
  L.panels[k].collapsed = v;
  nklCommit(`${p.label} ${v ? "collapsed" : "expanded"}.`);
}
function nklCollapseAll(v) {
  const L = nklLayout();
  for (const p of nklReg()) L.panels[p.key].collapsed = !!v;
  nklCommit(v ? "All panels collapsed." : "All panels expanded.");
}
function nklApply() {
  const L = nklLayout(), reg = nklReg(), body = document.body, edit = NKL.edit;
  body.classList.add("nk-flex");
  const seq = nklSequence(L.sections, reg.map(p => p.key)), ord = nklOrders(seq);
  let grid = false, last = (seq.length + 3) * 10;
  for (const p of reg) {
    const el = $(p.dom); if (!el) continue;
    const st = L.panels[p.key] || {hidden: false, width: "full", collapsed: false};
    el.classList.add("nk-lay-pnl");
    el.style.order = String(ord[p.key]);
    const off = st.hidden;
    el.classList.toggle("nk-lay-off", !edit && off);
    el.classList.toggle("nk-lay-ghost", edit && off);
    const half = st.width === "half";
    el.classList.toggle("nk-lay-half", half);
    if (half && !off && !el.hidden) grid = true;
    nklEnsureCollapse(p, el);
    for (const f of (NKL_FIND[p.key] ? nklFound(p.key) : [])) {
      const hid = (L.hidden_fields[p.key] || []).includes(f.key);
      for (const e of f.els) { e.classList.toggle("nk-lay-off", hid && !edit); e.classList.toggle("nk-lay-ghost", hid && edit); }
    }
  }
  // anything new in the page that this registry does not know yet: left where it is, visible, after the known panels
  for (const el of Array.from(document.body.children)) {
    if (!el.id || !/^(SECTION|DIV)$/.test(el.tagName) || false) continue;
    if (NKL_FIXED.includes(el.id) || reg.some(p => p.dom === el.id) || !(el.classList.contains("nk-panel") || el.tagName === "SECTION")) continue;
    if (el.id === "nkBanners" || el.id === "settingsPanel" || el.id === "scanPanel") continue;
    last += 10; el.style.order = String(last);
  }
  // the parts that stay in place sit right after the time-of-use bar, as before: alerts, the settings and scan panels, the error line
  const anchor = ord.tou_bar || 30;
  for (const [id, n] of [["nkBanners", 1], ["settingsPanel", 2], ["scanPanel", 3], ["error", 4]]) { const e = $(id); if (e) e.style.order = String(anchor + n); }
  const ed = $("nkLayEditor"); if (ed) ed.style.order = "5";
  body.classList.toggle("nk-lay-grid", grid);
  body.classList.toggle("nk-lay-edit", edit);
}

/* ---- saving: server first (settings → layout), this browser as a fallback ---- */
function nklPatch() { const L = nklLayout(); return {sections: L.sections, panels: L.panels, hidden_fields: L.hidden_fields}; }
async function nklFlush() {
  NKL.lastTry = Date.now(); NKL.inflight++;
  try {
    const r = await post("/api/nk/settings", {settings: {layout: nklPatch()}});
    NKL.dirty = false; nklSaveLS(false);
    if (r && r.settings && NK.last && NK.last.settings) NK.last.settings.layout = r.settings.layout;
    nklSay("Layout saved.");
  } catch (e) { NKL.dirty = true; nklSaveLS(true); nklSay("Could not save on the computer running Swarm Hub (" + e.message + "). Kept in this browser; will retry."); }
  finally { NKL.inflight--; }
}
function nklCommit(msg) { nklSaveLS(true); NKL.dirty = true; nklApply(); nklRenderEditor(true); if (msg) nklSay(msg); nklFlush(); }
function nklSay(t) { const e = $("nklStatus"); if (e) e.textContent = t; }
function nklSync() {
  const srv = NK.last && NK.last.settings && NK.last.settings.layout; if (!srv) return;
  if (!NKL.synced) {
    NKL.synced = true; const ls = nklLS();
    if (ls && ls.dirty && ls.layout) { NKL.local = nklShape(ls.layout); NKL.dirty = true; nklFlush(); }
    else NKL.local = nklShape(srv);
  } else if (!NKL.inflight && !NKL.dirty) NKL.local = nklShape(srv);
  else if (NKL.dirty && !NKL.inflight && Date.now() - NKL.lastTry > 30000) nklFlush();
}

/* ---- the editor ---- */
function nklToggleEdit(on) {
  NKL.edit = on === undefined ? !NKL.edit : !!on;
  const b = $("nklEditBtn"); if (b) { b.setAttribute("aria-pressed", String(NKL.edit)); b.textContent = NKL.edit ? "Done editing" : "Edit layout"; }
  const ed = $("nkLayEditor"); if (ed) ed.hidden = !NKL.edit;
  nklApply(); nklRenderEditor(true);
  if (NKL.edit) { const h = document.querySelector("#nkLayEditor h2"); if (h) { h.tabIndex = -1; h.focus(); } }
  else if (b) b.focus();
}
function nklMoveKey(k, dir) {
  const reg = nklReg(), L = nklLayout();
  L.sections = nklMoveBy(nklSequence(L.sections, nklKeys()), k, dir, kk => { const p = reg.find(x => x.key === kk); return p && nklShown(p); });
  NKL.focusId = (dir < 0 ? "up:" : "down:") + k; nklCommit("Moved " + (reg.find(x => x.key === k) || {}).label + (dir < 0 ? " up." : " down."));
}
function nklSetPanel(k, prop, val) {
  const L = nklLayout(), reg = nklReg(), p = reg.find(x => x.key === k); if (!p) return;
  L.panels[k][prop] = val; NKL.focusId = prop + ":" + k;
  if (prop === "hidden" && !val && p.display_field) {  // "Show" also undoes a Visible Data Fields switch-off
    const df = (lastStatus && lastStatus.settings && lastStatus.settings.display_fields) || {};
    for (const f of [].concat(p.display_field)) if (df[f] === false) { if (typeof toggleDisplayField === "function") toggleDisplayField(f, true); }
  }
  nklCommit(p.label + (prop === "hidden" ? (val ? " hidden." : " shown.") : prop === "width" ? " width: " + val + "." : (val ? " collapsed." : " expanded.")));
}
function nklSetField(pk, fk, on) {
  const p = nklReg().find(x => x.key === pk); if (!p) return;
  NKL.focusId = "f:" + pk + ":" + fk;
  if (p.fields_from === "display_fields") { if (typeof toggleDisplayField === "function") toggleDisplayField(fk, on); nklSay((on ? "Showing " : "Hiding ") + fk + " on the machine cards."); return; }
  const L = nklLayout(); L.hidden_fields[pk] = nklToggleIn(L.hidden_fields[pk] || [], fk, !on);
  nklCommit((on ? "Showing " : "Hiding ") + fk + " in " + p.label + ".");
}
function nklToggleFields(k) { NKL.open[k] = !NKL.open[k]; NKL.focusId = "fields:" + k; nklRenderEditor(true); }
async function nklReset() {
  if (!window.confirm("Reset the dashboard layout to the default? Panel order, shown / hidden panels and fields, widths and collapsed panels go back to how they were; hidden machine card fields show again.")) return;
  try {
    await post("/api/nk/reset-layout", {});
    const defs = (lastStatus && lastStatus.settings && lastStatus.settings.display_field_defs) || [], df = {};
    for (const d of defs) df[d.key] = d.default !== false;  // v1.19.0: minimal card defaults
    if (defs.length) await post("/api/settings", {display_fields: df});
    NKL.local = null; NKL.synced = false; NKL.dirty = false; NKL.focusId = "reset"; nklSaveLS(false);
    try { localStorage.removeItem(NKL_LS); } catch (_) {}
    await refresh(); nklSay("Layout reset to the default.");
  } catch (e) { nklSay("Could not reset: " + e.message); }
}
function nklDragStart(ev, k) { NKL.drag = k; ev.dataTransfer.effectAllowed = "move"; try { ev.dataTransfer.setData("text/plain", k); const li = ev.target.closest("li"); if (li) ev.dataTransfer.setDragImage(li, 10, 10); } catch (_) {} }
function nklDrop(ev, k) {
  ev.preventDefault(); ev.currentTarget.classList.remove("drag-over");
  const d = NKL.drag; NKL.drag = null; if (!d || d === k) return;
  const L = nklLayout(); L.sections = nklMoveTo(nklSequence(L.sections, nklKeys()), d, k); NKL.focusId = "up:" + d; nklCommit("Moved.");
}
function nklRenderEditor(force) {
  const ed = $("nkLayEditor"); if (!ed || !NKL.edit) return;
  if (!force && NKL.focusId === "" && ed.contains(document.activeElement)) return;
  const L = nklLayout(), reg = nklReg(), seq = nklSequence(L.sections, reg.map(p => p.key)), by = {};
  reg.forEach(p => { by[p.key] = p; });
  const df = (lastStatus && lastStatus.settings && lastStatus.settings.display_fields) || {};
  const rows = seq.map((k, i) => {
    const p = by[k], st = L.panels[k], el = $(p.dom);
    const dfOff = [].concat(p.display_field || []).length && [].concat(p.display_field).every(f => df[f] === false);
    const note = dfOff ? "switched off in Settings → Visible Data Fields (ticking Show turns it on)" : (el && el.hidden ? "nothing to show right now (needs data, or is turned on in its Settings)" : "");
    const fl = nklFieldList(p), nOff = fl.filter(f => !nklFieldOn(p, f.key)).length;
    const fb = fl.length ? `<button class="icon-btn" type="button" data-nklid="fields:${k}" aria-expanded="${NKL.open[k] ? "true" : "false"}" aria-controls="nklf-${k}" onclick="nklToggleFields('${k}')">Fields (${fl.length - nOff}/${fl.length})</button>` : "";
    const fs = fl.length ? `<fieldset class="nk-lay-fields" id="nklf-${k}" ${NKL.open[k] ? "" : "hidden"}><legend>Fields in ${esc(p.label)}</legend>${fl.map(f => `<label class="field-check"><input type="checkbox" data-nklid="f:${k}:${esc(f.key)}" ${nklFieldOn(p, f.key) ? "checked" : ""} onchange="nklSetField('${k}','${esc(f.key)}',this.checked)"><span>${esc(f.label)}</span></label>`).join("")}</fieldset>` : "";
    return `<li class="nk-lay-prow ${st.hidden ? "nkl-hid" : ""}" data-k="${k}" ondragover="event.preventDefault();this.classList.add('drag-over')" ondragleave="this.classList.remove('drag-over')" ondrop="nklDrop(event,'${k}')">
      <div class="nk-lay-main">
        <span class="nk-lay-grip" draggable="true" title="Drag to move" aria-hidden="true" ondragstart="nklDragStart(event,'${k}')">&#10303;</span>
        <div class="nkl-name"><label class="field-check"><input type="checkbox" data-nklid="hidden:${k}" ${st.hidden ? "" : "checked"} onchange="nklSetPanel('${k}','hidden',!this.checked)"><span>Show <b>${esc(p.label)}</b></span></label>
          ${note ? `<div class="nk-tiny">${esc(note)}</div>` : ""}</div>
        <span class="nkl-moves"><button class="icon-btn" type="button" data-nklid="up:${k}" aria-label="Move ${esc(p.label)} up" ${i === 0 ? "disabled" : ""} onclick="nklMoveKey('${k}',-1)">&#9650;</button>
        <button class="icon-btn" type="button" data-nklid="down:${k}" aria-label="Move ${esc(p.label)} down" ${i === seq.length - 1 ? "disabled" : ""} onclick="nklMoveKey('${k}',1)">&#9660;</button></span>
        <label class="nk-tiny">Width <select data-nklid="width:${k}" aria-label="${esc(p.label)} width" onchange="nklSetPanel('${k}','width',this.value)"><option value="full" ${st.width === "full" ? "selected" : ""}>Full</option><option value="half" ${st.width === "half" ? "selected" : ""}>Half</option></select></label>
        <label class="field-check"><input type="checkbox" data-nklid="collapsed:${k}" ${st.collapsed ? "checked" : ""} onchange="nklSetPanel('${k}','collapsed',this.checked)"><span>Collapsed</span></label>
        ${fb || "<span></span>"}
      </div>${fs}</li>`;
  }).join("");
  ed.innerHTML = `<div class="nk-panel-head"><h2>Edit layout</h2><span class="nk-tiny">Display only. A hidden panel keeps running: alerts, the tuner and the AI helper's settings are not affected. Dashed outlines show what you can change; hidden ones are faded here and gone when you press Done.</span>
      <button class="icon-btn" type="button" id="nklCollapseAll" data-nklid="collapseall" style="margin-left:auto" onclick="nklCollapseAll(true)">Collapse all</button>
      <button class="icon-btn" type="button" id="nklExpandAll" data-nklid="expandall" onclick="nklCollapseAll(false)">Expand all</button>
      <button class="icon-btn" type="button" id="nklReset" data-nklid="reset" onclick="nklReset()">Reset to default layout</button>
      <button class="add-btn" type="button" id="nklDone" onclick="nklToggleEdit(false)">Done</button></div>
    <div class="mini-note" id="nklStatus" role="status" aria-live="polite"></div>
    <ol class="nk-lay-rows" aria-label="Dashboard panels, in the order they are shown">${rows}</ol>`;
  if (NKL.focusId) { const t = ed.querySelector(`[data-nklid="${NKL.focusId}"]`); if (t && !t.disabled) t.focus({preventScroll: true}); else { const alt = ed.querySelector(`[data-nklid="${NKL.focusId.replace(/^(up|down):/, (m, d) => (d === "up" ? "down" : "up") + ":")}"]`); if (alt && !alt.disabled) alt.focus({preventScroll: true}); } NKL.focusId = ""; }
}
function nklRender(data) {
  nklSync(); nklApply();
  if (NKL.edit) nklRenderEditor(false);
}
document.addEventListener("keydown", ev => { if (ev.key === "Escape" && NKL.edit) { const ed = $("nkLayEditor"); if (ed && ed.contains(document.activeElement)) { ev.preventDefault(); nklToggleEdit(false); } } });
(function () { try { const ls = nklLS(); if (ls && ls.layout) { NKL.local = nklShape(ls.layout); nklApply(); } } catch (_) {} })();
"""


def js() -> str:
    return (NKL_PURE_JS + NKL_JS
            .replace("__REG__", json.dumps(nk_layout.public_panels(), separators=(",", ":")))
            .replace("__FIXED__", json.dumps(nk_layout.FIXED_DOM_IDS)))


def inject_layout(html: str) -> str:
    def rep(old: str, new: str, count: int = 1) -> None:
        nonlocal html
        if old not in html:
            raise RuntimeError(f"v1.18.1.8 layout injection point missing: {old[:70]!r}")
        if count and html.count(old) != count:
            raise RuntimeError(f"v1.18.1.8 layout injection point found {html.count(old)} times, expected {count}: {old[:70]!r}")
        html = html.replace(old, new)

    rep("</style>", NKL_CSS + "</style>")
    rep('    <button class="toggle" id="settingsOpenBtn" type="button">Settings</button>\n',
        NKL_BUTTON_HTML + '    <button class="toggle" id="settingsOpenBtn" type="button">Settings</button>\n')
    rep('  <div class="nk-banners" id="nkBanners"></div>\n', '  <div class="nk-banners" id="nkBanners"></div>\n' + NKL_EDITOR_HTML)
    rep('        <div class="nk-lay-cols">\n', NKL_SETTINGS_NOTE + '        <div class="nk-lay-cols">\n')
    rep('  if (typeof nk11818Render === "function") nk11818Render(data);',
        '  if (typeof nk11818Render === "function") nk11818Render(data);\n  if (typeof nklRender === "function") nklRender(data);')
    rep("\nrefresh();\nsetInterval(refresh, 3000);\n</script>", "\n" + js() + "\nrefresh();\nsetInterval(refresh, 3000);\n</script>")
    return html
