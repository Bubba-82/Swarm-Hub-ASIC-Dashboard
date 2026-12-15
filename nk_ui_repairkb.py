"""v1.19.1 dashboard addition: the built-in Repair library (Antminer, Whatsminer, IceRiver, ElphaPex, Avalon, Innosilicon,
Lucky Miner and their PSUs). Opened from the Troubleshoot drawer, from Details → Board test points, or with the
"Repair library" quick question. Searchable by brand / model / symptom, with a fault-code lookup. All text comes from
nk_repairkb (Swarm Hub's own wording) through GET /api/nk/repairkb; reference links open the publisher's pages."""
from __future__ import annotations

RKB_CSS = r"""
.rkb-top{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:8px}
.rkb-top input{min-width:200px;flex:1}
.rkb-list{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 10px}
.rkb-fam{border:1px solid var(--border,#444);border-radius:8px;padding:4px 8px;font-size:.8rem;cursor:pointer;background:transparent;color:inherit}
.rkb-fam.on{border-color:var(--accent,#4aa3ff)}
.rkb-sec{margin:8px 0}
.rkb-sec h5{margin:0 0 4px;font-size:.88rem}
.rkb-sec ul,.rkb-sec ol{margin:2px 0 0 18px;padding:0;font-size:.84rem}
.rkb-code{border-bottom:1px solid var(--border,#333);padding:3px 0;font-size:.82rem}
.rkb-links a{display:block;font-size:.82rem;margin:2px 0}
.rkb-brand{margin:2px 0}.rkb-brand summary{cursor:pointer;font-size:.85rem}
"""

RKB_QUICK_HTML = """      <button class="icon-btn" type="button" onclick="nkRkbOpen('')">Repair library</button>
"""

RKB_MODAL_HTML = r"""
<div class="nk110-modal" id="nkRkbModal" hidden onclick="if (event.target === this) nkRkbClose()">
  <div class="nk110-dlg" role="dialog" aria-modal="true" aria-labelledby="nkRkbTitle" style="width:min(1000px,96vw)">
    <div class="nk110-head"><h2 id="nkRkbTitle">Repair library</h2><button class="icon-btn" type="button" onclick="nkRkbClose()">Close</button></div>
    <div class="nk110-body" id="nkRkbBody"></div>
  </div>
</div>

"""

RKB_JS = r"""
// ---- v1.19.1: built-in Repair library ----
const NKRKB = {cat: null, fam: "", view: null, q: "", hits: null, codes: null, arts: null};
function nkRkbClose() { $("nkRkbModal").hidden = true; }
async function nkRkbOpen(fid, device) {
  $("nkRkbModal").hidden = false;
  try {
    if (!NKRKB.cat) NKRKB.cat = await api("/api/nk/repairkb");
    if (!fid && device) {
      try { const c = await api("/api/nk/repairkb?device=" + encodeURIComponent(device)); fid = (c.device_families || [])[0] || ""; } catch (_) {}
    }
    NKRKB.fam = fid || NKRKB.fam || ""; NKRKB.hits = null; NKRKB.codes = null;
    if (NKRKB.fam) NKRKB.view = (await api("/api/nk/repairkb?family=" + encodeURIComponent(NKRKB.fam))).family;
    nkRkbRender();
  } catch (e) { $("nkRkbBody").innerHTML = `<div class="mh-ts-note">The repair library is not available: ${esc(e.message)}</div>`; }
}
async function nkRkbPick(fid) {
  NKRKB.fam = fid; NKRKB.hits = null; NKRKB.codes = null;
  try { NKRKB.view = (await api("/api/nk/repairkb?family=" + encodeURIComponent(fid))).family; } catch (e) { NKRKB.view = null; }
  nkRkbRender();
}
async function nkRkbSearch() {
  const q = ($("nkRkbQ") || {}).value || ""; NKRKB.q = q;
  if (!q.trim()) { NKRKB.hits = null; NKRKB.codes = null; NKRKB.arts = null; nkRkbRender(); return; }
  try { const r = await api("/api/nk/repairkb?q=" + encodeURIComponent(q)); NKRKB.hits = r.results || []; NKRKB.codes = r.codes || []; NKRKB.arts = (r.articles || []).concat(r.revolve_articles || []); } catch (e) { NKRKB.hits = []; NKRKB.codes = []; }
  nkRkbRender();
}
function nkRkbLink(s) { return `<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.title)}</a>`; }
function nkRkbLinks(ls) { return (ls || []).map(l => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.title)}</a>`).join(" · "); }
function nkRkbConf(c) { return `<span class="mh-tp-o o-community">${esc(c)}</span>`; }
function nkRkbSensor(sc) {
  let h = `<div class="rkb-sec"><h5>Temperature-sensor circuit</h5><div class="nk-tiny">${esc(sc.note)}</div>`;
  h += `<details open><summary>Sensor ICs (datasheet facts)</summary><table class="mh-tp-tbl"><thead><tr><th>Part</th><th>Measures</th><th>Pins</th><th>I2C address</th><th>Supply</th><th>Seen on / confidence / sources</th></tr></thead><tbody>`
    + (sc.ics || []).map(i => `<tr><td>${esc(i.part)}</td><td>${esc(i.measures)}</td><td>${esc(i.pins)}</td><td>${esc(i.address)}</td><td>${esc(i.supply)}</td><td>${esc(i.used_on)} ${nkRkbConf(i.confidence)}<div class="nk-tiny">${nkRkbLinks(i.links)}</div></td></tr>`).join("") + `</tbody></table></details>`;
  h += `<details open><summary>Bus path and supply</summary>` + (sc.paths || []).concat(sc.supply || []).map(p => `<div class="mh-ts-step"><h5>${esc(p.name || "Sensor supply")} ${nkRkbConf(p.confidence)}</h5><div>${esc(p.text)}</div><div class="nk-tiny">${nkRkbLinks(p.links)}</div></div>`).join("") + `</details>`;
  h += `<details><summary>How firmware reads the sensors</summary>` + (sc.firmware || []).map(f => `<div class="mh-ts-step"><h5>${esc(f.who)} ${nkRkbConf(f.confidence)}</h5><div>${esc(f.text)}</div><div class="nk-tiny">${nkRkbLinks(f.links)}</div></div>`).join("") + `</details>`;
  if ((sc.variants || []).length) {
    h += `<details open><summary>Per-model layout</summary><table class="mh-tp-tbl"><thead><tr><th>Model</th><th>Sensors</th><th>Part</th><th>Designators</th><th>Bus</th><th>Notes / confidence / sources</th></tr></thead><tbody>`
      + sc.variants.map(x => `<tr><td>${esc(x.model)}</td><td>${esc(x.count)}, ${esc(x.where)}</td><td>${esc(x.ic)}</td><td>${esc(x.designators)}</td><td>${esc(x.bus)}</td><td>${esc(x.note)} ${nkRkbConf(x.confidence)}<div class="nk-tiny">${nkRkbLinks(x.links)}</div></td></tr>`).join("") + `</tbody></table>`;
    if (sc.xp_vs_kpro) h += `<div class="nk-tiny">${esc(sc.xp_vs_kpro)}</div>`;
    h += `</details>`;
  }
  h += `<details><summary>Sensor fault workflow</summary><ol>${(sc.workflow || []).map(s => `<li>${esc(s)}</li>`).join("")}</ol></details>`;
  h += `<details><summary>Log lines and codes</summary>` + (sc.log || []).map(x => `<div class="rkb-code"><b>${esc(x.line)}</b> ${nkRkbConf(x.confidence)}: ${esc(x.meaning)} <span class="nk-tiny">${nkRkbLinks(x.links)}</span></div>`).join("") + `</details>`;
  h += `<details><summary>Where sources disagree</summary>` + (sc.conflicts || []).map(c => `<div class="mh-ts-step"><h5>${esc(c.topic)} ${nkRkbConf("conflicting")}</h5><div>${esc(c.text)}</div><div class="nk-tiny">${nkRkbLinks(c.links)}</div></div>`).join("") + `</details>`;
  h += `<details><summary>Not verified / gaps</summary><ul>${(sc.unverified || []).map(u => `<li>${esc(u)}</li>`).join("")}</ul></details></div>`;
  return h;
}
function nkRkbRender() {
  const cat = NKRKB.cat || {families: []};
  const fams = (NKRKB.hits !== null ? NKRKB.hits : cat.families);
  let h = `<div class="rkb-top"><input id="nkRkbQ" type="search" placeholder="Search a brand, model, symptom, log line or fault code (e.g. KS3, S9 hydro, chips missing, 530, ERROR_FAN_LOST)" value="${esc(NKRKB.q)}" onkeydown="if (event.key === 'Enter') nkRkbSearch()">`
    + `<button class="icon-btn" type="button" onclick="nkRkbSearch()">Search</button></div>`;
  h += `<div class="nk-tiny">${esc(cat.note || "")}</div>`;
  if (NKRKB.codes && NKRKB.codes.length) {
    h += `<div class="rkb-sec"><h5>Fault codes</h5>` + NKRKB.codes.map(c => `<div class="rkb-code"><b>${esc(c.brand)} ${esc(c.code)}</b>: ${esc(c.meaning)}. ${esc(c.action)} <a href="${esc(c.source_url)}" target="_blank" rel="noopener noreferrer">source</a> <button class="icon-btn" type="button" onclick="nkRkbPick('${esc(c.family)}')">Open</button></div>`).join("") + `</div>`;
  }
  // brand -> family grouping (collapsed per brand unless searching or the brand holds the open family)
  if (!fams.length) h += '<div class="rkb-list"><span class="nk-tiny">Nothing found.</span></div>';
  const order = (cat.brands || []).concat([...new Set(fams.map(f => f.brand))].filter(b => !(cat.brands || []).includes(b)));
  for (const b of order) {
    const fb = fams.filter(f => f.brand === b);
    if (!fb.length) continue;
    const open = NKRKB.hits !== null || fb.some(f => f.id === NKRKB.fam);
    h += `<details class="rkb-brand"${open ? " open" : ""}><summary><b>${esc(b)}</b> <span class="nk-tiny">(${fb.length})</span></summary><div class="rkb-list">`
      + fb.map(f => `<button type="button" class="rkb-fam${f.id === NKRKB.fam ? " on" : ""}" onclick="nkRkbPick('${esc(f.id)}')">${esc(f.name)}</button>`).join("") + `</div></details>`;
  }
  const nkRkbPubs = [["Zeus Mining", "Zeus Mining pages"], ["Revolve Labs", "Revolve Labs resources"]];
  for (const [pub, label] of nkRkbPubs) {
    const arts = (NKRKB.arts || []).filter(a => (a.publisher === "Revolve Labs" ? "Revolve Labs" : "Zeus Mining") === pub);
    if (arts.length) h += `<details class="rkb-sec rkb-links" open><summary><b>${label} (${arts.length})</b></summary>` + arts.map(a => `<a href="${esc(a.url)}" target="_blank" rel="noopener noreferrer">${esc(a.title)}</a> <span class="nk-tiny">${esc(a.kind)}</span>`).join("") + `</details>`;
  }
  const v = NKRKB.view;
  if (v && v.id === NKRKB.fam) {
    h += `<div class="nk110-box"><h4>${esc(v.name)}</h4><div class="rkb-sec">${esc(v.overview)}</div>`;
    if ((v.safety || []).length) h += `<div class="mh-ts-safety"><b>Safety first</b><ul>${v.safety.map(s => `<li>${esc(s)}</li>`).join("")}</ul></div>`;
    h += `<div class="mh-ts-note">${esc(v.note || "")}</div>`;
    if ((v.facts || []).length) h += `<div class="rkb-sec"><h5>Reference facts</h5><table class="mh-tp-tbl"><thead><tr><th>Item</th><th>Value</th><th>Confidence / source</th></tr></thead><tbody>`
      + v.facts.map(x => `<tr><td>${esc(x.item)}</td><td>${esc(x.value)}</td><td><span class="mh-tp-o o-community">${esc(x.confidence)}</span> <a href="${esc(x.source_url)}" target="_blank" rel="noopener noreferrer">${esc(x.source_title)}</a></td></tr>`).join("") + `</tbody></table></div>`;
    if ((v.signal_flow || []).length) h += `<div class="rkb-sec"><h5>Signal chain</h5><ul>${v.signal_flow.map(s => `<li>${esc(s)}</li>`).join("")}</ul></div>`;
    if ((v.symptoms || []).length) h += `<div class="rkb-sec"><h5>Symptoms → causes → steps</h5>` + v.symptoms.map(s => `<div class="mh-ts-step"><h5>${esc(s.symptom)}${(s.codes || []).length ? ` <span class="nk-tiny">(${esc(s.codes.join(", "))})</span>` : ""}</h5><div class="nk-tiny">Likely causes: ${esc(s.causes.join("; "))}</div><ul>${s.steps.map(t => `<li>${esc(t)}</li>`).join("")}</ul></div>`).join("") + `</div>`;
    h += `<div class="rkb-sec"><h5>Fault-isolation workflow</h5><ol>${(v.workflow || []).map(s => `<li>${esc(s)}</li>`).join("")}</ol></div>`;
    if (v.sensor_circuit) h += nkRkbSensor(v.sensor_circuit);
    if ((v.codes || []).length) h += `<div class="rkb-sec"><h5>Fault codes (${v.codes.length})</h5>` + v.codes.map(c => `<div class="rkb-code"><b>${esc(c.code)}</b>: ${esc(c.meaning)}. ${esc(c.action)}</div>`).join("") + `</div>`;
    if ((v.gaps || []).length) h += `<div class="mh-ts-note">Gaps: ${esc(v.gaps.join(" "))}</div>`;
    h += `<div class="rkb-sec rkb-links"><h5>Full manuals and diagrams</h5>${(v.links || []).map(nkRkbLink).join("")}</div>`;
    for (const [pub, label] of [["Zeus Mining", "More Zeus Mining pages"], ["Revolve Labs", "Revolve Labs resources"]]) {
      const arts = (v.articles || []).filter(a => (a.publisher === "Revolve Labs" ? "Revolve Labs" : "Zeus Mining") === pub);
      if (arts.length) h += `<details class="rkb-sec rkb-links"><summary><b>${label} (${arts.length})</b></summary>${arts.map(a => nkRkbLink(a)).join("")}</details>`;
    }
    h += `</div>`;
  } else if (!NKRKB.hits) {
    h += `<div class="rkb-sec rkb-links"><h5>Publisher indexes</h5>${(cat.index_links || []).map(nkRkbLink).join("")}</div>`;
  }
  $("nkRkbBody").innerHTML = h;
}
"""


def inject_rkb(html: str) -> str:
    """Apply the Repair library UI on top of the v1.19.1 dashboard HTML."""
    def rep(old: str, new: str, count: int = 1) -> None:
        nonlocal html
        if html.count(old) != count:
            raise RuntimeError(f"repair library injection point found {html.count(old)} times, expected {count}: {old[:70]!r}")
        html = html.replace(old, new)

    rep("</style>", RKB_CSS + "</style>")
    # Troubleshoot drawer: a "Repair library" button next to "Board test points"
    rep("""nk110OpenDetails('${esc(name).replace(/'/g, "\\\\'")}', 'testpoints')">Board test points</button>`""",
        """nk110OpenDetails('${esc(name).replace(/'/g, "\\\\'")}', 'testpoints')">Board test points</button>`"""
        """ + `<button class="icon-btn" type="button" onclick="nkRkbOpen('', '${esc(name).replace(/'/g, "\\\\'")}')">Repair library</button>`""")
    # Board test points tab: a "Repair library" button in its header
    rep("""return `<div class="nk110-box"><h4>Board test points</h4>""",
        """return `<div class="nk110-box"><h4>Board test points <button class="icon-btn" type="button" onclick="nkRkbOpen('', '${esc(name).replace(/'/g, "\\\\'")}')">Repair library</button></h4>""")
    # quick question chip
    rep("""onclick="nk11816Quick('troubleshoot', this.textContent)">Troubleshoot a machine</button>\n""",
        """onclick="nk11816Quick('troubleshoot', this.textContent)">Troubleshoot a machine</button>\n""" + RKB_QUICK_HTML)
    rep('<div class="nk-ctx-menu" id="nkCtxMenu" hidden>', RKB_MODAL_HTML.lstrip("\n") + '<div class="nk-ctx-menu" id="nkCtxMenu" hidden>')
    rep("\nrefresh();\nsetInterval(refresh, 3000);\n</script>", RKB_JS + "\nrefresh();\nsetInterval(refresh, 3000);\n</script>")
    return html
