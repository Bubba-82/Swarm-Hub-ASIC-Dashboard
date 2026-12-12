"""v1.18.1.6 dashboard additions (DIG-30): quick questions, deep links, Apply/Cancel suggestion cards, thumbs up/down,
notes editor + feedback export in Settings → AI helper, and the "TOU limited" tag on machine cards."""
from __future__ import annotations

NK11816_CSS = r"""
.mh-quick{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}
.mh-quick button{font-size:.8rem}
.mh-ai-x{margin:4px 0 8px;display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.mh-link{font-size:.78rem;padding:2px 8px;border-radius:10px;border:1px solid var(--accent,#4aa3ff);background:transparent;color:var(--accent,#4aa3ff);cursor:pointer}
.mh-sug{border:1px solid var(--warn,#d9a400);border-radius:8px;padding:6px 8px;margin:4px 0;font-size:.82rem;width:100%}
.mh-sug .mh-sug-btns{display:flex;gap:6px;margin-top:4px}
.mh-thumb{font-size:.8rem;padding:1px 6px;border-radius:8px;border:1px solid var(--border,#444);background:transparent;cursor:pointer}
.mh-thumb.on{border-color:var(--accent,#4aa3ff)}
.mh-flash{outline:2px solid var(--accent,#4aa3ff);outline-offset:3px;transition:outline-color 1.5s}
.nk-badge.toulim{border-color:#d9a400;color:#d9a400}
.mh-note-row{display:flex;gap:6px;align-items:center;margin:3px 0}
.mh-note-row input{flex:1}
"""

NK11816_QUICK_HTML = r"""
    <div class="mh-quick" id="mhQuick">
      <button class="icon-btn" type="button" onclick="nk11814RunDiag()">Run diagnostics</button>
      <button class="icon-btn" type="button" onclick="nk11816Quick('hr_drop', this.textContent)">Why did my hashrate drop?</button>
      <button class="icon-btn" type="button" onclick="nk11816Quick('tou', this.textContent)">Explain TOU</button>
      <button class="icon-btn" type="button" onclick="nk11816Quick('luck', this.textContent)">How's my pool luck?</button>
      <button class="icon-btn" type="button" onclick="nk11816Quick('tuner', this.textContent)">What did the tuner do?</button>
      <button class="icon-btn" type="button" onclick="nk11816Quick('check', this.textContent)">What should I check today?</button>
    </div>
"""

NK11816_SETTINGS_HTML = r"""
        <h4 style="margin:12px 0 4px">Helper memory, suggestions &amp; feedback</h4>
        <div class="nk-row">
          <label class="field-check"><input type="checkbox" id="mh_ai_use_notes" checked><span>Use my notes in answers and reports</span></label>
          <label class="field-check"><input type="checkbox" id="mh_ai_suggest"><span>Let the helper suggest changes (Apply/Cancel cards)</span></label>
        </div>
        <div class="mini-note">Suggestion cards are off by default. When on, the helper may propose a change to an alert setting or a machine's caps &amp; targets; nothing changes until you press Apply, and Apply goes through the same checks as changing it by hand (limits, NerdOCTAxe opt-in; the tuner still steps at most every 60 s, keeps its temperature gates and the time-of-use cap). Every apply is written to the event log.</div>
        <div class="field" style="margin-top:6px"><label>Notes the helper remembers (stored on this computer; e.g. "Gamma 3 is unplugged for repair")</label>
          <div id="mh_ai_notes"></div>
          <div class="mh-note-row"><input id="mh_ai_note_new" type="text" maxlength="280" placeholder="Add a note…" onkeydown="if(event.key==='Enter'){event.preventDefault();nk11816NoteAdd();}"><button class="icon-btn" type="button" onclick="nk11816NoteAdd()">Add note</button></div></div>
        <div class="row-actions"><button class="icon-btn" type="button" id="mh_ai_fb_export" onclick="nk11816FeedbackExport()">Export feedback</button><span class="nk-tiny" id="mh_ai_fb_counts"></span></div>
        <div class="mini-note" id="mhAiNotesNote"></div>
"""

NK11816_JS = r"""
// ---- v1.18.1.6: quick questions, deep links, suggestion cards, feedback, notes, TOU tag ----
const NK11816 = {notesSig: ""};
// v1.18.1.7: a gentle hint for very small local models (no default is changed)
function nk11817ModelName() {
  return (typeof nk11812AiOllamaModel === "function") ? nk11812AiOllamaModel() : (($("mh_ai_ollama_model") && $("mh_ai_ollama_model").value) || "");
}
function nk11817ModelHint() {
  const box = $("mh_ai_model_hint");
  if (!box) return;
  const v = nk11817ModelName();
  const small = $("mh_ai_provider") && $("mh_ai_provider").value === "ollama" && (/(?:^|[:\-_ ])(?:0\.\d|1(?:\.\d)?|2(?:\.\d)?|3(?:\.\d)?)b\b/i.test(v || "") || /^llama3\.2(?::latest)?$/i.test((v || "").trim()));
  box.hidden = !small;
  if (small) box.textContent = "Small models (about 3 billion parameters or less) often mix up facts, for example past alerts and the current state. Swarm Hub checks and corrects what it can, and builds the important answers itself, but a larger model such as llama3.1:8b or qwen2.5:7b answers more reliably if this computer has the memory for it (7-8B models run on the CPU, slowly, without a big graphics card). Nothing is changed for you.";
}
function nk11816Open(anchor, device) {
  let el = null;
  if (device) el = Array.from(document.querySelectorAll(".card[data-device]")).find(c => c.dataset.device === device) || null;
  else el = $(anchor);
  if (!el) { if (typeof nkShowToast === "function") nkShowToast(device ? `No card for ${device} right now` : "That part of the dashboard is hidden (turn it on in Settings → Layout)", "err"); return; }
  const sp = $("settingsPanel");
  if (sp && sp.contains(el)) { settingsPanelOpen = true; sp.hidden = false; }
  const target = el.closest(".settings-box") || el.closest("section") || el;
  if (target.hidden) { if (typeof nkShowToast === "function") nkShowToast("That panel is hidden right now (it appears when the feature is on)", "err"); return; }
  target.scrollIntoView({behavior: "smooth", block: "start"});
  target.classList.add("mh-flash"); setTimeout(() => target.classList.remove("mh-flash"), 2200);
}
function nk11816Msg(m, i) {
  const base = `<div class="mh-ai-msg ${m.err ? "err" : m.role}">${esc(m.content)}</div>`;
  const x = m.x; if (!x || m.role !== "assistant") return base;
  const bits = [];
  for (const l of x.links || []) bits.push(`<button class="mh-link" type="button" data-a="${esc(l.anchor || "")}" data-d="${esc(l.device || "")}" onclick="nk11816Open(this.dataset.a, this.dataset.d)">Open ${esc(l.kind === "card" ? l.label + " card" : l.label)}</button>`);
  if (x.source === "code") bits.push(`<span class="nk-tiny">Swarm Hub's own facts${x.note ? " · " + esc(x.note) : ""}</span>`);
  if (x.id) bits.push(`<button class="mh-thumb ${m.vote === "up" ? "on" : ""}" type="button" title="Good answer" onclick="nk11816Vote(${i}, 'up')">👍</button><button class="mh-thumb ${m.vote === "down" ? "on" : ""}" type="button" title="Bad answer" onclick="nk11816Vote(${i}, 'down')">👎</button>`);
  let cards = "";
  for (const s of x.suggestions || []) {
    const st = s.status || "pending";
    cards += `<div class="mh-sug"><b>Suggested change:</b> ${esc(s.label || "")} <span class="nk-tiny">(${esc(s.where || "")})</span>${s.type === "setting" ? ` <span class="nk-tiny">now ${esc(String(s.old))} → ${esc(String(s.value))}</span>` : ""}
      ${s.why ? `<div class="nk-tiny">${esc(s.why)}</div>` : ""}
      <div class="mh-sug-btns">${st === "pending" ? `<button class="add-btn" type="button" onclick="nk11816Apply(${i}, '${esc(s.id)}')">Apply</button><button class="icon-btn" type="button" onclick="nk11816Cancel(${i}, '${esc(s.id)}')">Cancel</button>` : `<span class="nk-tiny">${esc(st)}</span>`}</div></div>`;
  }
  return base + (bits.length || cards ? `<div class="mh-ai-x">${bits.join("")}${cards}</div>` : "");
}
function nk11816Sug(i, id) { const m = NK11812.chat[i]; return m && m.x ? (m.x.suggestions || []).find(s => s.id === id) : null; }
async function nk11816Apply(i, id) {
  const s = nk11816Sug(i, id); if (!s) return;
  if (!confirm(`Apply this change?\n\n${s.label}\n(${s.where})`)) return;
  try { const r = await post("/api/nk/ai/suggestion/apply", {id}); s.status = "applied"; if (typeof nkShowToast === "function") nkShowToast("Applied: " + s.label, "ok"); }
  catch (e) { s.status = "not applied: " + e.message; if (typeof nkShowToast === "function") nkShowToast(e.message, "err"); }
  nk11812ChatRender();
}
async function nk11816Cancel(i, id) {
  const s = nk11816Sug(i, id); if (!s) return;
  try { await post("/api/nk/ai/suggestion/cancel", {id}); } catch (e) {}
  s.status = "cancelled"; nk11812ChatRender();
}
async function nk11816Vote(i, vote) {
  const m = NK11812.chat[i]; if (!m || !m.x || !m.x.id) return;
  try { const r = await post("/api/nk/ai/feedback", {id: m.x.id, vote}); m.vote = vote; nk11816Counts(r.counts); if (typeof nkShowToast === "function") nkShowToast("Thanks - saved on this computer", "ok"); }
  catch (e) { if (typeof nkShowToast === "function") nkShowToast(e.message, "err"); }
  nk11812ChatRender();
}
async function nk11816Quick(id, label) {
  if (NK11812.busy) return;
  NK11812.busy = true; NK11812.chat.push({role: "user", content: label}); $("mhAiChatBox").hidden = false; nk11812ChatRender(); nkNote("mhAiChatNote", "Thinking…", "");
  try {
    const r = await post("/api/nk/ai/quick", {id});
    if (r.ok) { NK11812.chat.push({role: "assistant", content: r.answer, x: r}); nkNote("mhAiChatNote", r.source === "code" ? (r.model === "live status" ? "Answered by Swarm Hub from the live status (no AI needed)" : "Built by Swarm Hub from its own checks (not written by the AI)") : `${r.provider || ""} · ${r.model || ""}`, ""); }
    else { NK11812.chat.push({role: "assistant", content: r.error || "No answer", err: true}); nkNote("mhAiChatNote", "", ""); }
  } catch (e) { NK11812.chat.push({role: "assistant", content: e.message, err: true}); nkNote("mhAiChatNote", "", ""); }
  NK11812.busy = false; nk11812ChatRender();
}
function nk11816Counts(c) { const el = $("mh_ai_fb_counts"); if (el && c) el.textContent = ` ${c.up || 0} 👍 · ${c.down || 0} 👎 saved`; }
function nk11816Notes(notes) {
  const el = $("mh_ai_notes"); if (!el) return;
  const sig = JSON.stringify(notes || []); if (sig === NK11816.notesSig) return; NK11816.notesSig = sig;
  if (document.activeElement && el.contains(document.activeElement)) return;
  el.innerHTML = (notes || []).map(n => `<div class="mh-note-row"><input type="text" maxlength="280" value="${esc(n.text)}" data-id="${esc(n.id)}"><button class="icon-btn" type="button" onclick="nk11816NoteSave(this)">Save</button><button class="icon-btn danger" type="button" onclick="nk11816NoteDel('${esc(n.id)}')">Delete</button></div>`).join("") || "<div class='nk-tiny'>No notes yet. Tell the helper e.g. \"Gamma 3 is unplugged for repair\", or add one here.</div>";
}
async function nk11816NotesPost(body, msg) {
  try { const r = await post("/api/nk/ai/notes", body); NK11816.notesSig = ""; nk11816Notes(r.notes); nkNote("mhAiNotesNote", msg, "ok"); }
  catch (e) { nkNote("mhAiNotesNote", e.message, "err"); }
}
function nk11816NoteAdd() { const i = $("mh_ai_note_new"); const t = i.value.trim(); if (!t) return; i.value = ""; nk11816NotesPost({text: t}, "Note saved."); }
function nk11816NoteSave(btn) { const inp = btn.parentElement.querySelector("input"); nk11816NotesPost({id: inp.dataset.id, text: inp.value}, "Note updated."); }
function nk11816NoteDel(id) { if (confirm("Delete this note?")) nk11816NotesPost({id, delete: true}, "Note deleted."); }
async function nk11816FeedbackExport() {
  try {
    const r = await (await fetch("/api/nk/ai/feedback/export")).json();
    if (!r.ok) throw new Error(r.error || "export failed");
    const blob = new Blob([JSON.stringify(r, null, 1)], {type: "application/json"});
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "swarm-hub-ai-feedback.json"; document.body.appendChild(a); a.click(); a.remove();
    nkNote("mhAiNotesNote", `Exported ${(r.feedback || []).length} answer(s).`, "ok");
  } catch (e) { nkNote("mhAiNotesNote", e.message, "err"); }
}
function nk11816TouTag(ex) {
  const t = ex && ex.tou; if (!t || !(t.limited || t.alert_phase === "ramp")) return "";
  const exp = t.expected_ghs ? ` · expected ≈ ${Number(t.expected_ghs) >= 1000 ? (Number(t.expected_ghs) / 1000).toFixed(2) + " TH/s" : Number(t.expected_ghs).toFixed(0) + " GH/s"}` : "";
  const tip = t.alerts_paused ? "Hashrate-drop alerts are paused while time-of-use limits this machine (Settings → Time-of-Use Schedule)."
    : "A time-of-use window limits this machine; the hashrate-drop alert compares with the hashrate expected at the limit, so it still alerts when the machine is well below that or offline.";
  return `<span class="nk-badge toulim" title="${esc(tip)}">${esc(t.label || "TOU limited")}${t.cap_text ? " · " + esc(t.cap_text) : ""}${esc(exp)}${t.alerts_paused ? " · alerts paused" : ""}</span>`;
}
function nk11816Render(data) {
  const ai = data && data.nk && data.nk.ai; if (!ai) return;
  nk11816Notes(ai.notes || []);
  nk11816Counts(ai.feedback);
}
"""


def inject11816(html: str) -> str:
    """Apply the v1.18.1.6 UI on top of the v1.18.1.5 dashboard HTML."""
    def rep(old: str, new: str, count: int = 1) -> None:
        nonlocal html
        if old not in html:
            raise RuntimeError(f"v1.18.1.6 dashboard injection point missing: {old[:70]!r}")
        if count and html.count(old) != count:
            raise RuntimeError(f"v1.18.1.6 dashboard injection point found {html.count(old)} times, expected {count}: {old[:70]!r}")
        html = html.replace(old, new)

    rep("</style>", NK11816_CSS + "</style>")
    # quick questions above the chat
    rep('      <div id="mhAiChatBox"><h4 style="margin:4px 0">Ask about your machines</h4>',
        '      <div id="mhAiChatBox"><h4 style="margin:4px 0">Ask about your machines</h4>' + NK11816_QUICK_HTML)
    rep('$("mhAiChatBox").hidden = !ai.enabled;', '$("mhAiChatBox").hidden = !ai.enabled && !NK11812.chat.length;')
    # chat: keep the whole answer (links, suggestion cards, id for feedback) and render the extras
    rep('if (r.ok) { NK11812.chat.push({role: "assistant", content: r.answer});', 'if (r.ok) { NK11812.chat.push({role: "assistant", content: r.answer, x: r});')
    rep('el.innerHTML = NK11812.chat.map(m => `<div class="mh-ai-msg ${m.err ? "err" : m.role}">${esc(m.content)}</div>`).join("");',
        'el.innerHTML = NK11812.chat.map((m, i) => (typeof nk11816Msg === "function") ? nk11816Msg(m, i) : `<div class="mh-ai-msg ${m.err ? "err" : m.role}">${esc(m.content)}</div>`).join("");')
    # the AI panel / settings text: the helper changes nothing by itself
    rep("Read-only: the helper can look, explain and suggest, it never changes a machine.",
        "The helper looks, explains and can suggest; it never changes anything by itself (a suggestion card changes only what you Apply).")
    rep("The helper can't change anything.</div>",
        "The helper can't change anything by itself; with suggestion cards on (off by default) you decide with Apply or Cancel.</div>")
    # settings: notes, suggestions, feedback
    rep('        <div class="mini-note" id="mhAiSetNote"></div>', '        <div class="mini-note" id="mhAiSetNote"></div>\n' + NK11816_SETTINGS_HTML)
    rep('$("mh_ai_remote").checked = !!s.allow_remote_chat;',
        '$("mh_ai_remote").checked = !!s.allow_remote_chat; if ($("mh_ai_suggest")) $("mh_ai_suggest").checked = !!s.suggestions; if ($("mh_ai_use_notes")) $("mh_ai_use_notes").checked = s.use_notes !== false; if (typeof nk11817ModelHint === "function") { nk11817ModelHint(); const mm = $("mh_ai_ollama_model"), pk = $("mh_ai_ollama_pick"); if (mm && !mm.dataset.hint) { mm.dataset.hint = "1"; mm.addEventListener("input", nk11817ModelHint); } if (pk && !pk.dataset.hint) { pk.dataset.hint = "1"; pk.addEventListener("change", nk11817ModelHint); } }')
    rep('mask_ips: $("mh_ai_mask").checked, allow_remote_chat: $("mh_ai_remote").checked,',
        'mask_ips: $("mh_ai_mask").checked, allow_remote_chat: $("mh_ai_remote").checked, suggestions: $("mh_ai_suggest") ? $("mh_ai_suggest").checked : false, use_notes: $("mh_ai_use_notes") ? $("mh_ai_use_notes").checked : true,')
    # "TOU limited" tag on the cards
    rep('  const cells = [];\n  if (badges.length) cells.push(',
        '  if (typeof nk11816TouTag === "function") { const tt = nk11816TouTag(ex); if (tt) badges.push(tt); }\n  const cells = [];\n  if (badges.length) cells.push(')
    rep('  if (typeof nk11812Render === "function") nk11812Render(data);',
        '  if (typeof nk11812Render === "function") nk11812Render(data);\n  if (typeof nk11816Render === "function") nk11816Render(data);')
    rep("\nrefresh();\nsetInterval(refresh, 3000);\n</script>", NK11816_JS + "\nrefresh();\nsetInterval(refresh, 3000);\n</script>")
    return html
