"""v1.18.1.7 dashboard additions: the "Fleet health" panel (nodes, solo pool work, disks, internet check, early
warnings, power cost, solo odds, coin suggestions, firmware, weekly summary), Settings > Fleet health & extras,
the Braiins Pool token field, and the Repair log tab in Details. Everything shown is computed by Swarm Hub."""
from __future__ import annotations

NK11817_CSS = r"""
.mh-fh-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(380px,100%),1fr));gap:8px}
.mh-fh-box{border:1px solid var(--border,#333);border-radius:8px;padding:8px 10px;font-size:.85rem}
.mh-fh-box h4{margin:0 0 4px}
.mh-fh-tbl{width:100%;border-collapse:collapse;font-size:.82rem}
.mh-fh-tbl th,.mh-fh-tbl td{padding:2px 4px;border-bottom:1px solid var(--border,#333);text-align:left;vertical-align:top}
.mh-fh-warn{color:var(--warn,#d9a400)}
.mh-fh-bad{color:var(--bad,#e5534b)}
.mh-fh-ok{color:var(--ok,#3fb950)}
.nk-badge.early{border-color:#d9a400;color:#d9a400}
.mh-rep-row{display:flex;gap:6px;align-items:flex-start;margin:3px 0;font-size:.85rem}
.mh-rep-row .mh-rep-txt{flex:1}
.mh-rep-form{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:6px}
.mh-rep-form input[type=text]{flex:1;min-width:200px}
"""

NK11817_PANEL_HTML = r"""
  <section class="nk-panel" id="mhFleetHealth">
    <div class="nk-panel-head"><h2>Fleet health</h2><span class="nk-tiny" id="mhFhNote">Computed by Swarm Hub from its own readings; nothing here changes a machine.</span>
      <button class="icon-btn" type="button" onclick="nk11817Recheck()" style="margin-left:auto">Re-check</button>
      <button class="icon-btn" type="button" onclick="nk11816Open && nk11816Open('nkSetOps')">Settings</button></div>
    <div class="mh-fh-grid" id="mhFhBody"></div>
  </section>
"""

NK11817_SETTINGS_HTML = r"""
      <div class="settings-box nk-set" id="nkSetOps">
        <h3>Fleet health &amp; extras</h3>
        <div class="mini-note">Everything here is optional. Anything that sends a notification or contacts the internet is off until you turn it on. Swarm Hub never changes a machine or a pool because of these checks.</div>
        <h4 style="margin:10px 0 4px">Early hardware warnings</h4>
        <div class="nk-row">
          <label class="field-check"><input type="checkbox" id="mh_ops_early" checked><span>Watch slow trends (shown on the card and the Fleet health panel)</span></label>
          <label class="field-check"><input type="checkbox" id="mh_ops_early_notify"><span>Also send them as notifications (once a day per warning)</span></label>
        </div>
        <div class="pool-grid">
          <div class="field"><label>Chip / board warmer by (°C)</label><input id="mh_ops_temp_rise" type="number" min="1" max="30" step="0.5" placeholder="4"></div>
          <div class="field"><label>Fans faster by (%)</label><input id="mh_ops_fan_rise" type="number" min="3" max="100" placeholder="12"></div>
          <div class="field"><label>VR warmer by (°C, Axes)</label><input id="mh_ops_vr_rise" type="number" min="1" max="30" step="0.5" placeholder="5"></div>
          <div class="field"><label>Error / reject rate × usual</label><input id="mh_ops_err_ratio" type="number" min="1.2" max="20" step="0.1" placeholder="2"></div>
          <div class="field"><label>One hashboard down by (%)</label><input id="mh_ops_board_drop" type="number" min="5" max="80" placeholder="15"></div>
        </div>
        <div class="mini-note">Compares the last 24 hours with the week before, only at the same clock. Hours capped by a time-of-use or quiet window, the first 30 minutes after a start and pool switches / restarts are left out. Needs about two days of readings before it says anything.</div>
        <h4 style="margin:10px 0 4px">Node disks &amp; solo pool work</h4>
        <div class="nk-row">
          <label class="field-check"><input type="checkbox" id="mh_ops_disk"><span>Warn about low disk space</span></label>
          <label class="field-check"><input type="checkbox" id="mh_ops_sysdrive" checked><span>Include the system drive</span></label>
        </div>
        <div class="pool-grid">
          <div class="field" style="grid-column:1/-1"><label>Folders holding node data (one per line; on this computer or a mapped drive)</label><textarea id="mh_ops_disk_paths" rows="2" maxlength="2000" placeholder="D:\Bitcoin&#10;E:\eCash"></textarea></div>
          <div class="field"><label>Warn below (% free)</label><input id="mh_ops_disk_pct" type="number" min="1" max="50" placeholder="10"></div>
          <div class="field"><label>or below (GB free)</label><input id="mh_ops_disk_gb" type="number" min="0" max="10000" placeholder="20"></div>
          <div class="field"><label>Solo pool stale after (min without new work)</label><input id="mh_ops_stale_min" type="number" min="3" max="240" placeholder="15"></div>
        </div>
        <div class="mini-note">Node sync, height vs headers and peers come from Settings &gt; Node Monitoring (its RPC login stays on this computer). The solo-pool check reads the ckpool log Node Monitoring already finds.</div>
        <h4 style="margin:10px 0 4px">Electricity price (time-of-use)</h4>
        <div class="nk-row"><label class="field-check"><input type="checkbox" id="mh_ops_tou"><span>Use peak / off-peak prices for the cost per day</span></label>
          <label class="field-check"><input type="checkbox" id="mh_ops_tou_sched" checked><span>Peak hours = my Time-of-Use Schedule windows (when none are listed below)</span></label></div>
        <div class="pool-grid">
          <div class="field"><label>Peak price per kWh</label><input id="mh_ops_peak" type="number" min="0" max="100" step="0.001" placeholder="empty"></div>
          <div class="field"><label>Off-peak price per kWh</label><input id="mh_ops_off" type="number" min="0" max="100" step="0.001" placeholder="empty"></div>
          <div class="field" style="grid-column:1/-1"><label>Peak hours (one per line, e.g. "Mon-Fri 16:00-21:00")</label><textarea id="mh_ops_peak_win" rows="2" maxlength="600" placeholder="Mon-Fri 16:00-21:00"></textarea></div>
        </div>
        <div class="mini-note">Empty = the flat rate in Power Cost &amp; Profit. The currency is the one set there.</div>
        <h4 style="margin:10px 0 4px">Solo odds from HeliosPool</h4>
        <div class="nk-row">
          <label class="field-check"><input type="checkbox" id="mh_ops_helios"><span>Use HeliosPool's network difficulty for the odds</span></label>
          <label class="field-check"><input type="checkbox" id="mh_ops_suggest"><span>Suggest the SHA-256 coin with the best solo odds for each Bitaxe</span></label>
        </div>
        <div class="mini-note">Reads only HeliosPool's public pool-wide status (pool.status, every 15 min); never your address or worker. Suggestions compare odds only (coin value and rewards differ) and never switch a machine.</div>
        <h4 style="margin:10px 0 4px">Internet check</h4>
        <div class="nk-row">
          <label class="field-check"><input type="checkbox" id="mh_ops_wan"><span>Tell an internet outage apart from pool problems</span></label>
          <label class="field-check"><input type="checkbox" id="mh_ops_wan_group" checked><span>Hold back machine / pool alerts while the internet is down (listed once when it's back)</span></label>
        </div>
        <div class="pool-grid">
          <div class="field"><label>Router address (blank = find it)</label><input id="mh_ops_gw" type="text" maxlength="120" placeholder="automatic"></div>
          <div class="field"><label>Internet test hosts (host:port)</label><input id="mh_ops_hosts" type="text" maxlength="300" placeholder="1.1.1.1:443 8.8.8.8:443 9.9.9.9:443"></div>
          <div class="field"><label>Check every (s)</label><input id="mh_ops_wan_iv" type="number" min="10" max="600" placeholder="30"></div>
          <div class="field"><label>Failed checks before "down"</label><input id="mh_ops_wan_fails" type="number" min="1" max="20" placeholder="3"></div>
        </div>
        <h4 style="margin:10px 0 4px">Weekly summary</h4>
        <div class="nk-row">
          <label class="field-check"><input type="checkbox" id="mh_ops_weekly"><span>Send it as a notification</span></label>
          <label class="field-check"><input type="checkbox" id="mh_ops_weekly_ai"><span>Let the AI helper add one short line (numbers stay Swarm Hub's)</span></label>
        </div>
        <div class="pool-grid">
          <div class="field"><label>Day</label><select id="mh_ops_weekly_day"><option value="0">Monday</option><option value="1">Tuesday</option><option value="2">Wednesday</option><option value="3">Thursday</option><option value="4">Friday</option><option value="5">Saturday</option><option value="6">Sunday</option></select></div>
          <div class="field"><label>Time</label><input id="mh_ops_weekly_time" type="time" value="09:00"></div>
        </div>
        <h4 style="margin:10px 0 4px">Scheduled backups</h4>
        <div class="nk-row"><label class="field-check"><input type="checkbox" id="mh_ops_backup"><span>Back up the settings automatically</span></label></div>
        <div class="pool-grid">
          <div class="field"><label>Every (days)</label><input id="mh_ops_backup_days" type="number" min="1" max="90" placeholder="7"></div>
          <div class="field"><label>Keep the newest</label><input id="mh_ops_backup_keep" type="number" min="1" max="100" placeholder="8"></div>
        </div>
        <div class="mini-note">Saved in the userdata\backups folder on this computer, without passwords, API keys or tokens (restore one with Backup &amp; Restore). Passwords are only in a backup you export yourself with "include passwords".</div>
        <div id="mhOpsBackups" class="mini-note"></div>
        <div class="row-actions"><button class="add-btn" type="button" onclick="nk11817SaveOps()">Save</button><button class="icon-btn" type="button" onclick="nk11817BackupNow()">Back up now</button><button class="icon-btn" type="button" onclick="nk11817WanCheck()">Check internet now</button><button class="icon-btn" type="button" onclick="nk11817WeeklySend()">Send weekly summary now</button></div>
        <div class="mini-note" id="mhOpsNote"></div>
      </div>
"""

NK11817_BRAIINS_HTML = r"""
        <h4 style="margin:10px 0 4px">Braiins Pool</h4>
        <div class="mini-note">Braiins Pool shows stats only with a read-only token: on pool.braiins.com open Settings &gt; Access profiles, create a read-only profile and copy its token. It is stored on this computer only (never shown again, never in exports, logs or backups) and sent only to pool.braiins.com. Machines whose stratum host is *.braiins.com are matched automatically.</div>
        <div class="pool-grid"><div class="field"><label>Read-only token <span class="nk-tiny" id="mhBraiinsHas"></span></label><input id="mh_braiins_token" type="password" maxlength="200" autocomplete="off" placeholder="paste the token"></div></div>
        <div class="row-actions"><button class="add-btn" type="button" onclick="nk11817BraiinsSave(false)">Save token</button><button class="icon-btn" type="button" onclick="nk11817BraiinsSave(true)">Remove token</button></div>
        <div class="mini-note" id="mhBraiinsNote"></div>
"""

NK11817_JS = r"""
// ---- v1.18.1.7: fleet health, extras settings, Braiins token, repair log ----
const NK11817 = {filled: false, repairs: {}, repLoading: {}};
function nk11817Fmt(v, d) { return (v === null || v === undefined || isNaN(Number(v))) ? "–" : Number(v).toFixed(d); }
function nk11817Days(d) { if (d == null) return "–"; if (d < 1 / 24) return (d * 1440).toFixed(0) + " min"; if (d < 2) return (d * 24).toFixed(1) + " h"; if (d < 730) return d.toFixed(0) + " days"; return (d / 365).toFixed(0) + " years"; }
function nk11817Pct(p) { if (p == null) return "–"; p *= 100; return p >= 10 ? p.toFixed(0) + " %" : (p >= 0.1 ? p.toFixed(2) + " %" : (p >= 0.0001 ? p.toFixed(4) + " %" : "<0.0001 %")); }
function nk11817Ago(ts) { if (!ts) return ""; const s = Date.now() / 1000 - ts; return s < 90 ? "just now" : (s < 5400 ? Math.round(s / 60) + " min ago" : Math.round(s / 3600) + " h ago"); }
function nk11817EarlyBadge(ex, name) {
  const ops = ((typeof lastStatus !== "undefined" && lastStatus && lastStatus.nk) || {}).ops || {}; const m = (ops.machines || []).find(x => x.name === name);
  if (!m || !(m.early || []).length) return "";
  return `<span class="nk-badge early" title="${esc(m.early.map(w => w.title + ": " + w.message).join("\n"))}">Early warning${m.early.length > 1 ? "s (" + m.early.length + ")" : ""}</span>`;
}
function nk11817Render(data) {
  const nk = data && data.nk; if (!nk) return;
  if (nk.settings && nk.settings.ops) nk11817Fill(nk.settings.ops);
  if ($("mhBraiinsHas")) $("mhBraiinsHas").textContent = (nk.ops || {}).braiins_token ? "(a token is saved)" : "(none saved)";
  const ops = nk.ops || {}, body = $("mhFhBody"); if (!body) return;
  if (ops.error) { body.innerHTML = `<div class="mini-note">Fleet health is not available (${esc(ops.error)}).</div>`; return; }
  const cur = ops.currency || "";
  const boxes = [];
  // internet
  const w = ops.wan || {};
  if (w.enabled) {
    const st = w.state === "up" ? `<span class="mh-fh-ok">Internet OK</span>` : (w.state === "wan_down" ? `<span class="mh-fh-bad">Internet down</span>` : (w.state === "lan_down" ? `<span class="mh-fh-bad">Local network down</span>` : "checking…"));
    boxes.push(`<div class="mh-fh-box"><h4>Internet</h4>${st}${w.down_since ? " since " + esc(new Date(w.down_since * 1000).toLocaleTimeString()) : ""}${w.held ? ` · ${w.held} alert(s) held back` : ""}
      <div class="nk-tiny">Router: ${w.gateway_ok === true ? "answers" : (w.gateway_ok === false ? "not answering" : "not checked")} · test hosts ${w.hosts_ok ?? 0}/${w.hosts ?? 0} · ${esc(nk11817Ago(w.checked_ts))}</div>
      ${(w.recent || []).length ? `<div class="nk-tiny">Recent: ${(w.recent || []).map(r => esc(r.what + " down " + r.minutes + " min, " + new Date(r.ts * 1000).toLocaleString())).join("; ")}</div>` : ""}</div>`);
  }
  // nodes
  if (ops.nodes_enabled && (ops.nodes || []).length) {
    const rows = ops.nodes.map(n => {
      const behind = n.behind != null && n.behind > 0 ? `<span class="${n.behind >= 3 ? "mh-fh-warn" : ""}">${n.behind} behind</span>` : (n.blocks != null ? "at tip" : "");
      const sync = n.sync_pct != null ? (n.sync_pct >= 99.99 ? "synced" : `<span class="mh-fh-warn">syncing ${nk11817Fmt(n.sync_pct, 2)} %</span>`) : "";
      const peers = n.peers != null ? `${n.peers} peers${n.peers_in != null ? " (" + n.peers_in + " in / " + n.peers_out + " out)" : ""}` : "";
      const work = n.work ? `<div class="${n.work.state === "stale" ? "mh-fh-bad" : (n.work.state === "ok" ? "" : "nk-tiny")}">Solo pool: ${esc(n.work.message)}</div>` : (n.pool && n.pool.found ? `<div class="nk-tiny">Solo pool: ${esc(String(n.pool.workers ?? "?"))} worker(s), ${esc(n.pool.hashrate_text || "")}</div>` : "");
      return `<tr><td><b>${esc(n.name || n.coin || "")}</b>${n.ok === false ? ` <span class="mh-fh-bad">${esc(n.error || "not answering")}</span>` : ""}</td><td>${n.blocks != null ? esc(String(n.blocks)) + (n.headers != null ? " / " + esc(String(n.headers)) : "") : "–"}<div class="nk-tiny">${sync} ${behind}</div></td><td>${esc(peers)}${work}${(n.alerts || []).map(a => `<div class="mh-fh-warn">${esc(a)}</div>`).join("")}</td></tr>`;
    }).join("");
    boxes.push(`<div class="mh-fh-box"><h4>Nodes</h4><table class="mh-fh-tbl"><tr><th>Node</th><th>Height / headers</th><th>Peers · pool</th></tr>${rows}</table></div>`);
  }
  if ((ops.disks || []).length) {
    boxes.push(`<div class="mh-fh-box"><h4>Disk space</h4>${ops.disks.map(d => d.ok ? `<div class="${d.low ? "mh-fh-bad" : ""}">${esc(d.label)} ${esc(d.path)}: ${nk11817Fmt(d.free_gb, 1)} GB free (${nk11817Fmt(d.free_pct, 1)} %)${d.low ? " — low" : ""}</div>` : `<div class="mh-fh-warn">${esc(d.label)} ${esc(d.path)}: ${esc(d.error)}</div>`).join("")}</div>`);
  }
  // machines: early warnings, cost, odds, firmware
  const ms = ops.machines || [];
  if (ms.length) {
    const rows = ms.map(m => {
      const c = m.cost; const costTxt = c ? `${nk11817Fmt(c.cost_day, 2)} ${esc(cur)}/day · ${nk11817Fmt(c.kwh_day, 2)} kWh${c.tou && c.peak_kwh ? " (" + nk11817Fmt(c.peak_kwh, 2) + " kWh peak)" : ""}` : (m.flat_cost_day != null ? `${nk11817Fmt(m.flat_cost_day, 2)} ${esc(cur)}/day` : "–");
      const odds = m.expected_days ? `${esc(m.coin)}: 1 block / ${nk11817Days(m.expected_days)}<div class="nk-tiny">${nk11817Pct(m.chance_day)} a day${m.odds_source ? " · " + esc(m.odds_source) : ""}</div>` : "–";
      const fw = `${esc(m.version || m.firmware || "–")}${m.fw_check_note ? `<div class="nk-tiny">${esc(m.fw_check_note)}</div>` : ""}${m.fw_update ? `<div><a class="mh-fh-warn" href="${esc(m.fw_url || "#")}" target="_blank" rel="noopener">update available: ${esc(m.fw_latest || "")}</a></div>` : (m.fw_latest ? `<div class="nk-tiny">latest ${esc(m.fw_latest)}</div>` : "")}`;
      const ew = (m.early || []).map(x => `<div class="mh-fh-warn" title="${esc(x.message)}">${esc(x.title)}</div>`).join("");
      return `<tr><td><b>${esc(m.name)}</b>${m.online ? "" : ' <span class="nk-tiny">offline</span>'}${ew}</td><td>${costTxt}</td><td>${odds}</td><td>${fw}</td></tr>`;
    }).join("");
    boxes.push(`<div class="mh-fh-box" style="grid-column:1/-1"><h4>Machines</h4><table class="mh-fh-tbl"><tr><th>Machine · early warnings</th><th>Power cost (last 24 h)</th><th>Solo odds</th><th>Firmware</th></tr>${rows}</table>
      <div class="nk-tiny">Price: ${esc(ops.rates || "")}${ops.tou_note ? " — " + esc(ops.tou_note) : ""}. Early warnings compare slow trends over days and are labelled; they are not faults.</div></div>`);
  }
  if ((ops.coins || []).length) {
    boxes.push(`<div class="mh-fh-box"><h4>Solo odds per coin (your machines together)</h4>${ops.coins.map(c => `<div>${esc(c.coin)}: 1 block every ${nk11817Days(c.expected_days)} · ${nk11817Pct(c.chance_day)} a day · ${nk11817Pct(c.chance_year)} a year</div>`).join("")}<div class="nk-tiny">HeliosPool pool-wide network difficulty.</div></div>`);
  }
  if ((ops.suggestions || []).length) {
    boxes.push(`<div class="mh-fh-box"><h4>Coin suggestions (Bitaxes)</h4>${ops.suggestions.map(s => `<div style="margin:2px 0">${esc(s.text)}</div>`).join("")}<div class="nk-tiny">Suggestion only: Swarm Hub never switches a machine's coin or pool.</div></div>`);
  }
  const wk = ops.weekly;
  if (wk && (wk.machines || []).length) {
    boxes.push(`<div class="mh-fh-box"><h4>This week</h4><div style="white-space:pre-wrap">${esc(wk.text || "")}</div></div>`);
  }
  body.innerHTML = boxes.join("") || `<div class="mini-note">Nothing to show yet.</div>`;
  const bl = $("mhOpsBackups");
  if (bl) bl.innerHTML = (ops.backups || []).length ? "Backups: " + ops.backups.slice(0, 8).map(b => `<a href="#" data-n="${esc(b.name)}" onclick="nk11817BackupGet(this.dataset.n);return false">${esc(b.name.replace("miner-hearth-backup-", "").replace(".json", ""))}</a>`).join(" · ") : "No scheduled backups yet.";
}
function nk11817Fill(o) {
  if (NK11817.filled || !$("mh_ops_early")) return;
  NK11817.filled = true;
  const e = o.early || {}, d = o.disk || {}, t = o.tou_power || {}, h = o.helios || {}, w = o.wan || {}, wk = o.weekly || {}, b = o.backup || {};
  $("mh_ops_early").checked = e.enabled !== false; $("mh_ops_early_notify").checked = !!e.notify;
  $("mh_ops_temp_rise").value = e.temp_rise_c ?? 4; $("mh_ops_fan_rise").value = e.fan_rise_pct ?? 12; $("mh_ops_vr_rise").value = e.vr_rise_c ?? 5;
  $("mh_ops_err_ratio").value = e.err_ratio ?? 2; $("mh_ops_board_drop").value = e.board_drop_pct ?? 15;
  $("mh_ops_disk").checked = !!d.enabled; $("mh_ops_sysdrive").checked = d.system_drive !== false; $("mh_ops_disk_paths").value = (d.paths || []).join("\n");
  $("mh_ops_disk_pct").value = d.warn_pct ?? 10; $("mh_ops_disk_gb").value = d.warn_gb ?? 20; $("mh_ops_stale_min").value = o.ckpool_stale_min ?? 15;
  $("mh_ops_tou").checked = !!t.enabled; $("mh_ops_tou_sched").checked = t.use_schedule_windows !== false;
  $("mh_ops_peak").value = t.peak_rate ?? ""; $("mh_ops_off").value = t.offpeak_rate ?? ""; $("mh_ops_peak_win").value = t.peak_windows || "";
  $("mh_ops_helios").checked = !!h.netdiff; $("mh_ops_suggest").checked = !!h.suggest_coins;
  $("mh_ops_wan").checked = !!w.enabled; $("mh_ops_wan_group").checked = w.group_alerts !== false; $("mh_ops_gw").value = w.gateway || "";
  $("mh_ops_hosts").value = (w.hosts || []).join(" "); $("mh_ops_wan_iv").value = w.interval_sec ?? 30; $("mh_ops_wan_fails").value = w.fails ?? 3;
  $("mh_ops_weekly").checked = !!wk.notify; $("mh_ops_weekly_ai").checked = !!wk.ai_line; $("mh_ops_weekly_day").value = String(wk.day ?? 0); $("mh_ops_weekly_time").value = wk.time || "09:00";
  $("mh_ops_backup").checked = !!b.auto; $("mh_ops_backup_days").value = b.every_days ?? 7; $("mh_ops_backup_keep").value = b.keep ?? 8;
}
function nk11817V(id, dflt) { const v = $(id).value; return v === "" ? dflt : Number(v); }
function nk11817SaveOps() {
  const patch = {ops: {
    early: {enabled: $("mh_ops_early").checked, notify: $("mh_ops_early_notify").checked, temp_rise_c: nk11817V("mh_ops_temp_rise", 4), fan_rise_pct: nk11817V("mh_ops_fan_rise", 12),
            vr_rise_c: nk11817V("mh_ops_vr_rise", 5), err_ratio: nk11817V("mh_ops_err_ratio", 2), board_drop_pct: nk11817V("mh_ops_board_drop", 15)},
    disk: {enabled: $("mh_ops_disk").checked, system_drive: $("mh_ops_sysdrive").checked, paths: $("mh_ops_disk_paths").value.split(/\r?\n/).map(x => x.trim()).filter(Boolean),
           warn_pct: nk11817V("mh_ops_disk_pct", 10), warn_gb: nk11817V("mh_ops_disk_gb", 20)},
    ckpool_stale_min: nk11817V("mh_ops_stale_min", 15),
    tou_power: {enabled: $("mh_ops_tou").checked, use_schedule_windows: $("mh_ops_tou_sched").checked, peak_rate: $("mh_ops_peak").value === "" ? null : Number($("mh_ops_peak").value),
                offpeak_rate: $("mh_ops_off").value === "" ? null : Number($("mh_ops_off").value), peak_windows: $("mh_ops_peak_win").value},
    helios: {netdiff: $("mh_ops_helios").checked, suggest_coins: $("mh_ops_suggest").checked},
    wan: {enabled: $("mh_ops_wan").checked, group_alerts: $("mh_ops_wan_group").checked, gateway: $("mh_ops_gw").value.trim(), hosts: $("mh_ops_hosts").value.trim() || "1.1.1.1:443 8.8.8.8:443 9.9.9.9:443",
          interval_sec: nk11817V("mh_ops_wan_iv", 30), fails: nk11817V("mh_ops_wan_fails", 3)},
    weekly: {notify: $("mh_ops_weekly").checked, ai_line: $("mh_ops_weekly_ai").checked, day: Number($("mh_ops_weekly_day").value), time: $("mh_ops_weekly_time").value || "09:00"},
    backup: {auto: $("mh_ops_backup").checked, every_days: nk11817V("mh_ops_backup_days", 7), keep: nk11817V("mh_ops_backup_keep", 8)}}};
  NK11817.filled = false;
  nkSave(patch, "mhOpsNote", "Fleet health settings saved");
}
async function nk11817Recheck() { try { await post("/api/nk/ops/recheck", {}); nkShowToast && nkShowToast("Re-checking…"); } catch (e) { nkShowToast && nkShowToast(e.message, "err"); } }
async function nk11817BackupNow() { try { const r = await post("/api/nk/ops/backup_now", {}); nkNote("mhOpsNote", "Backup written: " + r.file, "ok"); await refresh(); } catch (e) { nkNote("mhOpsNote", e.message, "err"); } }
async function nk11817WanCheck() { try { await post("/api/nk/ops/wan_check", {}); nkNote("mhOpsNote", "Checking the internet… (needs the internet check turned on and saved)", ""); } catch (e) { nkNote("mhOpsNote", e.message, "err"); } }
async function nk11817WeeklySend() { try { await post("/api/nk/ops/weekly_send", {}); nkNote("mhOpsNote", "Weekly summary sent to the alerts list (and webhooks, if set).", "ok"); } catch (e) { nkNote("mhOpsNote", e.message, "err"); } }
async function nk11817BackupGet(name) { const r = await nkDownload("/api/nk/ops/backup_file?name=" + encodeURIComponent(name), name); if (r) nkNote("mhOpsNote", "Saved " + name, "ok"); }
async function nk11817BraiinsSave(clear) {
  const tok = $("mh_braiins_token").value.trim();
  if (!clear && !tok) { nkNote("mhBraiinsNote", "Paste the token first.", "err"); return; }
  try { const r = await post("/api/nk/userstats/braiins_token", clear ? {clear: true} : {token: tok}); $("mh_braiins_token").value = "";
        nkNote("mhBraiinsNote", r.braiins_token ? "Token saved on this computer." : "Token removed.", "ok"); }
  catch (e) { nkNote("mhBraiinsNote", e.message, "err"); }
}
// ---- repair log (Details > Repair log) ----
async function nk11817RepLoad(name, force) {
  if (NK11817.repLoading[name] || (!force && NK11817.repairs[name])) return;
  NK11817.repLoading[name] = true;
  try { const r = await (await fetch("/api/nk/repairs?device=" + encodeURIComponent(name))).json(); NK11817.repairs[name] = r.entries || []; }
  catch (e) { NK11817.repairs[name] = []; }
  NK11817.repLoading[name] = false;
  if (NK110.open === name && NK110.tab === "repairs") nk110RenderModal(true);
}
function nk11817RepTab(d) {
  const name = d.name; const rows = NK11817.repairs[name];
  if (!rows) { nk11817RepLoad(name); return '<div class="nk-tiny">Loading…</div>'; }
  const K = {repair: "Repair", part: "Part swap", firmware: "Firmware change", note: "Note"};
  const list = rows.length ? rows.map(e => `<div class="mh-rep-row"><span class="nk-tiny">${esc(e.date)}</span><span class="badge">${esc(K[e.kind] || e.kind)}</span><span class="mh-rep-txt">${esc(e.text)}</span><button class="icon-btn" type="button" data-id="${esc(e.id)}" onclick="nk11817RepDel(this.dataset.id)">Delete</button></div>`).join("")
    : '<div class="nk-tiny">No entries yet. Write down repairs, part swaps and firmware changes here; the AI helper sees them as history (not the current state).</div>';
  const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  return `<div class="nk110-box"><h4>Repair log</h4>${list}<div class="mh-rep-form"><input id="mh_rep_date" type="date" value="${today}"><select id="mh_rep_kind"><option value="repair">Repair</option><option value="part">Part swap</option><option value="firmware">Firmware change</option><option value="note">Note</option></select><input id="mh_rep_text" type="text" maxlength="400" placeholder="What was done, e.g. replaced fan 2"><button class="add-btn" type="button" onclick="nk11817RepAdd()">Add</button></div><div class="mini-note" id="mhRepNote">Stored on this computer only.</div></div>`;
}
async function nk11817RepAdd() {
  const name = NK110.open; if (!name) return;
  try { const r = await post("/api/nk/repairs/add", {device: name, date: $("mh_rep_date").value, kind: $("mh_rep_kind").value, text: $("mh_rep_text").value});
        NK11817.repairs[name] = r.entries || []; nk110RenderModal(true); }
  catch (e) { nkNote("mhRepNote", e.message, "err"); }
}
async function nk11817RepDel(id) {
  const name = NK110.open; if (!name || !confirm("Delete this repair log entry?")) return;
  try { const r = await post("/api/nk/repairs/delete", {id: id, device: name}); NK11817.repairs[name] = r.entries || []; nk110RenderModal(true); }
  catch (e) { nkNote("mhRepNote", e.message, "err"); }
}
"""


def inject11817(html: str) -> str:
    """Apply the v1.18.1.7 UI on top of the v1.18.1.6 dashboard HTML."""
    def rep(old: str, new: str, count: int = 1) -> None:
        nonlocal html
        if old not in html:
            raise RuntimeError(f"v1.18.1.7 dashboard injection point missing: {old[:70]!r}")
        if count and html.count(old) != count:
            raise RuntimeError(f"v1.18.1.7 dashboard injection point found {html.count(old)} times, expected {count}: {old[:70]!r}")
        html = html.replace(old, new)

    rep("</style>", NK11817_CSS + "</style>")
    rep('  <section class="nk-panel" id="nkUserStats" hidden>', NK11817_PANEL_HTML.lstrip("\n") + '  <section class="nk-panel" id="nkUserStats" hidden>')
    rep('      <div class="settings-box nk-set" id="nkSetUpdates">', NK11817_SETTINGS_HTML + '      <div class="settings-box nk-set" id="nkSetUpdates">')
    rep('        <h4 style="margin:10px 0 4px">Other pool (paste a stats link)</h4>', NK11817_BRAIINS_HTML + '        <h4 style="margin:10px 0 4px">Other pool (paste a stats link)</h4>')
    rep('node: "Node alerts"}', 'node: "Node alerts", internet_down: "Internet down", internet_back: "Internet back", early_warning: "Early warnings", weekly_summary: "Weekly summary"}')
    # Details: a "Repair log" tab
    rep('["raw", "All fields (" + Object.keys(d.raw_fields || {}).length + ")"]];',
        '["raw", "All fields (" + Object.keys(d.raw_fields || {}).length + ")"], ["repairs", "Repair log"]];')
    rep('body.innerHTML = NK110.tab === "raw" ? nk110Raw(d) :', 'body.innerHTML = NK110.tab === "repairs" ? nk11817RepTab(d) : NK110.tab === "raw" ? nk110Raw(d) :')
    # early-warning badge on the cards
    rep('  if (typeof nk11816TouTag === "function") { const tt = nk11816TouTag(ex); if (tt) badges.push(tt); }',
        '  if (typeof nk11816TouTag === "function") { const tt = nk11816TouTag(ex); if (tt) badges.push(tt); }\n  if (typeof nk11817EarlyBadge === "function") { const eb = nk11817EarlyBadge(ex, d.name); if (eb) badges.push(eb); }')
    rep('  if (typeof nk11816Render === "function") nk11816Render(data);',
        '  if (typeof nk11816Render === "function") nk11816Render(data);\n  if (typeof nk11817Render === "function") nk11817Render(data);')
    rep("\nrefresh();\nsetInterval(refresh, 3000);\n</script>", NK11817_JS + "\nrefresh();\nsetInterval(refresh, 3000);\n</script>")
    return html
