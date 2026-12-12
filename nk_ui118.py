"""Swarm Hub v1.18.0 dashboard additions: the mining pool on each node (ckpool), found automatically.

Node cards show the workers connected to the pool that uses the node and their total hashrate, users,
shares, best share, round progress and blocks found, plus how the pool was found ("Auto-detected from container
ckpool") or what to set when it wasn't. Settings > Node Monitoring gets a "Pool log folder" field per node for
when detection can't find it."""

from __future__ import annotations

NK118_FORM_HTML = r"""
            <div class="field nk-nd-bitcoind" style="grid-column:1/-1"><label>Pool log folder (optional: the pool on this node is found automatically)</label><input id="nk_nd_pool_dir" type="text" maxlength="400" placeholder="blank = automatic (Docker / usual folders), or e.g. C:\ckpool\logs or /home/me/ckpool/logs"></div>"""

NK118_FORM_CHECK = r"""
            <label class="field-check nk-nd-bitcoind"><input type="checkbox" id="nk_nd_pool_auto" checked><span>Find the mining pool (ckpool) on this node</span></label>"""

NK118_SETTINGS_CHECK = r"""
          <label class="field-check"><input type="checkbox" id="nk_nd_pools"><span>Show the mining pool on each node (workers, hashrate)</span></label>"""

NK118_CSS = r"""
.nk-node-pool{margin-top:6px;padding-top:5px;border-top:1px dashed var(--border,#333)}
.nk-node-pool .nk-pool-head{font-size:.78rem;font-weight:600;margin-bottom:2px}
.nk-node-pool .nk-pool-src{font-size:.7rem;color:var(--muted)}
.nk-node-pool .nk-pool-miss{font-size:.72rem;color:var(--muted)}
.nk-node-pool details{font-size:.74rem;margin-top:3px}
.nk-node-pool table{width:100%;border-collapse:collapse;font-size:.72rem}
.nk-node-pool td{padding:1px 4px 1px 0}
.nk-node-pool td.r{text-align:right;white-space:nowrap}
.nk-node-pool .idle{color:var(--muted)}
"""

NK118_JS = r"""
/* ================= Swarm Hub v1.18.0: the mining pool on each node ================= */
function nk118Hs(v) { if (v == null || !isFinite(v)) return ""; const u = [["EH/s",1e18],["PH/s",1e15],["TH/s",1e12],["GH/s",1e9],["MH/s",1e6],["kH/s",1e3]];
  for (const [s, m] of u) if (v >= m) return (v / m).toFixed(2) + " " + s; return Math.round(v) + " H/s"; }
function nk118Num(v) { if (v == null) return null; const a = Math.abs(v); return a >= 1e12 ? (v/1e12).toFixed(2)+"T" : a >= 1e9 ? (v/1e9).toFixed(2)+"G" : a >= 1e6 ? (v/1e6).toFixed(2)+"M" : a >= 1e3 ? (v/1e3).toFixed(1)+"k" : String(Math.round(v)); }
function nk118Ago(ts) { if (!ts) return ""; const s = Math.max(0, Date.now() / 1000 - ts); return s < 90 ? Math.round(s) + " s ago" : s < 5400 ? Math.round(s / 60) + " min ago" : s < 172800 ? Math.round(s / 3600) + " h ago" : Math.round(s / 86400) + " d ago"; }
function nk118LogRows(m) {
  const d = m.debug_log; if (!d) return [];
  return [["debug.log", d.log_size_mb != null ? (d.log_size_mb < 0.1 ? "< 0.1 MB" : d.log_size_mb + " MB") + (d.log_warnings ? ` · ${d.log_warnings} warning${d.log_warnings === 1 ? "" : "s"} lately` : "") : null],
    ["dbcache", d.cache_mib != null ? d.cache_mib + " MiB used" : null]];
}
function nk118Pool(n) {
  const p = n.pool; if (!p) return "";
  if (!p.found) return `<div class="nk-node-pool"><div class="nk-pool-head">Mining on this node</div><div class="nk-pool-miss">Pool not found: ${esc(p.message || "")}</div></div>`;
  const hr = p.hashrate || {}, act = p.workers_active, wl = p.workers_listed;
  const wtxt = p.workers != null ? `${p.workers}${act != null ? ` (${act} active)` : ""}` : (wl != null ? String(wl) : null);
  const rows = [["Workers", wtxt], ["Hashrate", p.hashrate_text || nk118Hs(p.hashrate_hs) || "0 H/s"],
    ["1 h / 1 day", (hr["1hr"] != null || hr["1d"] != null) ? `${nk118Hs(hr["1hr"]) || "–"} / ${nk118Hs(hr["1d"]) || "–"}` : null],
    ["Users", p.users], ["Idle / gone", (p.idle != null || p.disconnected != null) ? `${p.idle ?? 0} / ${p.disconnected ?? 0}` : null],
    ["Shares/s", p.sps1m], ["Accepted / rejected", p.accepted != null ? `${nk118Num(p.accepted)} / ${nk118Num(p.rejected ?? 0)}` : null],
    ["Best share", nk118Num(p.bestshare), "mh-best"], ["Round", p.round_pct != null ? p.round_pct + " % of network difficulty" : null],
    ["Blocks found", p.blocks_found ? `${p.blocks_found}${p.last_block_height ? " (last " + p.last_block_height + ", " + p.last_block_time + ")" : ""}` : null],
    ["Pool updated", p.age_sec != null ? (p.stale ? "⚠ " : "") + nk118Ago(Date.now() / 1000 - p.age_sec) : null]];
  let list = "";
  const users = p.user_list || [];
  if (users.length) {
    const tr = [];
    for (const u of users) for (const w of (u.worker_list || [])) tr.push(`<tr class="${w.active ? "" : "idle"}"><td>${esc(users.length > 1 ? u.user + " · " : "")}${esc(w.name)}</td><td class="r">${esc(nk118Hs(w.hashrate_5m) || "0")}</td><td class="r">${esc(nk118Ago(w.lastshare))}</td></tr>`);
    if (tr.length) list = `<details><summary>${tr.length} worker${tr.length === 1 ? "" : "s"}</summary><table>${tr.join("")}</table></details>`;
  }
  return `<div class="nk-node-pool"><div class="nk-pool-head">Mining on this node</div>${nk117Kv(rows)}${list}<div class="nk-pool-src">${esc(p.detected || "")}</div></div>`;
}
"""


def inject118(html: str) -> str:
    """Apply the v1.18.0 UI on top of the v1.17.1 dashboard HTML."""
    def rep(old: str, new: str, count: int = 1) -> None:
        nonlocal html
        if old not in html:
            raise RuntimeError(f"v1.18.0 dashboard injection point missing: {old[:70]!r}")
        html = html.replace(old, new, count)

    cookie = '<input id="nk_nd_cookie_path" type="text" maxlength="400" placeholder="~/.bitcoin/.cookie"></div>'
    rep(cookie, cookie + NK118_FORM_HTML)
    on = '<label class="field-check"><input type="checkbox" id="nk_nd_on" checked><span>Enabled</span></label>'
    rep(on, on + NK118_FORM_CHECK)
    um = '<label class="field-check" id="nk_nd_umbrel_wrap"><input type="checkbox" id="nk_nd_umbrel"><span>Use the Umbrel Bitcoin / Electrs apps when found</span></label>'
    rep(um, um + NK118_SETTINGS_CHECK)
    rep("</style>", NK118_CSS + "</style>")
    # node card: the pool block before the alerts and the time
    rep('    ${n.ok === false ? `<div class="nk-node-alert">${esc(n.error || "not answering")}</div>` : nk117Kv(rows)}\n',
        '    ${n.ok === false ? `<div class="nk-node-alert">${esc(n.error || "not answering")}</div>` : nk117Kv(rows)}\n    ${nk118Pool(n)}\n')
    # form: save / edit / clear the pool fields
    rep('tls_insecure: $("nk_nd_insecure").checked, enabled: $("nk_nd_on").checked};',
        'tls_insecure: $("nk_nd_insecure").checked, enabled: $("nk_nd_on").checked,\n             pool_dir: $("nk_nd_pool_dir").value.trim(), pool_auto: $("nk_nd_pool_auto").checked};')
    rep('$("nk_nd_insecure").checked = n.tls_insecure !== false; $("nk_nd_on").checked = n.enabled !== false;',
        '$("nk_nd_insecure").checked = n.tls_insecure !== false; $("nk_nd_on").checked = n.enabled !== false;\n  $("nk_nd_pool_dir").value = n.pool_dir || ""; $("nk_nd_pool_auto").checked = n.pool_auto !== false;')
    rep('$("nk_nd_https").checked = false; $("nk_nd_ssl").checked = false; $("nk_nd_insecure").checked = true; $("nk_nd_on").checked = true;',
        '$("nk_nd_https").checked = false; $("nk_nd_ssl").checked = false; $("nk_nd_insecure").checked = true; $("nk_nd_on").checked = true;\n  $("nk_nd_pool_dir").value = ""; $("nk_nd_pool_auto").checked = true;')
    rep('${n.has_rune ? " · rune saved" : ""}</div></div>',
        '${n.has_rune ? " · rune saved" : ""}${n.pool_dir ? " · pool folder set" : ""}</div></div>')
    # settings: the "show the pool" switch
    rep('use_umbrel: $("nk_nd_umbrel").checked,', 'use_umbrel: $("nk_nd_umbrel").checked, pool_stats: $("nk_nd_pools").checked,')
    rep('$("nk_nd_disk").value = s.disk_path || "";', '$("nk_nd_disk").value = s.disk_path || ""; $("nk_nd_pools").checked = s.pool_stats !== false;')
    rep('    ["On disk", m.size_on_disk_gb != null ? m.size_on_disk_gb + " GB" + (m.pruned ? " (pruned)" : "") : null], ["Version", m.version]];',
        '    ["On disk", m.size_on_disk_gb != null ? m.size_on_disk_gb + " GB" + (m.pruned ? " (pruned)" : "") : null], ["Version", m.version]].concat(nk118LogRows(m));')
    rep("\nrefresh();\nsetInterval(refresh, 3000);\n</script>", NK118_JS + "\nrefresh();\nsetInterval(refresh, 3000);\n</script>")
    return html
