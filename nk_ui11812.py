"""Swarm Hub v1.18.1.2 (test build) dashboard additions.

* Best share values in a calm medium blue (not bold) everywhere they are shown.
* Machine IP on the card opens the miner's own web page (default browser, outside the app window).
* Restart button per machine (after "Are you sure?"), greyed out with a tooltip where the firmware can't do it.
* Braiins power-target cap note on the card.
* Pool user stats: last error / tries on each card and "Test pool connections".
* AI helper (read-only, off by default): settings, chat panel and the daily report."""

from __future__ import annotations

NK11812_CSS = r"""
:root{--mh-best:#5aa9e6}
body.theme-light{--mh-best:#1d6fb8}
body.theme-contrast{--mh-best:#8fd3ff}
.mh-best,b.mh-best,.val.mh-best{color:var(--mh-best)!important;font-weight:400!important}
a.mh-ip{color:inherit;text-decoration:underline dotted;text-underline-offset:2px;cursor:pointer}
a.mh-ip:hover{color:var(--mh-best);text-decoration:underline}
.mh-cap-note{color:var(--warn,#e0a040)}
.mh-cap-chip{display:inline-block;margin-top:2px;color:var(--warn,#e0a040);font-size:.8rem}
.mh-restart[disabled]{opacity:.45;cursor:not-allowed}
.nk-us-hint{font-size:.78rem;color:var(--muted,#999);margin-top:2px}
.nk-us-test .ok{color:var(--good,#4caf50)}.nk-us-test .bad{color:var(--bad,#e05050)}
.mh-ai-chat{display:flex;flex-direction:column;gap:6px;max-height:360px;overflow:auto;padding:6px;border:1px solid var(--border,#333);border-radius:8px;margin:6px 0}
.mh-ai-msg{white-space:pre-wrap;padding:6px 8px;border-radius:8px;max-width:92%;font-size:.88rem;line-height:1.35}
.mh-ai-msg.user{align-self:flex-end;background:rgba(90,169,230,.15)}
.mh-ai-msg.assistant{align-self:flex-start;background:rgba(127,127,127,.12)}
.mh-ai-msg.err{align-self:flex-start;color:var(--bad,#e05050)}
.mh-ai-row{display:flex;gap:6px;align-items:center}.mh-ai-row textarea,.mh-ai-row select{flex:1;min-width:0}.mh-ai-row textarea{min-height:38px;resize:vertical}
.mh-ai-report{white-space:pre-wrap;font-size:.86rem;line-height:1.4;padding:8px 10px;border:1px solid var(--border,#333);border-radius:8px}
.mh-ai-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px}
@media (max-width:900px){.mh-ai-grid{grid-template-columns:1fr}}
"""

NK11812_PANEL_HTML = r"""
  <section class="nk-panel" id="mhAI" hidden>
    <div class="nk-panel-head"><h2>Daily report &amp; AI helper</h2><span class="nk-tiny" id="mhAiNote">Read-only: the helper can look, explain and suggest, it never changes a machine.</span>
      <button class="icon-btn" type="button" onclick="nk11812RunReport()" style="margin-left:auto">Make report now</button></div>
    <div class="mh-ai-grid">
      <div><h4 style="margin:4px 0">Latest report <span class="nk-tiny" id="mhAiRepWhen"></span></h4><div class="mh-ai-report" id="mhAiReport">No report yet.</div>
        <details id="mhAiOlder" hidden><summary>Earlier reports</summary><div id="mhAiOlderBody"></div></details></div>
      <div id="mhAiChatBox"><h4 style="margin:4px 0">Ask about your machines</h4>
        <div class="mh-ai-chat" id="mhAiChat"><div class="mini-note">e.g. "Why did the S19 drop its power target last night?" or "Which machine is running hottest?"</div></div>
        <div class="mh-ai-row"><textarea id="mhAiQ" maxlength="2000" placeholder="Ask a question…" onkeydown="if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();nk11812Ask();}"></textarea>
          <button class="add-btn" type="button" id="mhAiSend" onclick="nk11812Ask()">Ask</button></div>
        <div class="mini-note" id="mhAiChatNote"></div></div>
    </div>
  </section>
"""

NK11812_SETTINGS_HTML = r"""
      <div class="settings-box nk-set" id="nkSetAI">
        <h3>AI helper &amp; daily report</h3>
        <div class="mini-note">Optional and off by default. A read-only helper you can ask about your machines, and a short report every morning. Use a local model with <a href="https://ollama.com" target="_blank" rel="noopener">Ollama</a> (free, nothing leaves your network: install it, run <code>ollama pull llama3.2</code> or <code>ollama pull qwen2.5:7b</code>, then pick the model from the list (Swarm Hub reads what Ollama has installed)) or any OpenAI-compatible API with your own key. Swarm Hub sends a compact summary of statuses, alerts, tuning and faults; wallet addresses, passwords and tokens are always removed. The helper can't change anything.</div>
        <div class="nk-row">
          <label class="field-check"><input type="checkbox" id="mh_ai_enabled"><span>Turn on the AI helper</span></label>
          <label class="field-check"><input type="checkbox" id="mh_ai_mask" checked><span>Hide IP addresses from the AI</span></label>
          <label class="field-check"><input type="checkbox" id="mh_ai_remote"><span>Allow the chat from other devices</span></label>
        </div>
        <div class="pool-grid">
          <div class="field"><label>Provider</label><select id="mh_ai_provider" onchange="nk11812AiProv()"><option value="ollama">Local (Ollama)</option><option value="openai">OpenAI-compatible API</option></select></div>
          <div class="field"><label>Answer timeout (seconds)</label><input id="mh_ai_timeout" type="number" min="10" max="300" placeholder="60"></div>
          <div class="field mh-ai-ol"><label>Ollama address</label><input id="mh_ai_ollama_url" type="text" maxlength="200" placeholder="http://localhost:11434"></div>
          <div class="field mh-ai-ol" id="mh_ai_ollama_model_field"><label>Model</label>
            <div class="mh-ai-row"><select id="mh_ai_ollama_pick" onchange="nk11812AiPick()"><option value="">Looking for installed models…</option></select>
              <button class="icon-btn" type="button" id="mh_ai_models_refresh" onclick="nk11812AiModels(true)">Refresh</button></div>
            <input id="mh_ai_ollama_model" type="text" maxlength="100" placeholder="e.g. qwen2.5:7b or llama3.1:8b" hidden>
            <div class="mini-note" id="mh_ai_models_note"></div>
            <div class="mini-note" id="mh_ai_model_hint" hidden></div></div>
          <div class="field mh-ai-oa" hidden><label>API base URL</label><input id="mh_ai_openai_base" type="text" maxlength="200" placeholder="https://api.openai.com/v1"></div>
          <div class="field mh-ai-oa" hidden><label>Model</label><input id="mh_ai_openai_model" type="text" maxlength="100" placeholder="gpt-4o-mini" list="mh_ai_models"></div>
          <div class="field mh-ai-oa" hidden style="grid-column:1/-1"><label>API key (kept on this computer only, never shown again) <span class="nk-tiny" id="mh_ai_keystate"></span></label>
            <div class="mh-ai-row"><input id="mh_ai_key" type="password" maxlength="400" autocomplete="off" placeholder="paste a new key"><button class="icon-btn" type="button" onclick="nk11812SaveKey(false)">Save key</button><button class="icon-btn" type="button" onclick="nk11812SaveKey(true)">Remove</button></div></div>
        </div>
        <datalist id="mh_ai_models"></datalist>
        <h4 style="margin:10px 0 4px">Daily report</h4>
        <div class="nk-row">
          <label class="field-check"><input type="checkbox" id="mh_ai_rep"><span>Make a daily report</span></label>
          <label class="field-check"><input type="checkbox" id="mh_ai_rep_ai" checked><span>Let the AI write it (plain summary when it's off or doesn't answer)</span></label>
          <label class="field-check"><input type="checkbox" id="mh_ai_rep_notify"><span>Also send it through notifications / webhooks</span></label>
        </div>
        <div class="pool-grid"><div class="field"><label>Time (this computer's clock)</label><input id="mh_ai_rep_time" type="time" value="07:00"></div></div>
        <div class="row-actions"><button class="add-btn" type="button" onclick="nk11812AiSave()">Save</button><button class="icon-btn" type="button" onclick="nk11812AiTest()">Test connection</button></div>
        <div class="mini-note" id="mhAiSetNote"></div>
      </div>
"""

NK11812_JS = r"""
const NK11812 = {aiFilled: false, chat: [], busy: false, status: null, lastRepTs: null, modelsUrl: null, modelsTimer: 0, modelsBusy: false};
function nk11812IpLink(d) {
  const url = d.web_url || (d.ip ? "http://" + d.ip + "/" : "");
  if (!url) return esc(d.ip);
  return `<a class="mh-ip" href="${esc(url)}" target="_blank" rel="noopener noreferrer" title="Open this miner's own web page" data-dev="${esc(d.name)}" onclick="return nk11812OpenWeb(event, this)">${esc(d.ip)}</a>`;
}
function nk11812OpenWeb(ev, el) {
  if (!window.pywebview) return true;  // a normal browser opens the link in a new tab
  ev.preventDefault();
  post("/api/nk/device/open-web", {device: el.dataset.dev}).then(r => { if (!r.ok && typeof nkShowToast === "function") nkShowToast(r.error || "Couldn't open the browser", "err"); })
    .catch(e => { if (typeof nkShowToast === "function") nkShowToast(e.message, "err"); });
  return false;
}
function nk11812RestartBtn(d, online) {
  const r = d.restart || {};
  if (!r.supported) return `<button class="icon-btn mh-restart" type="button" disabled title="${esc(r.why || "Restart isn't available for this firmware")}">Restart</button>`;
  return `<button class="icon-btn mh-restart" type="button" data-dev="${esc(d.name)}" title="Restart (reboot) this miner${r.how === "braiins" ? " through Braiins OS" : ""}" onclick="nk11812Restart(this.dataset.dev)">Restart</button>`;
}
async function nk11812Restart(name) {
  if (!confirm(`Are you sure you want to restart "${name}"?\n\nIt stops hashing for a minute or two while it reboots.`)) return;
  try {
    const r = await post("/api/nk/device/restart", {device: name, confirm: true});
    if (typeof nkShowToast === "function") nkShowToast(r.dry_run ? (r.result || "Dry run: nothing was sent") : `Restart sent to ${name}`, r.ok ? "" : "err");
  } catch (e) { alert("Restart failed: " + e.message); }
}
const NK11813_CAP_WHY = {dps: "Braiins DPS lowered it", tuning: "Braiins tuner still profiling", cooling: "Braiins cooling limit",
  max_limit: "above Braiins' max (model/PSU)", saved_lower: "Braiins' saved target is lower", unknown: "Braiins is capping it"};
function nk11812CapTile(d) {
  if (!d.bos_cap_note) {
    // v1.18.1.3: right after a change (or a time-of-use window ending) Braiins is ramping, which is not a cap
    if (d.bos_ramping_sec > 0 && d.bos_requested_w && d.power_limit_w && d.power_limit_w < d.bos_requested_w - 25)
      return `<div class="metric"><label>Power target</label><div class="val" style="font-size:.95rem">${esc(d.power_limit_w)} W → ${esc(d.bos_requested_w)} W</div><div class="mh-cap-chip mh-ramp-chip" title="Braiins is ramping to the new power target; Swarm Hub gives it a few minutes before checking for a cap.">ramping · ${esc(Math.ceil(d.bos_ramping_sec / 60))} min grace</div></div>`;
    return "";
  }
  const why = NK11813_CAP_WHY[d.bos_reason_kind] || "Braiins is capping it";
  const b = d.bos_braiins || {}, c = b.cooling || {};
  const temps = b.highest_c != null ? ` Braiins' hottest ${b.highest_location || "sensor"}: ${b.highest_c} °C` + (c.hot_c != null ? ` (Hot ${c.hot_c} °C${c.target_c != null ? ", target " + c.target_c + " °C" : ""})` : "") + "." : "";
  return `<div class="metric"><label>Power target</label><div class="val mh-cap-note" style="font-size:.95rem">${esc(d.bos_holding_w ?? d.power_limit_w ?? "?")} W held</div><div class="mh-cap-chip" title="${esc(d.bos_cap_note + temps)}">asked ${esc(d.bos_requested_w ?? "?")} W · ${esc(why)}</div></div>`;
}
function nk11812UsHint(a) {
  const k = a.kind || "";
  const h = {ssl: "The pool's certificate couldn't be checked on this computer. Update Swarm Hub (it brings its own certificate list) or Windows, and check that no antivirus/proxy intercepts HTTPS.",
    dns: "This computer couldn't look up the pool's server name: check the internet connection / DNS.",
    timeout: "The pool didn't answer in time; it will try again.",
    refused: "The connection was refused (firewall or the pool's server is down).",
    not_found: "The pool has no stats for this address yet (new address, or no shares sent to this pool so far)."}[k];
  return h ? `<div class="nk-us-hint">${esc(h)} Settings → Pool user stats → Test pool connections checks every pool.</div>` : "";
}
async function nk11812CheckPools() {
  const out = $("nkUsCheckOut"); if (out) out.innerHTML = "Testing the pool servers…";
  try {
    const r = await post("/api/nk/userstats/check", {});
    const t = r.tls || {};
    out.innerHTML = (r.results || []).map(x => `<div class="${x.ok ? "ok" : "bad"}">${x.ok ? "✓" : "✗"} ${esc(x.pool)} <span class="nk-tiny">${esc(x.host || "")}</span> — ${esc(x.result || "")}${x.ms != null ? ` (${esc(x.ms)} ms)` : ""}</div>`).join("")
      + `<div class="mini-note">Certificates: ${esc(t.bundled_roots ?? "?")} bundled + ${esc(t.os_roots ?? "?")} from the system${t.certifi ? " + certifi" : ""} · ${esc(t.openssl || "")}</div>`;
  } catch (e) { if (out) out.innerHTML = `<div class="bad">${esc(e.message)}</div>`; }
}
function nk11812AiProv() {
  const o = $("mh_ai_provider").value === "openai";
  document.querySelectorAll(".mh-ai-oa").forEach(e => e.hidden = !o);
  document.querySelectorAll(".mh-ai-ol").forEach(e => e.hidden = o);
  if (!o) nk11812AiModels();
  else if (typeof nk11812AiOpenAiModels === "function") nk11812AiOpenAiModels();
}
function nk11812AiOllamaModel() {
  const pick = $("mh_ai_ollama_pick"), box = $("mh_ai_ollama_model");
  if (pick && !pick.hidden && pick.value && pick.value !== "__other__") return pick.value.trim();
  return box ? box.value.trim() : "";
}
function nk11812AiHookUrl() {
  const el = $("mh_ai_ollama_url");
  if (!el || el.dataset.modelsHook) return;
  el.dataset.modelsHook = "1";
  el.addEventListener("change", () => nk11812AiModels(true));
  el.addEventListener("input", () => { clearTimeout(NK11812.modelsTimer); NK11812.modelsTimer = setTimeout(() => nk11812AiModels(true), 700); });
}
function nk11812AiModelLabel(m) {
  return (m.name || "") + (m.size_text ? ` (${m.size_text})` : "");
}
function nk11812AiSameModel(a, b) {
  const bare = x => String(x || "").replace(/:latest$/, "");
  return a && b && (a === b || a === b + ":latest" || b === a + ":latest" || bare(a) === bare(b));
}
function nk11812AiFillPick(current, r) {
  const pick = $("mh_ai_ollama_pick"), box = $("mh_ai_ollama_model"), note = $("mh_ai_models_note");
  const rows = r.models || [];
  const reachable = r.reachable;
  if (note) note.textContent = [r.message, r.hint].filter(Boolean).join(" ");
  if (!reachable) {
    if (pick) pick.hidden = true;
    if (box) { box.hidden = false; if (current) box.value = current; }
    return;
  }
  if (pick) pick.hidden = false;
  let html = "";
  if (!rows.length) html += `<option value="">No models installed</option>`;
  else if (!current) html += `<option value="">Choose a model…</option>`;
  let matched = "";
  for (const m of rows) {
    const sel = nk11812AiSameModel(m.name, current);
    if (sel) matched = m.name;
    html += `<option value="${esc(m.name)}"${sel ? " selected" : ""}>${esc(nk11812AiModelLabel(m))}</option>`;
  }
  if (current && !matched) html += `<option value="${esc(current)}" selected>${esc(current)} (not installed)</option>`;
  html += `<option value="__other__">Other…</option>`;
  if (pick) pick.innerHTML = html;
  if (box) { box.hidden = true; if (current) box.value = current; }
  if (typeof nk11817ModelHint === "function") nk11817ModelHint();
}
function nk11812AiPick() {
  const pick = $("mh_ai_ollama_pick"), box = $("mh_ai_ollama_model");
  if (!pick || !box) return;
  if (pick.value === "__other__") { box.hidden = false; box.focus(); }
  else { box.hidden = true; box.value = pick.value; }
  if (typeof nk11817ModelHint === "function") nk11817ModelHint();
}
async function nk11812AiModels(force) {
  if (!$("mh_ai_provider") || $("mh_ai_provider").value !== "ollama") return;
  const url = ($("mh_ai_ollama_url") && $("mh_ai_ollama_url").value.trim()) || "";
  const current = nk11812AiOllamaModel();
  if (!force && NK11812.modelsUrl === url && NK11812.modelsLoaded) return;
  if (NK11812.modelsBusy) { NK11812.modelsPending = true; return; }
  NK11812.modelsBusy = true;
  const note = $("mh_ai_models_note");
  if (note && !NK11812.modelsLoaded) note.textContent = "Looking for installed models…";
  try {
    const r = await post("/api/nk/ai/models", {settings: nk11812AiBody()});
    NK11812.modelsUrl = url;
    NK11812.modelsLoaded = true;
    nk11812AiFillPick(current, r);
  } catch (e) {
    nk11812AiFillPick(current, {reachable: false, models: [], message: e.message || "Ollama not running at that address.",
      hint: "Start Ollama and run e.g. `ollama pull llama3.2` on that computer, then press Refresh."});
  }
  NK11812.modelsBusy = false;
  if (NK11812.modelsPending) { NK11812.modelsPending = false; nk11812AiModels(true); }
}
async function nk11812AiOpenAiModels() {
  const dl = $("mh_ai_models");
  if (!dl) return;
  try {
    const r = await post("/api/nk/ai/models", {settings: nk11812AiBody()});
    if (r.ok && r.models && r.models.length) dl.innerHTML = r.models.map(m => `<option value="${esc(m.name || m)}">`).join("");
  } catch (e) {}
}
function nk11812AiFill(s, st) {
  if (!s || NK11812.aiFilled || !$("mh_ai_enabled")) return;
  NK11812.aiFilled = true;
  const r = s.report || {};
  $("mh_ai_enabled").checked = !!s.enabled; $("mh_ai_mask").checked = s.mask_ips !== false; $("mh_ai_remote").checked = !!s.allow_remote_chat;
  $("mh_ai_provider").value = s.provider || "ollama"; $("mh_ai_timeout").value = s.timeout_sec ?? 60;
  $("mh_ai_ollama_url").value = s.ollama_url || ""; $("mh_ai_ollama_model").value = s.ollama_model || ""; nk11812AiHookUrl();
  $("mh_ai_openai_base").value = s.openai_base || ""; $("mh_ai_openai_model").value = s.openai_model || "";
  $("mh_ai_rep").checked = !!r.enabled; $("mh_ai_rep_ai").checked = r.use_ai !== false; $("mh_ai_rep_notify").checked = !!r.notify; $("mh_ai_rep_time").value = r.time || "07:00";
  nk11812AiProv();
}
function nk11812AiBody() {
  const t = Number($("mh_ai_timeout").value);
  return {enabled: $("mh_ai_enabled").checked, provider: $("mh_ai_provider").value, ollama_url: $("mh_ai_ollama_url").value.trim(), ollama_model: nk11812AiOllamaModel(),
    openai_base: $("mh_ai_openai_base").value.trim(), openai_model: $("mh_ai_openai_model").value.trim(), timeout_sec: Number.isFinite(t) && $("mh_ai_timeout").value !== "" ? t : 60,
    mask_ips: $("mh_ai_mask").checked, allow_remote_chat: $("mh_ai_remote").checked,
    report: {enabled: $("mh_ai_rep").checked, use_ai: $("mh_ai_rep_ai").checked, notify: $("mh_ai_rep_notify").checked, time: $("mh_ai_rep_time").value || "07:00"}};
}
function nk11812AiSave() { nkSave({ai: nk11812AiBody()}, "mhAiSetNote", "AI helper saved"); NK11812.aiFilled = false; }
async function nk11812SaveKey(remove) {
  const k = remove ? "" : $("mh_ai_key").value.trim();
  if (!remove && !k) { nkNote("mhAiSetNote", "Paste a key first.", "err"); return; }
  try { const r = await post("/api/nk/ai/key", {key: k}); $("mh_ai_key").value = ""; nkNote("mhAiSetNote", r.has_key ? "Key saved on this computer." : "Key removed.", "ok"); nk11812KeyState(r.has_key); }
  catch (e) { nkNote("mhAiSetNote", e.message, "err"); }
}
function nk11812KeyState(has) { const el = $("mh_ai_keystate"); if (el) el.textContent = has ? "(a key is saved)" : "(no key saved)"; }
async function nk11812AiTest() {
  nkNote("mhAiSetNote", "Testing…", "");
  try {
    const r = await post("/api/nk/ai/test", {settings: nk11812AiBody()});
    nkNote("mhAiSetNote", (r.ok ? "✓ " : "⚠ ") + (r.message || "") + (r.ms != null ? ` (${r.ms} ms)` : ""), r.ok ? "ok" : "err");
    const names = (r.model_rows && r.model_rows.length) ? r.model_rows.map(m => m.name) : (r.models || []);
    const dl = $("mh_ai_models"); if (dl) dl.innerHTML = names.map(m => `<option value="${esc(m)}">`).join("");
    if ($("mh_ai_provider") && $("mh_ai_provider").value === "ollama") nk11812AiFillPick(nk11812AiOllamaModel(), {
      reachable: r.reachable, models: r.model_rows || (r.models || []).map(n => ({name: n})), message: r.message, hint: ""});
  } catch (e) { nkNote("mhAiSetNote", e.message, "err"); }
}
function nk11812ChatRender() {
  const el = $("mhAiChat"); if (!el) return;
  if (!NK11812.chat.length) return;
  el.innerHTML = NK11812.chat.map(m => `<div class="mh-ai-msg ${m.err ? "err" : m.role}">${esc(m.content)}</div>`).join("");
  el.scrollTop = el.scrollHeight;
}
async function nk11812Ask() {
  const q = $("mhAiQ").value.trim(); if (!q || NK11812.busy) return;
  NK11812.busy = true; $("mhAiSend").disabled = true; $("mhAiQ").value = "";
  const hist = NK11812.chat.filter(m => !m.err).slice(-8).map(m => ({role: m.role, content: m.content}));
  NK11812.chat.push({role: "user", content: q}); nk11812ChatRender(); nkNote("mhAiChatNote", "Thinking…", "");
  try {
    const r = await post("/api/nk/ai/chat", {question: q, history: hist});
    if (r.ok) { NK11812.chat.push({role: "assistant", content: r.answer}); nkNote("mhAiChatNote", `${r.provider} · ${r.model} · ${(r.ms / 1000).toFixed(1)} s`, ""); }
    else { NK11812.chat.push({role: "assistant", content: r.error || "No answer", err: true}); nkNote("mhAiChatNote", "", ""); }
  } catch (e) { NK11812.chat.push({role: "assistant", content: e.message, err: true}); nkNote("mhAiChatNote", "", ""); }
  NK11812.busy = false; $("mhAiSend").disabled = false; nk11812ChatRender();
}
async function nk11812RunReport() {
  try { const r = await post("/api/nk/ai/report/run", {}); if (typeof nkShowToast === "function") nkShowToast(r.ok ? "Making the report…" : (r.error || "busy")); NK11812.lastRepTs = null; setTimeout(nk11812LoadReports, 1500); }
  catch (e) { if (typeof nkShowToast === "function") nkShowToast(e.message, "err"); }
}
function nk11812RepHtml(r) { return `<div class="mini-note">${esc(typeof nkWhen === "function" ? nkWhen(r.ts) : r.day)}${r.source === "ai" ? " · written by the AI" : " · plain summary"}${r.note ? " · " + esc(r.note) : ""}</div><div class="mh-ai-report">${esc(r.text)}</div>`; }
async function nk11812LoadReports() {
  try {
    const r = await (await fetch("/api/nk/ai")).json();
    const reps = r.reports || [];
    if (!reps.length) return;
    const last = reps[0];
    $("mhAiReport").textContent = last.text;
    $("mhAiRepWhen").textContent = (typeof nkWhen === "function" ? nkWhen(last.ts) : last.day) + (last.source === "ai" ? " · written by the AI" : " · plain summary") + (last.note ? " · " + last.note : "");
    const older = reps.slice(1);
    $("mhAiOlder").hidden = !older.length;
    $("mhAiOlderBody").innerHTML = older.map(nk11812RepHtml).join("");
    NK11812.lastRepTs = last.ts;
  } catch (e) {}
}
function nk11812Render(data) {
  const nk = data && data.nk; if (!nk) return;
  const ai = nk.ai || {};
  if (nk.settings && nk.settings.ai) nk11812AiFill(nk.settings.ai, ai);
  nk11812KeyState(!!ai.has_key);
  const panel = $("mhAI"); if (!panel) return;
  const show = !!(ai.enabled || ai.report_enabled || ai.last_report);
  panel.hidden = !show;
  if (!show) return;
  $("mhAiChatBox").hidden = !ai.enabled;
  $("mhAiNote").textContent = ai.enabled ? `Read-only helper · ${ai.provider_label || ""}${ai.model ? " · " + ai.model : ""}` + (ai.report_enabled ? ` · daily report at ${ai.report_time}` : "")
    : (ai.report_enabled ? `Daily report at ${ai.report_time} (plain summary; turn on the AI helper for a written one)` : "");
  const lr = ai.last_report;
  if (lr && lr.ts !== NK11812.lastRepTs) nk11812LoadReports();
}
(function nk11812HookSettingsOpen() {
  const btn = $("settingsOpenBtn");
  if (!btn || btn.dataset.aiModelsHook) return;
  btn.dataset.aiModelsHook = "1";
  const prev = btn.onclick;
  btn.onclick = function (ev) {
    if (typeof prev === "function") prev.call(this, ev);
    if (typeof nk11812AiModels === "function" && $("mh_ai_provider") && $("mh_ai_provider").value === "ollama") nk11812AiModels();
  };
})();

"""


def inject11812(html: str) -> str:
    """Apply the v1.18.1.2 UI on top of the v1.18.1.1 dashboard HTML."""
    def rep(old: str, new: str, count: int = 1) -> None:
        nonlocal html
        if old not in html:
            raise RuntimeError(f"v1.18.1.2 dashboard injection point missing: {old[:70]!r}")
        html = html.replace(old, new, count)

    rep('      <div class="settings-box nk-set" id="nkSetUpdates">', NK11812_SETTINGS_HTML + '      <div class="settings-box nk-set" id="nkSetUpdates">')
    rep('  <section class="nk-panel" id="nkUserStats" hidden>', NK11812_PANEL_HTML.lstrip("\n") + '  <section class="nk-panel" id="nkUserStats" hidden>')
    rep("</style>", NK11812_CSS + "</style>")
    rep('  if (typeof nk11811Render === "function") nk11811Render(data);', '  if (typeof nk11811Render === "function") nk11811Render(data);\n  if (typeof nk11812Render === "function") nk11812Render(data);')
    rep('  if (typeof nk11811Tile === "function") { const pt = nk11811Tile(d); if (pt) t.push(pt); }', '  if (typeof nk11811Tile === "function") { const pt = nk11811Tile(d); if (pt) t.push(pt); }\n  if (typeof nk11812CapTile === "function") { const ct = nk11812CapTile(d); if (ct) t.push(ct); }')
    rep("\nrefresh();\nsetInterval(refresh, 3000);\n</script>", NK11812_JS + "\nrefresh();\nsetInterval(refresh, 3000);\n</script>")
    return html
