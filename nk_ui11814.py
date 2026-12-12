"""Swarm Hub v1.18.1.4 (test build) dashboard additions.

* "This PC" card (off by default): NVIDIA GPU temperature / fan / power / load, optional CPU temperature, and the local
  nheqminer (Sol/s, shares), with settings for the GPU temperature alert and the miner-offline alert.
* Global and per-machine targets: Max Freq up to 1000 MHz, voltages up to 1300 mV (defaults unchanged, 850 MHz /
  1250 mV), with a clear warning above the machine's stock settings (Bitaxe Gamma 525 MHz / 1150 mV) or above the
  safe range (850 MHz / 1250 mV). Danger warnings also show on the machine card.
* "Run diagnostics": a report built by Swarm Hub from its own checks; the AI (when on) only adds an explanation."""

from __future__ import annotations

NK11814_CSS = r"""
.mh-pc-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}
.mh-pc-tile{border:1px solid var(--border,#333);border-radius:10px;padding:8px 10px;font-size:.86rem;line-height:1.45}
.mh-pc-tile h4{margin:0 0 4px;font-size:.9rem;display:flex;gap:6px;align-items:center}
.mh-pc-tile .big{font-size:1.35rem;font-weight:600}
.mh-pc-tile .hot{color:var(--bad,#e05050)}.mh-pc-tile .ok{color:var(--good,#4caf50)}
.mh-pc-tile .na{color:var(--muted,#999)}
.mh-pc-dot{width:8px;height:8px;border-radius:50%;display:inline-block;background:var(--muted,#888)}
.mh-pc-dot.on{background:var(--good,#4caf50)}.mh-pc-dot.off{background:var(--bad,#e05050)}
.mh-tw{margin-top:6px;font-size:.8rem;line-height:1.35}
.mh-tw div{padding:4px 8px;border-radius:6px;margin-top:4px}
.mh-tw .warn{border:1px solid var(--warn,#e0a040);color:var(--warn,#e0a040)}
.mh-tw .danger{border:1px solid var(--bad,#e05050);color:var(--bad,#e05050);font-weight:600}
#mhDiagBox h4{margin:10px 0 4px}
"""

NK11814_PANEL_HTML = r"""
  <section class="nk-panel" id="mhHostPC" hidden>
    <div class="nk-panel-head"><h2>This PC</h2><span class="nk-tiny" id="mhPcNote">The computer Swarm Hub runs on</span></div>
    <div class="mh-pc-grid" id="mhPcBody"></div>
  </section>
"""

NK11814_SETTINGS_HTML = r"""
      <div class="settings-box nk-set" id="nkSetHostPC">
        <h3>This PC</h3>
        <div class="mini-note">Optional and off by default. Shows the computer Swarm Hub runs on: NVIDIA GPU temperature, fan, power and load (read with <code>nvidia-smi</code>, which comes with the NVIDIA driver, no administrator rights needed) and a miner running on this PC (nheqminer: start it with <code>-a 7777</code> or another port, and enter that port here).</div>
        <div class="nk-row">
          <label class="field-check"><input type="checkbox" id="mh_pc_enabled"><span>Show the This PC card</span></label>
          <label class="field-check"><input type="checkbox" id="mh_pc_gpu" checked><span>NVIDIA GPU (nvidia-smi)</span></label>
          <label class="field-check"><input type="checkbox" id="mh_pc_cpu"><span>CPU temperature (needs administrator)</span></label>
        </div>
        <div class="mini-note">CPU temperature uses the LibreHardwareMonitor library that comes with the portable zip (folder <code>hostpc\lhm</code>). Windows only gives CPU sensors to programs started <b>as administrator</b>, and the library needs the PawnIO driver (installed separately from pawnio.eu). Without them the card says "unavailable".</div>
        <h4 style="margin:10px 0 4px">Miner on this PC (nheqminer)</h4>
        <div class="nk-row"><label class="field-check"><input type="checkbox" id="mh_pc_m_enabled"><span>Watch a miner on this PC</span></label></div>
        <div class="pool-grid">
          <div class="field"><label>API port (nheqminer -a)</label><input id="mh_pc_m_port" type="number" min="1" max="65535" placeholder="e.g. 7777"></div>
          <div class="field"><label>Address</label><input id="mh_pc_m_host" type="text" maxlength="100" placeholder="127.0.0.1"></div>
          <div class="field"><label>Name on the card</label><input id="mh_pc_m_label" type="text" maxlength="40" placeholder="Local miner (nheqminer)"></div>
          <div class="field"><label>Read every (seconds)</label><input id="mh_pc_poll" type="number" min="5" max="300" placeholder="15"></div>
        </div>
        <h4 style="margin:10px 0 4px">Alerts</h4>
        <div class="nk-row">
          <label class="field-check"><input type="checkbox" id="mh_pc_a_gpu" checked><span>GPU temperature at or above</span></label>
          <input id="mh_pc_a_gpu_c" type="number" min="50" max="105" style="width:5em" placeholder="83"><span>°C</span>
        </div>
        <div class="nk-row">
          <label class="field-check"><input type="checkbox" id="mh_pc_a_off" checked><span>Local miner offline for</span></label>
          <input id="mh_pc_a_off_sec" type="number" min="30" max="3600" style="width:5em" placeholder="120"><span>seconds</span>
        </div>
        <div class="row-actions"><button class="add-btn" type="button" onclick="nk11814PcSave()">Save</button></div>
        <div class="mini-note" id="mhPcSetNote"></div>
      </div>
"""

NK11814_DIAG_HTML = r"""
    <div id="mhDiagBox" hidden>
      <h4>Diagnostics <span class="nk-tiny" id="mhDiagWhen"></span></h4>
      <div class="mh-ai-report" id="mhDiagReport"></div>
      <h4>What it means <span class="nk-tiny" id="mhDiagSrc"></span></h4>
      <div class="mh-ai-report" id="mhDiagExpl"></div>
      <div class="mini-note" id="mhDiagNote"></div>
    </div>
"""

NK11814_JS = r"""
const NK11814 = {pcFilled: false, diag: null, diagPolls: 0};
const NK11814_SAFE = {freq: 850, mv: 1250};
const NK11814_STOCK = {gamma: {label: "Bitaxe Gamma", freq: 525, mv: 1150}, nerdoctaxe: {label: "NerdOCTAxe", freq: 525, mv: 1150}};
function nk11814Warnings(types, f, v) {
  const out = [];
  if (f > NK11814_SAFE.freq) out.push(["danger", `Max Freq ${f} MHz is above the safe range (${NK11814_SAFE.freq} MHz): much more heat and power, risk of damage. Only with strong cooling, and watch the temperatures.`]);
  else if (f) for (const t of types) { const s = NK11814_STOCK[t]; if (s && f > s.freq) out.push(["warn", `Max Freq ${f} MHz is above the ${s.label} stock ${s.freq} MHz (overclock).`]); }
  if (v > NK11814_SAFE.mv) out.push(["danger", `Max Voltage ${v} mV is above the safe range (${NK11814_SAFE.mv} mV): the voltage regulator and chips run much hotter, risk of damage.`]);
  else if (v) for (const t of types) { const s = NK11814_STOCK[t]; if (s && v > s.mv) out.push(["warn", `Max Voltage ${v} mV is above the ${s.label} stock ${s.mv} mV.`]); }
  return out;
}
function nk11814WarnHtml(list) { return list.map(([c, t]) => `<div class="${c}">${c === "danger" ? "⚠ " : ""}${esc(t)}</div>`).join(""); }
function nk11814TargetWarn() {
  const el = $("mhTargetWarn"); if (!el || !$("gt_max_freq")) return;
  const devs = (lastStatus && lastStatus.devices) || [];
  const types = [...new Set(devs.filter(d => d.tunable).map(d => d.type))];
  if (!types.length) types.push("gamma");
  el.innerHTML = nk11814WarnHtml(nk11814Warnings(types, Number($("gt_max_freq").value || 0), Number($("gt_max_voltage_mv").value || 0)));
}
function nk11814OvWarn(key) {
  const el = $("mhOvWarn_" + key); if (!el) return;
  const devs = (lastStatus && lastStatus.devices) || [];
  const d = devs.find(x => domKey(x.name) === key) || {};
  const gt = (lastStatus && lastStatus.settings && lastStatus.settings.global_tuner) || {};
  const fe = $("ov_max_freq_" + key), ve = $("ov_max_voltage_mv_" + key);
  const f = Number((fe && fe.value) || gt.max_freq || 0), v = Number((ve && ve.value) || gt.max_voltage_mv || 0);
  el.innerHTML = nk11814WarnHtml(nk11814Warnings([d.type || "gamma"], f, v));
}
document.addEventListener("input", e => {
  const id = (e.target && e.target.id) || "";
  if (id === "gt_max_freq" || id === "gt_max_voltage_mv") nk11814TargetWarn();
  const m = id.match(/^ov_(?:max_freq|max_voltage_mv)_(.+)$/);
  if (m) nk11814OvWarn(m[1]);
});
function nk11814PcFill(s) {
  if (!s || NK11814.pcFilled || !$("mh_pc_enabled")) return;
  NK11814.pcFilled = true;
  const m = s.miner || {}, a = s.alerts || {};
  $("mh_pc_enabled").checked = !!s.enabled; $("mh_pc_gpu").checked = s.gpu !== false; $("mh_pc_cpu").checked = !!s.cpu_temp;
  $("mh_pc_poll").value = s.poll_sec ?? 15;
  $("mh_pc_m_enabled").checked = !!m.enabled; $("mh_pc_m_port").value = m.port ? m.port : ""; $("mh_pc_m_host").value = m.host || "127.0.0.1";
  $("mh_pc_m_label").value = m.label || "";
  $("mh_pc_a_gpu").checked = a.gpu_hot !== false; $("mh_pc_a_gpu_c").value = a.gpu_hot_c ?? 83;
  $("mh_pc_a_off").checked = a.miner_offline !== false; $("mh_pc_a_off_sec").value = a.offline_after_sec ?? 120;
}
function nk11814PcSave() {
  const num = (id, d) => { const v = $(id).value; return v === "" ? d : Number(v); };
  nkSave({hostpc: {enabled: $("mh_pc_enabled").checked, gpu: $("mh_pc_gpu").checked, cpu_temp: $("mh_pc_cpu").checked, poll_sec: num("mh_pc_poll", 15),
    miner: {enabled: $("mh_pc_m_enabled").checked, port: num("mh_pc_m_port", 0), host: $("mh_pc_m_host").value.trim() || "127.0.0.1", label: $("mh_pc_m_label").value.trim()},
    alerts: {gpu_hot: $("mh_pc_a_gpu").checked, gpu_hot_c: num("mh_pc_a_gpu_c", 83), miner_offline: $("mh_pc_a_off").checked, offline_after_sec: num("mh_pc_a_off_sec", 120)}}},
    "mhPcSetNote", "This PC saved");
  NK11814.pcFilled = false;
}
function nk11814Num(v, dec, unit) { return (v === null || v === undefined || v === "") ? "–" : Number(v).toFixed(dec) + (unit || ""); }
function nk11814PcTiles(hp) {
  const t = [];
  const g = hp.gpu || {};
  if (g.state === "ok") {
    for (const x of hp.gpus || []) {
      t.push(`<div class="mh-pc-tile"><h4>GPU ${esc(x.index)} · ${esc(x.name || "NVIDIA")}</h4>
        <div class="big ${x.hot ? "hot" : ""}">${nk11814Num(x.temp_c, 0, " °C")}</div>
        <div>Fan ${nk11814Num(x.fan_pct, 0, " %")} · Load ${nk11814Num(x.util_pct, 0, " %")}</div>
        <div>Power ${nk11814Num(x.power_w, 0, " W")}${x.power_limit_w ? " of " + nk11814Num(x.power_limit_w, 0, " W") : ""} · ${nk11814Num(x.clock_mhz, 0, " MHz")}</div>
        ${x.hot ? `<div class="hot">At or above the ${esc(hp.gpu_hot_c)} °C alert</div>` : ""}</div>`);
    }
  } else if (g.state === "unavailable") {
    t.push(`<div class="mh-pc-tile"><h4>GPU</h4><div class="na">unavailable</div><div class="nk-tiny">${esc(g.note || "")}</div></div>`);
  }
  const c = hp.cpu || {};
  if (c.state === "ok") t.push(`<div class="mh-pc-tile"><h4>CPU${c.cpu_name ? " · " + esc(c.cpu_name) : ""}</h4><div class="big">${nk11814Num(c.temp_c, 0, " °C")}</div><div class="nk-tiny">${esc(c.sensor || "")}</div></div>`);
  else if (c.state === "unavailable") t.push(`<div class="mh-pc-tile"><h4>CPU temperature</h4><div class="na">unavailable</div><div class="nk-tiny">${esc(c.note || "")}</div></div>`);
  const m = hp.miner || {};
  if (m.configured) {
    const on = !!m.online;
    t.push(`<div class="mh-pc-tile"><h4><span class="mh-pc-dot ${on ? "on" : "off"}"></span>${esc(m.label || "Local miner")}</h4>
      ${on ? `<div class="big">${nk11814Num(m.sols, 2, " Sol/s")}</div>
        <div>Shares: ${esc(m.accepted_est ?? 0)} accepted · ${esc(m.rejected_est ?? 0)} rejected <span class="nk-tiny">(counted since Swarm Hub started watching)</span></div>
        <div class="nk-tiny">now ${nk11814Num(m.accepted_pm, 2)} accepted / ${nk11814Num(m.rejected_pm, 2)} rejected per minute · ${nk11814Num(m.ips, 2, " I/s")}</div>`
      : `<div class="big hot">offline</div><div class="nk-tiny">${esc(m.error || "no answer")} · API port ${esc(m.port)}</div>`}</div>`);
  } else if (m.note) {
    t.push(`<div class="mh-pc-tile"><h4>${esc(m.label || "Local miner")}</h4><div class="na">${esc(m.note)}</div></div>`);
  }
  if (!t.length) t.push(`<div class="mh-pc-tile"><div class="na">Nothing to show yet: turn on the GPU, the CPU temperature or the local miner in Settings → This PC.</div></div>`);
  return t.join("");
}
function nk11814Render(data) {
  nk11814TargetWarn();
  const nk = data && data.nk; if (!nk) return;
  if (nk.settings && nk.settings.hostpc) nk11814PcFill(nk.settings.hostpc);
  const hp = nk.hostpc || {}, panel = $("mhHostPC");
  if (panel) {
    panel.hidden = !hp.enabled;
    if (hp.enabled) { $("mhPcBody").innerHTML = nk11814PcTiles(hp); $("mhPcNote").textContent = hp.ts ? "updated " + (typeof nkWhen === "function" ? nkWhen(hp.ts) : "") : "reading…"; }
  }
  if (NK11814.diag) { const ai = $("mhAI"); if (ai) ai.hidden = false; }
}
function nk11814ShowDiag() {
  const d = NK11814.diag; if (!d) return;
  const box = $("mhDiagBox"), ai = $("mhAI"); if (!box) return;
  if (ai) ai.hidden = false;
  box.hidden = false;
  $("mhDiagReport").textContent = d.report || "";
  $("mhDiagExpl").textContent = d.explanation || "";
  $("mhDiagWhen").textContent = (typeof nkWhen === "function" ? nkWhen(d.ts) : "") + " · checks done by Swarm Hub";
  $("mhDiagSrc").textContent = d.busy ? "(the AI is writing…)" : (d.explanation_source === "ai" ? "(written by the AI from these checks)" : "(Swarm Hub's own explanation)");
  $("mhDiagNote").textContent = d.note || "";
  if (box.scrollIntoView) box.scrollIntoView({behavior: "smooth", block: "nearest"});
}
async function nk11814RunDiag() {
  try {
    const r = await post("/api/nk/ai/diagnostics/run", {});
    if (!r.ok) { nkShowToast(r.error || "Could not run diagnostics", "err"); return; }
    NK11814.diag = r.diagnostics; NK11814.diagPolls = 0; nk11814ShowDiag();
    if (NK11814.diag.busy) setTimeout(nk11814PollDiag, 2500);
  } catch (e) { nkShowToast(e.message, "err"); }
}
async function nk11814PollDiag() {
  try {
    const r = await (await fetch("/api/nk/ai/diagnostics")).json();
    if (r.diagnostics && r.diagnostics.ts) { NK11814.diag = r.diagnostics; nk11814ShowDiag(); }
    if (NK11814.diag && NK11814.diag.busy && ++NK11814.diagPolls < 60) setTimeout(nk11814PollDiag, 2500);
  } catch (e) { /* try again on the next click */ }
}
"""


def inject11814(html: str) -> str:
    """Apply the v1.18.1.4 UI on top of the v1.18.1.3 dashboard HTML."""
    def rep(old: str, new: str, count: int = 1) -> None:
        nonlocal html
        if old not in html:
            raise RuntimeError(f"v1.18.1.4 dashboard injection point missing: {old[:70]!r}")
        if count and html.count(old) < count:
            raise RuntimeError(f"v1.18.1.4 dashboard injection point found {html.count(old)} times, expected {count}: {old[:70]!r}")
        html = html.replace(old, new) if count == 0 else html.replace(old, new, count)

    # --- This PC card + settings ---
    rep('      <div class="settings-box nk-set" id="nkSetUpdates">', NK11814_SETTINGS_HTML + '      <div class="settings-box nk-set" id="nkSetUpdates">')
    rep('  <section class="nk-panel" id="nkUserStats" hidden>', NK11814_PANEL_HTML.lstrip("\n") + '  <section class="nk-panel" id="nkUserStats" hidden>')
    # --- global targets: up to 1000 MHz / 1300 mV + warnings ---
    rep('<input id="gt_max_freq" type="number" min="400" max="850" step="25">', '<input id="gt_max_freq" type="number" min="400" max="1000" step="25">')
    for k in ("min_voltage_mv", "max_voltage_mv", "emergency_voltage_mv"):
        rep(f'<input id="gt_{k}" type="number" min="1000" max="1250" step="5">', f'<input id="gt_{k}" type="number" min="1000" max="1300" step="5">')
    rep('<div id="globalTunerNotice" class="mini-note"></div>',
        '<div class="mini-note">Defaults: Max Freq 850 MHz, Max Voltage 1250 mV. You can raise them up to 1000 MHz / 1300 mV by hand; '
        'Swarm Hub warns above the machine\'s stock settings (Bitaxe Gamma 525 MHz / 1150 mV) and above the safe range.</div>'
        '<div id="mhTargetWarn" class="mh-tw"></div><div id="globalTunerNotice" class="mini-note"></div>')
    # per-machine overrides
    rep('const maxFreqCap = isNerd ? (ocOn ? 850 : 800) : 850;', 'const maxFreqCap = isNerd ? (ocOn ? 1000 : 800) : 1000;')
    rep("el.max=this.checked?850:800;", "el.max=this.checked?1000:800;")
    rep("<b>Allow &gt;800 MHz overclock (up to 850 MHz)</b>", "<b>Allow &gt;800 MHz overclock (up to 1000 MHz)</b>")
    rep("825–850 MHz significantly raises VR/MOSFET heat and power draw.", "825–1000 MHz significantly raises VR/MOSFET heat and power draw; above 850 MHz is outside the safe range.")
    rep("clamped to Max Volt / 1250 mV)", "clamped to Max Volt, at most 1300 mV)")
    for k in ("min_voltage_mv", "max_voltage_mv", "emergency_voltage_mv"):
        rep(f'<input id="ov_{k}_${{key}}" type="number" min="1000" max="1250" step="5"', f'<input id="ov_{k}_${{key}}" type="number" min="1000" max="1300" step="5"')
    rep("      ${nerdOptHtml}${vctrlHtml}\n", "      ${nerdOptHtml}${vctrlHtml}\n      <div class=\"mh-tw\" id=\"mhOvWarn_${key}\"></div>\n")
    # manual control on the card
    rep("const freqMax = Math.min(850, Number(d.max_freq || 850));", "const freqMax = Math.min(1000, Number(d.max_freq || 850));")
    rep("const voltMax = Math.min(1250, Number(d.max_voltage_mv || 1250));", "const voltMax = Math.min(1300, Number(d.max_voltage_mv || 1250));")
    rep("mV (1250 mV cap; autotune won't change OCTAxe voltage).", "mV (Max Volt cap, at most 1300 mV; autotune won't change OCTAxe voltage).")
    rep("mV (1250 mV hard cap).", "mV (Max Volt cap, at most 1300 mV).")
    rep('enable Auto voltage control in Overrides if supported"}, max 1250 mV)', 'enable Auto voltage control in Overrides if supported"}, max ${d.max_voltage_mv || 1250} mV)')
    # danger warnings on the card's safety banner
    rep('  if (d.sensor_suspect) safetyNotes.push("Suspect temp sensor guard active");',
        '  if (d.sensor_suspect) safetyNotes.push("Suspect temp sensor guard active");\n'
        '  (d.target_warnings || []).filter(w => w.level === "danger").forEach(w => safetyNotes.push(w.text));')
    # --- Run diagnostics ---
    rep('<button class="icon-btn" type="button" onclick="nk11812RunReport()" style="margin-left:auto">Make report now</button>',
        '<button class="icon-btn" type="button" onclick="nk11814RunDiag()" style="margin-left:auto" title="Checks every reading against each machine\'s own limits">Run diagnostics</button>'
        '<button class="icon-btn" type="button" onclick="nk11812RunReport()">Make report now</button>')
    rep('<button class="icon-btn" type="button" onclick="nk11812AiTest()">Test connection</button></div>',
        '<button class="icon-btn" type="button" onclick="nk11812AiTest()">Test connection</button>'
        '<button class="icon-btn" type="button" onclick="nk11814RunDiag()">Run diagnostics</button></div>')
    rep('        <div class="mini-note" id="mhAiChatNote"></div></div>\n    </div>\n',
        '        <div class="mini-note" id="mhAiChatNote"></div></div>\n    </div>\n' + NK11814_DIAG_HTML)
    rep("</style>", NK11814_CSS + "</style>")
    rep('  if (typeof nk11812Render === "function") nk11812Render(data);',
        '  if (typeof nk11812Render === "function") nk11812Render(data);\n  if (typeof nk11814Render === "function") nk11814Render(data);')
    rep("\nrefresh();\nsetInterval(refresh, 3000);\n</script>", NK11814_JS + "\nrefresh();\nsetInterval(refresh, 3000);\n</script>")
    return html
