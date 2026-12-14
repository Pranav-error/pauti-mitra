// Officer PWA. Plain JS, no build step. Talks only to /api. Every value shown is escaped.
"use strict";
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const view = () => $("view");
let ME = null;

const STAGE_KN = {new: "ಹೊಸದು", consented: "ಒಪ್ಪಿಗೆ", family_recorded: "ಕುಟುಂಬ", land_found: "ಜಮೀನು ಸಿಕ್ಕಿದೆ",
  land_unchecked: "ಜಮೀನು ಪರಿಶೀಲಿಸಿಲ್ಲ", checked: "ಪರಿಶೀಲಿಸಲಾಗಿದೆ", confirmed: "ದೃಢಪಡಿಸಲಾಗಿದೆ", papers_ready: "ಕಾಗದ ಸಿದ್ಧ",
  visit_done: "ಭೇಟಿ ಆಗಿದೆ", in_progress: "ನಡೆಯುತ್ತಿದೆ", other_transfer: "ಬೇರೆ ವರ್ಗಾವಣೆ!", done: "ಪೂರ್ಣ"};
const STAGE_EN = {new: "New", consented: "Family agreed", family_recorded: "Family saved", land_found: "Land found", land_unchecked: "Land not checked",
  checked: "Checked", confirmed: "Family confirmed", papers_ready: "Papers ready", visit_done: "Visit done", in_progress: "Transfer in progress",
  other_transfer: "Someone else's sale pending", done: "Done"};
const when = iso => { const d = new Date(iso); return isNaN(d) ? iso : d.toLocaleString("en-IN", {dateStyle: "medium", timeStyle: "short"}); };
const chip = st => st ? `<span class="chip ${esc(st)}">${esc(STAGE_KN[st] || st)} · ${esc(STAGE_EN[st] || st)}</span>` : `<span class="chip">ಆರಂಭಿಸಿಲ್ಲ · not started</span>`;

async function call(method, path, body) {
  const r = await fetch(path, {method, headers: body ? {"Content-Type": "application/json"} : {}, body: body ? JSON.stringify(body) : undefined});
  if (r.status === 401 && !path.endsWith("/login")) { location.hash = "#/login"; throw new Error("log in"); }
  const data = (r.headers.get("content-type") || "").includes("json") ? await r.json() : {};
  if (!r.ok && !data.error) data.error = data.detail || `error ${r.status}`;
  return data;
}
const get = p => call("GET", p);
const post = (p, b) => call("POST", p, b || {});
const show = (id, html, isErr) => { $(id).innerHTML = isErr ? `<p class="err">${esc(html)}</p>` : html; };
const unlock = (...ids) => ids.forEach(i => $(i) && $(i).classList.remove("locked"));

// ---------- offline family drafts ----------
const DRAFT = "pm_draft_";
function drafts() { return Object.keys(localStorage).filter(k => k.startsWith(DRAFT)); }
function banner() { $("offline").hidden = drafts().length === 0; }
let syncing = false;
async function syncDrafts() {
  if (syncing) return;            // one sync at a time; a draft id also makes a repeat harmless on the server
  syncing = true;
  try {
    for (const k of drafts()) {
      const cid = k.slice(DRAFT.length);
      let r;
      try { r = await fetch(`/api/cases/${cid}/family`, {method: "POST", headers: {"Content-Type": "application/json"}, body: localStorage.getItem(k)}); }
      catch { break; }            // still offline
      if (r.status === 401) break;   // logged out: keep it for the officer who wrote it
      localStorage.removeItem(k);    // saved, or refused (gone, gate, bad data): retrying won't help
      if (!r.ok && r.status !== 404) alert_(`ಕುಟುಂಬ ವಿವರ ಉಳಿಸಲಾಗಲಿಲ್ಲ / Family not saved for case ${cid}: ${(await r.json()).error}`);
    }
  } finally { syncing = false; banner(); }
}
function alert_(msg) { const p = document.createElement("p"); p.className = "err card"; p.textContent = msg; view().prepend(p); }
window.addEventListener("online", syncDrafts);

// ---------- screens ----------
async function login() {
  const cfg = await get("/api/public-config");
  view().innerHTML = `<div class="start"><section class="hero"><img class="hero-logo" src="/static/img/logo.svg" width="56" height="56" alt=""><h2>ಪೌತಿ ಮಿತ್ರ · Pauti Mitra</h2>
    <p class="tag">Inherited land, in the right names. In Kannada.</p>
    <ul><li><b>Every heir counted</b>, daughters too, shares worked out by tested code</li>
    <li><b>Problems found before the visit</b>: court cases and pending sales</li>
    <li><b>Kannada voice</b>, on the officer's phone or WhatsApp</li></ul>
    ${cfg.demo ? `<button id="demo-btn" type="button">Try the demo · ಡೆಮೊ ನೋಡಿ</button><p class="muted">Made-up records only. The first load can take a moment.</p>` : ""}
    <p class="credit">Photo: Vidhana Soudha, Bengaluru, <a href="https://in.pinterest.com/pin/1086986060052683692/" target="_blank" rel="noopener">via Pinterest</a>. Photographer not identified.</p></section>
    <section><h2>ಲಾಗಿನ್ / Officer log in</h2>
    <div class="row"><label>ಫೋನ್ / Phone<input id="login-phone" autocomplete="username" inputmode="tel"></label>
    <label>ಪಾಸ್‌ವರ್ಡ್ / Password<input id="login-pw" type="password" autocomplete="current-password"></label></div>
    <button id="login-btn" type="button">ಒಳಗೆ / Log in</button>
    ${cfg.demo ? `<p class="muted">Demo data only (made-up records). Log in with phone <b>demo</b>, password <b>demo</b>.</p>` : ""}
    <div class="out" id="o-login"></div></section>
    <div class="flow" aria-label="How it works"><div><b>Family</b><span>every child, daughters too</span></div><i></i>
      <div><b>Land</b><span>court cases and pending sales</span></div><i></i>
      <div><b>Heirs and shares</b><span>worked out by tested code</span></div><i></i>
      <div><b>Papers</b><span>one pack for the visit</span></div></div></div>`;
  // already logged in (a session cookie lasts 12 hours): offer to carry on instead of showing the welcome page as a dead end
  fetch("/api/me").then(r => r.ok ? r.json() : null).then(me => {
    if (!me || me.error || !document.querySelector(".hero ul")) return;
    document.querySelector(".hero ul").insertAdjacentHTML("afterend", `<button id="continue-btn" type="button">Continue to the work-list · ಮುಂದುವರಿಸಿ</button> `);
    $("continue-btn").onclick = () => { location.hash = "#/worklist"; };
  }).catch(() => {});
  const go = async () => {
    const r = await post("/api/login", {phone: $("login-phone").value.trim(), password: $("login-pw").value});
    if (r.error) return show("o-login", r.error, true);
    ME = null;
    location.hash = r.role === "supervisor" ? "#/dashboard" : "#/worklist";
  };
  $("login-btn").onclick = go;
  if ($("demo-btn")) $("demo-btn").onclick = () => { $("login-phone").value = "demo"; $("login-pw").value = "demo"; go(); };
  $("login-pw").onkeydown = e => { if (e.key === "Enter") go(); };
}

async function worklist() {
  const q = new URLSearchParams(location.hash.split("?")[1] || "");
  const r = await get(`/api/worklist?${q}`);
  const villages = ME.villages || [...new Set(r.items.map(i => i.village_code))];
  const stages = Object.keys(STAGE_KN);
  view().innerHTML = `<div class="band list"><div><b>ನಮಸ್ಕಾರ · Welcome${ME.name ? ", " + esc(ME.name) : ""}</b><span>Families to visit, and answers to common questions</span></div>
      <a class="photo-credit" href="https://in.pinterest.com/pin/853221091918612827/" target="_blank" rel="noopener">Illustrative photo · via Pinterest</a></div>
    <div class="stats" aria-label="Summary">${(() => { const it = r.items, fresh = it.filter(i => !i.stage || i.stage === "new").length, late = it.filter(i => ["papers_ready", "visit_done", "in_progress", "other_transfer", "done"].includes(i.stage)).length;
      return [["Families", it.length], ["Not started", fresh], ["In progress", it.length - fresh - late], ["Papers made or later", late]].map(([k, v]) => `<div><b>${v}</b><span>${k}</span></div>`).join(""); })()}</div>
    <div class="split"><section><h2>ಕೆಲಸದ ಪಟ್ಟಿ / Work-list</h2>
    <div class="row"><label>ಗ್ರಾಮ / Village<select id="f-vil"><option value="">ಎಲ್ಲ / all</option>${villages.map(v => `<option ${q.get("village") === v ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></label>
    <label>ಹಂತ / Stage<select id="f-stage"><option value="">ಎಲ್ಲ / all</option>${stages.map(s => `<option value="${s}" ${q.get("stage") === s ? "selected" : ""}>${esc(STAGE_KN[s])} · ${esc(STAGE_EN[s])}</option>`).join("")}</select></label></div>
    ${ME.role === "supervisor" ? "" : `<button class="ghost" id="walkin-btn" type="button">+ ಹೊಸ ಕುಟುಂಬ (ಪಟ್ಟಿಯಲ್ಲಿ ಇಲ್ಲ) / New walk-in case</button>`}
    <div id="items">${r.items.length ? "" : `<p class="muted">ಏನೂ ಇಲ್ಲ / Nothing here</p>`}</div></section>
    <section id="s-ask"><h2>ಪ್ರಕ್ರಿಯೆ ಬಗ್ಗೆ ಕೇಳಿ / Questions about the process</h2>
    <label class="wide">ಹುಡುಕಿ ಅಥವಾ ಕೇಳಿ / Search or ask<input id="ask-q" maxlength="1000" autocomplete="off" placeholder="e.g. documents, how long, daughter"></label>
    <div id="faq" class="faq" aria-live="polite"></div>
    <div class="actions"><button id="ask-btn" type="button">ನನ್ನ ಮಾತುಗಳಲ್ಲಿ ಕೇಳಿ / Ask in my own words</button>
    <button id="mic-btn" type="button" class="ghost" hidden><i class="dot"></i><span>ಮಾತನಾಡಿ ಕೇಳಿ / Speak your question</span></button></div>
    <p class="muted hint">Speak in Kannada, one question at a time. English words may be misheard.</p>
    <div class="out" id="o-ask"></div></section></div>`;
  for (const it of r.items) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "item" + (it.stage ? "" : " fresh");
    b.innerHTML = `<b>${esc(it.owner_name || "—")}</b>${esc(it.village_code)} · ಸರ್ವೆ ${esc(it.survey)}${it.hissa ? "/" + esc(it.hissa) : ""}
      · <span class="muted">${esc(it.source)}</span><br>${chip(it.stage)}${it.note ? `<span class="note">${esc(it.note)}</span>` : ""}`;
    b.onclick = async () => {
      const c = it.case_id ? {id: it.case_id} : await post("/api/cases", {worklist_item_id: it.id});
      if (c.error) return alert_(c.error);
      location.hash = `#/case/${c.id}`;
    };
    $("items").appendChild(b);
  }
  const answer = (r, heard) => {
    if (r.error) return show("o-ask", r.error, true);
    show("o-ask", (heard ? `<p class="muted">ನೀವು ಕೇಳಿದ್ದು / You asked: ${esc(heard)}</p>` : "") +
      (r.id ? `<p class="muted">ಈ ಪ್ರಶ್ನೆಗೆ ಉತ್ತರ / Answering: <b>${esc(r.question_kn)}</b></p>` : "") +
      `<p class="say">${esc(r.say_kn)}</p>` +
      (r.audio_url ? `<div class="listen"><button id="listen-btn" type="button"><svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 4l14 8-14 8z" fill="currentColor"/></svg>ಉತ್ತರ ಕೇಳಿ / Listen to the answer</button><span id="listen-note" class="muted"></span>
        <audio id="ask-audio" preload="auto" src="${esc(r.audio_url)}"></audio></div>` : "") +
      (r.id ? `<p>${esc(r.answer)}</p><p class="muted">${esc(r.source)}</p>` : `<p class="muted">This tool answers questions about the inheritance process: documents, how long it takes, who is an heir, where to apply. Try one of the popular questions above, or ask at the Nadakacheri.</p>`));
  };
  const FIRST = ["documents", "how-long", "what-is-pouthi", "married-daughter"];   // what a first-time visitor asks first
  let faqList = [];
  const rowBtn = f => `<button type="button" class="q" data-id="${esc(f.id)}">${esc(f.q_en)}<small>${esc(f.q_kn)}</small></button>`;
  const renderFaq = () => {
    const words = $("ask-q").value.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) {
      $("faq").innerHTML = `<p class="muted">Popular questions. Tap one for an instant answer.</p><div class="qs">${FIRST.map(id => faqList.find(f => f.id === id)).filter(Boolean).map(rowBtn).join("")}</div>`;
      return;
    }
    const hits = faqList.filter(f => words.every(w => (f.q_en + " " + f.q_kn + " " + f.id).toLowerCase().includes(w))).slice(0, 5);
    $("faq").innerHTML = hits.length
      ? `<p class="muted">${hits.length} matching vetted question${hits.length > 1 ? "s" : ""}. Tap for an instant answer.</p><div class="qs">${hits.map(rowBtn).join("")}</div>`
      : `<p class="muted">No vetted question matches those words. Press "Ask in my own words" to try, or ask at the Nadakacheri.</p>`;
  };
  get("/api/faq").then(list => {
    if (!Array.isArray(list)) return;
    faqList = list;
    renderFaq();
    $("ask-q").oninput = renderFaq;
    $("faq").onclick = async e => {
      const b = e.target.closest("button.q");
      if (!b) return;
      status("Getting the answer…");
      answer(await post("/api/ask", {id: b.dataset.id}));
      if ($("ask-audio")) $("ask-audio").play().catch(() => {});
    };
  }).catch(() => {});
  const status = msg => show("o-ask", `<p class="status"><span class="spin"></span>${esc(msg)}</p>`);
  // phones only play sound that starts from a tap, so the Listen button is the way in; autoplay is a bonus where allowed
  $("o-ask").addEventListener("click", e => {
    const b = e.target.closest("#listen-btn");
    if (!b) return;
    const a = $("ask-audio"), note = $("listen-note");
    note.textContent = "Loading the voice…";
    a.onerror = () => { note.textContent = "The voice is not available right now. The text above is the full answer."; };
    a.onplaying = () => { note.textContent = ""; };
    a.currentTime = 0;
    a.play().catch(() => { note.textContent = "Could not play the voice. Check that the phone is not on silent, then tap again."; });
  });
  $("ask-btn").onclick = async () => {
    const q = $("ask-q").value.trim();
    if (!q) { show("o-ask", `<p class="err">Type a question first, or tap one of the popular questions above.</p>`); $("ask-q").focus(); return; }
    status("Finding the answer. This can take up to 30 seconds.");
    answer(await post("/api/ask", {question: q}));
  };
  // Speak a question: tap to start, tap again to send (max 30 s). Needs a mic and https (or localhost).
  if (window.MediaRecorder && navigator.mediaDevices) {
    $("mic-btn").hidden = false;
    let rec = null;
    $("mic-btn").onclick = async () => {
      if (rec) return rec.stop();
      let stream;
      try { stream = await navigator.mediaDevices.getUserMedia({audio: true}); }
      catch { return show("o-ask", "ಮೈಕ್ ಅನುಮತಿ ಇಲ್ಲ / Microphone not allowed. Click the lock icon in the address bar, set Microphone to Allow, then try again.", true); }
      const parts = [];
      rec = new MediaRecorder(stream);
      rec.ondataavailable = e => parts.push(e.data);
      rec.onstop = async () => {
        stream.getTracks().forEach(t => t.stop());
        clearTimeout(rec.limit);
        const type = rec.mimeType || "audio/webm";
        rec = null;
        $("mic-btn").classList.remove("recording"); $("mic-btn").firstElementChild.nextElementSibling.textContent = "ಮಾತನಾಡಿ ಕೇಳಿ / Speak your question";
        status("Understanding your question…");
        const fd = new FormData();
        fd.append("audio", new Blob(parts, {type}), type.includes("mp4") ? "q.mp4" : type.includes("ogg") ? "q.ogg" : "q.webm");
        const r = await fetch("/api/ask/voice", {method: "POST", body: fd});
        if (r.status === 401) { location.hash = "#/login"; return; }
        const d = await r.json().catch(() => ({error: `error ${r.status}`}));
        answer(r.ok ? d : {error: d.error || d.detail || `error ${r.status}`}, d.transcript);
        if (r.ok && !d.transcript) $("o-ask").insertAdjacentHTML("afterbegin", `<p class="err">We could not hear a question. Speak closer to the microphone and try again.</p>`);
        if (r.ok && d.audio_url) $("ask-audio")?.play().catch(() => {});   // may be blocked on a phone: the Listen button covers that
      };
      rec.start();
      rec.limit = setTimeout(() => rec && rec.stop(), 30000);
      $("mic-btn").classList.add("recording"); $("mic-btn").firstElementChild.nextElementSibling.textContent = "ನಿಲ್ಲಿಸಿ, ಕಳುಹಿಸಿ / Stop and send";
      status("Listening… speak now, then tap Stop and send.");
    };
  }
  const refilter = () => { const p = new URLSearchParams(); if ($("f-vil").value) p.set("village", $("f-vil").value); if ($("f-stage").value) p.set("stage", $("f-stage").value); location.hash = `#/worklist?${p}`; };
  $("f-vil").onchange = $("f-stage").onchange = refilter;
  if ($("walkin-btn")) $("walkin-btn").onclick = async () => {
    const c = await post("/api/cases", {});
    if (c.error) return alert_(c.error);
    location.hash = `#/case/${c.id}`;
  };
}

function personBox(box, p = {}) {
  const d = document.createElement("div");
  d.className = "person";
  d.innerHTML = `<div class="row">
    <label>ಹೆಸರು / Name<input class="p-name"></label>
    <label>ಲಿಂಗ<select class="p-sex"><option value="M">ಮಗ / son</option><option value="F">ಮಗಳು / daughter</option></select></label>
    <label><span>ಜೀವಂತ / Alive</span><input class="p-alive" type="checkbox"></label>
    <button class="ghost small" type="button" aria-label="remove">✕</button></div>
    <div class="dead-only"><div class="row"><label>ಜೀವಂತ ಪತಿ/ಪತ್ನಿ / Living spouse<input class="p-spouse"></label></div>
    <div class="p-kids"></div><button class="ghost small add" type="button">+ ಅವರ ಮಗು / Their child</button></div>`;
  d.querySelector(".p-name").value = p.name || "";
  d.querySelector(".p-sex").value = p.sex || "M";
  const alive = d.querySelector(".p-alive"), extra = d.querySelector(".dead-only");
  alive.checked = p.alive !== false;
  d.querySelector(".p-spouse").value = p.spouse || "";
  const sync = () => { extra.hidden = alive.checked; d.classList.toggle("dead", !alive.checked); };
  alive.onchange = sync;
  sync();
  d.querySelector(".row button").onclick = () => d.remove();
  d.querySelector(".add").onclick = () => personBox(d.querySelector(".p-kids"));
  (p.children || []).forEach(k => personBox(d.querySelector(".p-kids"), k));
  box.appendChild(d);
}

function readPeople(box) {
  return [...box.children].filter(n => n.classList.contains("person")).map(n => {
    const alive = n.querySelector(".p-alive").checked;
    return {name: n.querySelector(".p-name").value.trim(), sex: n.querySelector(".p-sex").value, alive,
            spouse: alive ? undefined : (n.querySelector(".p-spouse").value.trim() || undefined),
            children: alive ? [] : readPeople(n.querySelector(".p-kids"))};
  }).filter(p => p.name);
}

const AFTER = {new: 0, consented: 1, family_recorded: 2, land_found: 3, land_unchecked: 3, checked: 4, confirmed: 5, papers_ready: 6,
  visit_done: 7, in_progress: 7, other_transfer: 7, done: 7};

// the made papers: a clear card with Open and Download, so nobody has to guess whether anything happened
const NEXT_STEP = ["Get the family's consent", "Enter the family, every child", "Find the land on Bhoomi", "Check blockers and work out the heirs",
  "Read the result back to the family", "Make the papers pack", "Visit the family, then mark the visit done", "Case complete. Track the transfer if needed"];
function packCard(cid) {
  const url = `/api/cases/${esc(cid)}/pack`;
  return `<div class="packready" role="status"><span class="tick" aria-hidden="true"></span>
    <div><b>ಪ್ಯಾಕ್ ಸಿದ್ಧ · Papers pack is ready</b>
    <span>One PDF: heirs and shares, blockers, document checklist, family tree and an affidavit draft.</span>
    <div class="actions"><a id="pack-link" class="btn" href="${url}" target="_blank" rel="noopener">ಪ್ಯಾಕ್ ತೆರೆಯಿರಿ / Open pack</a>
    <a id="pack-download" class="btn ghost" href="${url}" download="pauti-pack-${esc(cid)}.pdf" onclick="this.nextElementSibling.hidden=false">ಡೌನ್‌ಲೋಡ್ / Download PDF</a>
    <span class="saved" hidden>Saved as pauti-pack-${esc(cid)}.pdf in your Downloads folder.</span></div></div></div>`;
}

async function caseView(cid) {
  const c = await get(`/api/cases/${cid}`);
  if (c.error) { view().innerHTML = `<section><p class="err">${esc(c.error)}</p><a class="btn ghost small" href="#/worklist">← ಪಟ್ಟಿ / Work-list</a></section>`; return; }
  const n = AFTER[c.stage] ?? 0, d = c.deceased || {}, L = c.land || {};
  const lock = step => (n >= step ? "" : "locked");
  view().innerHTML = `
  <div class="crumbs"><a class="btn ghost small" href="#/worklist">← ಪಟ್ಟಿ / Work-list</a><a class="btn ghost small push" href="#/case/${esc(c.id)}/history">ಇತಿಹಾಸ / History</a></div>
  <div class="casehead">
    <div class="who"><b>${esc(d.name || "ಹೊಸ ಪ್ರಕರಣ · New case")}</b>${d.date_of_death ? `<span>died ${esc(d.date_of_death)}</span>` : ""}<span class="casenum">Case ${esc(c.id)}</span>${chip(c.stage)}</div>
    <div class="facts">${[L.village ? `Land: ${esc(L.village)}, survey ${esc(L.survey)}${L.hissa ? "/" + esc(L.hissa) : ""}` : "",
      c.children.length ? `${c.children.length} child${c.children.length > 1 ? "ren" : ""}${c.spouse ? " and a spouse" : ""}` : ""].filter(Boolean).map(x => `<span>${x}</span>`).join("")}</div>
    <div class="nextup"><div><small>Next step</small><b>${esc(NEXT_STEP[Math.min(n, 7)])}</b></div>
      ${n < 7 ? `<button id="goto-step" type="button">Go to this step</button>` : ""}</div>
  </div>
  <ol class="steps" aria-label="Progress">${["Consent", "Family", "Land", "Check", "Read back", "Papers"].map((t, i) => `<li class="${n > i ? "done" : n === i ? "now" : ""}">${t}</li>`).join("")}</ol>
  ${c.review_reason ? `<p class="err card">ಕಂದಾಯ ಕಚೇರಿ ಪರಿಶೀಲಿಸಬೇಕು / Revenue office must review: ${esc(c.review_reason)}</p>` : ""}
  <section id="s-consent">
    <h2>1. ಒಪ್ಪಿಗೆ / Consent</h2>
    <p>ಕುಟುಂಬಕ್ಕೆ ಹೇಳಿ: ಹೆಸರು ಮತ್ತು ಜಮೀನಿನ ವಿವರವನ್ನು ಅವರ ಕಾಗದಪತ್ರ ತಯಾರಿಸಲು ಮಾತ್ರ ಉಳಿಸುತ್ತೇವೆ, ಯಾರಿಗೂ ಕೊಡುವುದಿಲ್ಲ, ಯಾವಾಗ ಬೇಕಾದರೂ ಅಳಿಸಬಹುದು.<br>
    <small>Tell the family: names and land details are saved only to prepare their papers, not shared, and can be deleted any time.</small></p>
    ${c.consent ? "<p>✓ ಒಪ್ಪಿದ್ದಾರೆ / agreed</p>" : `<button id="consent-btn" type="button">ಕುಟುಂಬ ಒಪ್ಪಿದೆ / Family agrees</button>`}
  </section>
  <section id="s-family" class="${lock(1)}">
    <h2>2. ಕುಟುಂಬ / Family <small>ಮಗಳು, ಮದುವೆಯಾದ ಮಗಳು ಸೇರಿ ಎಲ್ಲ ಮಕ್ಕಳು / every child, married daughters too</small></h2>
    <div class="row">
      <label>ಮೃತರು / Deceased<input id="d-name"></label>
      <label>ಲಿಂಗ / Sex<select id="d-sex"><option value="M">ಗಂಡು / M</option><option value="F">ಹೆಣ್ಣು / F</option></select></label>
      <label>ಮರಣ ದಿನಾಂಕ / Date of death<input id="d-date" type="date"></label>
      <label>ಧರ್ಮ / Religion<select id="d-rel">${["hindu", "jain", "sikh", "buddhist", "christian", "muslim", "parsi", "other"].map(r => `<option>${r}</option>`).join("")}</select></label>
    </div>
    <div class="row">
      <label>ಪತಿ/ಪತ್ನಿ (ಜೀವಂತ) / Living spouse<input id="d-spouse"></label>
      <label>ತಾಯಿ (ಜೀವಂತ) / Living mother<input id="d-mother"></label>
      <label>ಅರ್ಜಿದಾರ / Applicant<input id="d-app"></label>
    </div>
    <div class="row">
      <label><span>ವಿಲ್ ಇದೆ / Will</span><input id="d-will" type="checkbox"></label>
      <label><span>ಪಿತ್ರಾರ್ಜಿತ / Ancestral</span><input id="d-anc" type="checkbox"></label>
      <label><span>ವ್ಯಾಜ್ಯ / Dispute</span><input id="d-dis" type="checkbox"></label>
    </div>
    <div id="kids"></div>
    <button class="ghost small" id="add-kid" type="button">+ ಮಗ/ಮಗಳು / Child</button>
    <div class="row"><label class="wide">ಪಾಲು ಬಿಡಲು ಬಯಸುವವರು (ಹೆಸರು, ಕಾಮಾ) / Wants to give up share<input id="d-relq"></label></div>
    <button id="family-btn" type="button">ಉಳಿಸಿ / Save family</button>
    <div class="out" id="o-family"></div>
  </section>
  <section id="s-land" class="${lock(2)}">
    <h2>3. ಜಮೀನು / Land</h2>
    <div class="row">
      <label>ಗ್ರಾಮ / Village<input id="l-vil"></label>
      <label>ಸರ್ವೆ / Survey<input id="l-sur" inputmode="numeric" size="6"></label>
      <label>ಹಿಸ್ಸಾ / Hissa<input id="l-his" size="5"></label>
      <label>ಜಿಲ್ಲೆ/ತಾಲ್ಲೂಕು (ಕೇಳಿದರೆ) / District if asked<input id="l-place"></label>
    </div>
    <button id="land-btn" type="button">ಭೂಮಿಯಲ್ಲಿ ಹುಡುಕಿ / Find on Bhoomi</button>
    <div class="out" id="o-land"></div>
  </section>
  <section id="s-check" class="${lock(2)}">
    <h2>4. ತಡೆಗಳು ಮತ್ತು ವಾರಸುದಾರರು / Blockers and heirs</h2>
    <button id="check-btn" type="button">ಪರಿಶೀಲಿಸಿ / Check</button>
    <div class="out" id="o-check"></div>
  </section>
  <section id="s-confirm" class="${lock(2)}">
    <h2>5. ಕುಟುಂಬಕ್ಕೆ ಓದಿ ಹೇಳಿ / Read back to the family</h2>
    <button class="ghost" id="readback-btn" type="button">ಓದಬೇಕಾದ ಪಠ್ಯ / Text to read</button>
    <div class="out" id="o-confirm">${c.confirmed ? "<p>✓ ದೃಢಪಡಿಸಲಾಗಿದೆ / confirmed</p>" : ""}</div>
  </section>
  <section id="s-papers" class="${lock(5)}">
    <h2>6. ಕಾಗದಪತ್ರ ಮತ್ತು ಭೇಟಿ / Papers and visit</h2>
    <button id="papers-btn" type="button">ಪ್ಯಾಕ್ ತಯಾರಿಸಿ / Make pack</button>
    <button class="ghost" id="visit-btn" type="button">ಭೇಟಿ ಮುಗಿದಿದೆ (OTP ಆಗಿದೆ) / Visit done</button>
    <button class="ghost" id="track-btn" type="button">ಸ್ಥಿತಿ ನೋಡಿ / Track transfer</button>
    <div class="dangerzone"><span>Remove everything saved about this family</span><button class="danger small" id="forget-btn" type="button">ಎಲ್ಲ ಅಳಿಸಿ / Delete all</button></div>
    <div class="out" id="o-papers">${n >= 6 ? packCard(c.id) : ""}</div>
  </section>`;

  // task-list view: the step to do next and the step just finished stay open; older steps fold up, later ones wait
  let stepN = n;
  const setSteps = k => {
    stepN = k;
    ["s-consent", "s-family", "s-land", "s-check", "s-confirm", "s-papers"].forEach((id, i) => {
      const sec = $(id), h = sec.querySelector("h2");
      const state = k > i ? "done" : k === i ? "now" : "wait";
      sec.classList.remove("done", "now", "wait", "folded", "locked");
      sec.classList.add("task", state);
      if (state === "wait" || i < k - 1) sec.classList.add("folded");
      let t = sec.querySelector(".status-tag");
      if (!t) { t = document.createElement("span"); sec.prepend(t); }
      t.className = "status-tag " + state;
      t.textContent = state === "done" ? "Done" : state === "now" ? "Next" : "Not yet";
      if (state === "done") {
        const flip = () => { sec.classList.toggle("folded"); h.setAttribute("aria-expanded", String(!sec.classList.contains("folded"))); };
        h.onclick = t.onclick = flip;
        h.setAttribute("role", "button"); h.tabIndex = 0; h.setAttribute("aria-expanded", String(!sec.classList.contains("folded")));
        h.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); flip(); } };
      } else { h.onclick = t.onclick = null; h.removeAttribute("role"); h.removeAttribute("tabindex"); h.removeAttribute("aria-expanded"); h.onkeydown = null; }
    });
  };
  setSteps(n);
  const bl = c.blockers || [], clear = bl.filter(x => x.status === "green").length;
  const SUM = {"s-consent": "The family agreed to the use of their details.",
    "s-family": `${d.name || "Deceased"}${c.spouse ? ", spouse " + c.spouse : ""}; ${c.children.length} child${c.children.length === 1 ? "" : "ren"} listed.`,
    "s-land": L.village ? `${L.village}, survey ${L.survey}${L.hissa ? "/" + L.hissa : ""}.` : "",
    "s-check": bl.length ? `${clear} of ${bl.length} checks clear. Heirs and shares were worked out. Open to see them.` : "Heirs and shares were worked out.",
    "s-confirm": "The family heard the result and said yes.", "s-papers": n >= 6 ? "The papers pack is made." : ""};
  Object.entries(SUM).forEach(([id, t]) => { const sec = $(id); if (t && sec.classList.contains("done")) sec.querySelector("h2").insertAdjacentHTML("afterend", `<p class="sum">${esc(t)}</p>`); });
  if ($("goto-step")) $("goto-step").onclick = () => { const t = document.querySelector("section.task.now"); if (t) { t.scrollIntoView({block: "start", behavior: "smooth"}); t.classList.remove("folded"); } };

  // fill the forms with what the server has
  $("d-name").value = d.name || "";
  $("d-sex").value = d.sex || "M";
  $("d-date").value = d.date_of_death || "";
  $("d-rel").value = c.religion || "hindu";
  $("d-spouse").value = c.spouse || "";
  $("d-mother").value = c.mother || "";
  $("d-app").value = c.applicant || "";
  $("d-will").checked = !!c.will; $("d-anc").checked = !!c.ancestral; $("d-dis").checked = !!c.dispute;
  $("d-relq").value = (c.relinquish || []).join(", ");
  (c.children.length ? c.children : [{}]).forEach(k => personBox($("kids"), k));
  $("l-vil").value = L.village || ""; $("l-sur").value = L.survey || ""; $("l-his").value = L.hissa || "";
  if (L.village) landResult({found: L.checked, website_down: !L.checked, village: L.village, place: L.place, survey: L.survey, hissa: L.hissa,
                            owners: L.owners, deceased_on_rtc: L.deceased_on_rtc, say: L.checked ? "" : "ಭೂಮಿಯಲ್ಲಿ ಇನ್ನೂ ಪರಿಶೀಲಿಸಿಲ್ಲ / not yet checked on Bhoomi"});

  const act = (a, b) => post(`/api/cases/${cid}/${a}`, b);
  const reload = () => caseView(cid);
  if ($("consent-btn")) $("consent-btn").onclick = async () => { const r = await act("consent", {given: true}); if (r.error) return alert_(r.error); reload(); };
  $("add-kid").onclick = () => personBox($("kids"));
  if (ME && ME.demo) {   // judges can't realistically type names: one tap fills a made-up family and land
    $("family-btn").insertAdjacentHTML("beforebegin", `<button id="example-family" type="button" class="ghost">Fill an example family · ಮಾದರಿ ತುಂಬಿ</button>`);
    $("example-family").onclick = () => {
      $("d-name").value = "ರಾಮಪ್ಪ (Ramappa)"; $("d-sex").value = "M"; $("d-spouse").value = "ಲಕ್ಷ್ಮಮ್ಮ (Lakshmamma)"; $("d-date").value = "2025-03-12";
      $("kids").innerHTML = "";
      [{name: "ರವಿ (Ravi)", sex: "M"}, {name: "ಸುಜಾತ (Sujata)", sex: "F"}, {name: "ಮಂಜು (Manju)", sex: "M", alive: false, spouse: "ಗೀತಾ (Geeta)", children: [{name: "ಅನಿಲ್ (Anil)", sex: "M"}]}].forEach(k => personBox($("kids"), k));
    };
    $("land-btn").insertAdjacentHTML("beforebegin", `<button id="example-land" type="button" class="ghost">Fill example land · ಮಾದರಿ ತುಂಬಿ</button>`);
    $("example-land").onclick = () => { $("l-vil").value = "ದೊಡ್ಡಮಸ್ಕಲ್"; $("l-sur").value = "16"; $("l-his").value = "1"; };
  }
  $("family-btn").onclick = async () => {
    const v = id => $(id).value.trim() || null;
    const body = {draft_id: (crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2)),
      deceased_name: v("d-name"), deceased_sex: $("d-sex").value, date_of_death: v("d-date"), religion: $("d-rel").value,
      spouse: v("d-spouse"), mother: v("d-mother"), applicant: v("d-app"),
      will: $("d-will").checked, ancestral: $("d-anc").checked, dispute: $("d-dis").checked,
      children: readPeople($("kids")), relinquish: ($("d-relq").value || "").split(",").map(s => s.trim()).filter(Boolean)};
    if (!body.deceased_name) return show("o-family", "ಮೃತರ ಹೆಸರು ಬೇಕು / Name of the deceased is needed", true);
    let r;
    try { r = await act("family", body); }
    catch (e) {   // offline (fetch itself failed): keep it on this phone, send when the network is back
      if (!(e instanceof TypeError)) throw e;
      localStorage.setItem(DRAFT + cid, JSON.stringify(body));
      banner();
      return show("o-family", "ಫೋನ್‌ನಲ್ಲಿ ಉಳಿಸಲಾಗಿದೆ / Saved on this phone; will send when online");
    }
    if (r.error) return show("o-family", r.error, true);
    show("o-family", `✓ ಉಳಿಸಲಾಗಿದೆ / saved · ${esc(r.children ?? "")} ಮಕ್ಕಳು / children`);
    $("o-confirm").innerHTML = "";   // a change needs a fresh read-back
    setSteps(Math.max(2, Math.min(stepN, 4)));
  };
  $("land-btn").onclick = async () => {
    show("o-land", "…");
    const r = await act("land", {village: $("l-vil").value.trim(), survey: $("l-sur").value.trim(),
      hissa: $("l-his").value.trim() || null, place: $("l-place").value.trim() || null});
    landResult(r);
    $("o-confirm").innerHTML = "";
    setSteps(r && r.found ? Math.max(3, Math.min(stepN, 4)) : Math.min(stepN, 2));
  };
  $("check-btn").onclick = async () => {
    show("o-check", "…");
    const b = await act("blockers"), h = await act("heirs");
    let html = "";
    if (b.error) html += `<p class="err">${esc(b.error)}</p>`;
    else html += `<div class="table-wrap"><table>${b.blockers.map(x => `<tr><td class="${esc(x.status)}">●</td><td>${esc(x.check)}</td><td>${esc(x.detail)}</td><td>${esc(x.action)}</td></tr>`).join("")}</table></div>`;
    if (h.needs_review) html += `<p class="err">ಕಂದಾಯ ಕಚೇರಿ ಪರಿಶೀಲಿಸಬೇಕು / Revenue office must review: ${esc(h.needs_review)}</p>`;
    else if (h.heirs) html += `<div class="table-wrap"><table><tr><th>ವಾರಸುದಾರ / Heir</th><th>ಸಂಬಂಧ</th><th>ಪಾಲು / Share</th></tr>${h.heirs.map(x => `<tr><td>${esc(x.name)}</td><td>${esc(x.relation)}</td><td><b>${esc(x.share)}</b> (${esc(x.percent)}%)</td></tr>`).join("")}</table></div>`;
    else html += `<p class="err">${esc(h.error)}</p>`;
    show("o-check", html);
    if (!b.error && !h.error) setSteps(Math.max(stepN, 4));
  };
  $("readback-btn").onclick = async () => {
    const r = await act("readback");
    if (r.error) return show("o-confirm", r.error, true);
    show("o-confirm", `<p class="say">${esc(r.say_kn)}</p><button id="confirm-btn" type="button">ಕುಟುಂಬ "ಸರಿ" ಎಂದರು / Family said yes</button>`);
    $("confirm-btn").onclick = async () => {
      const k = await act("confirm");
      if (k.error) return show("o-confirm", k.error, true);
      $("o-confirm").insertAdjacentHTML("beforeend", "<p>✓ ದೃಢಪಡಿಸಲಾಗಿದೆ / confirmed</p>");
      setSteps(5);
    };
  };
  $("papers-btn").onclick = async () => {
    show("o-papers", `<p class="status"><span class="spin"></span>Making the papers pack. This takes about 10 seconds.</p>`);
    const r = await act("papers");
    if (r.error) return show("o-papers", r.error, true);
    setSteps(6);
    show("o-papers", packCard(cid));
    $("o-papers").scrollIntoView({block: "nearest", behavior: "smooth"});
  };
  $("visit-btn").onclick = async () => { const r = await act("visit-done"); if (r.error) return show("o-papers", r.error, true); reload(); };
  $("track-btn").onclick = async () => {
    show("o-papers", "…");
    const r = await act("track");
    if (r.error) return show("o-papers", r.error, true);
    show("o-papers", `<p class="say">${esc(r.say_kn)}</p><p class="muted">${esc(r.stage)} · ${esc(r.detail || "")}</p>`);
  };
  $("forget-btn").onclick = async () => {
    if ($("forget-btn").dataset.sure !== "1") {   // two taps instead of a blocking confirm() dialog
      $("forget-btn").dataset.sure = "1";
      $("forget-btn").textContent = "ಖಚಿತವೇ? ಮತ್ತೆ ಒತ್ತಿ / Sure? Tap again to delete everything";
      return;
    }
    const r = await act("forget");
    if (r.error) return show("o-papers", r.error, true);
    localStorage.removeItem(DRAFT + cid);
    view().innerHTML = `<section><p>✓ ಎಲ್ಲ ಅಳಿಸಲಾಗಿದೆ / All deleted</p><a class="btn small" href="#/worklist">← ಪಟ್ಟಿ / Work-list</a></section>`;
  };
}

function landResult(r) {
  if (r.error) return show("o-land", r.error, true);
  if (r.need_hissa) return show("o-land", `ಹಿಸ್ಸಾ ಆಯ್ಕೆ ಮಾಡಿ / pick a hissa: <b>${r.need_hissa.map(esc).join(", ")}</b>`);
  if (r.need_place) return show("o-land", `ಈ ಹೆಸರಿನ ಹಲವು ಗ್ರಾಮಗಳು / several villages: <b>${r.need_place.map(esc).join(" · ")}</b>`);
  if (!r.found) return show("o-land", esc(r.say || "not found"), !r.website_down);
  const owners = (r.owners || []).map(o => `<li>${esc(o.name)} · ${esc(o.extent)}</li>`).join("");
  const warn = r.deceased_on_rtc === false ? `<p class="err">ಮೃತರ ಹೆಸರು ಈ ಆರ್‌ಟಿಸಿಯಲ್ಲಿ ಇಲ್ಲ / The deceased is not an owner on this RTC. Check survey/hissa, or the earlier pouthi comes first.</p>` : "";
  show("o-land", `<p>✓ ${esc(r.village)} ${esc(r.place || "")} · ${esc(r.survey)}/${esc(r.hissa)}</p><ul>${owners}</ul>${warn}`);
}

const ACTION_LABEL = {create: "Case opened", consent: "Family agreed to the use of their details", record_family: "Family details saved",
  find_land: "Land looked up on Bhoomi", check_blockers: "Court cases and pending sales checked", compute_heirs: "Heirs and shares worked out",
  read_back: "Result read back to the family", confirm: "Family said yes", make_papers: "Papers pack made", mark_visit_done: "Visit marked done",
  track_transfer: "Transfer status checked", forget: "All details deleted", request_visit: "Visit requested"};
const actionLabel = a => ACTION_LABEL[a] || String(a).replace(/_/g, " ").replace(/^./, c => c.toUpperCase());
const actorLabel = x => /^user:/.test(x) ? "Officer" : /^wa:/.test(x) ? "Family on WhatsApp" : x;
async function history(cid) {
  const a = await get(`/api/cases/${cid}/audit`);
  if (a.error) { view().innerHTML = `<section><p class="err">${esc(a.error)}</p></section>`; return; }
  const reads = a.filter(e => e.action === "view" || e.action === "download_pack");
  view().innerHTML = `<div class="crumbs"><a class="btn ghost small" href="#/case/${esc(cid)}">← ಪ್ರಕರಣ / Case ${esc(cid)}</a></div><section><h2>ಇತಿಹಾಸ / History <small>Every action is recorded, without names</small></h2>
    ${a.filter(e => !reads.includes(e)).map(e => `<div class="event"><b>${esc(actionLabel(e.action))}</b> ${e.detail === "ok" ? "" : `<span class="err">${esc(e.detail)}</span>`}<br>
      <span class="muted">${esc(when(e.at))} · ${esc(actorLabel(e.actor))}</span></div>`).join("")}
    <p class="muted">Opened ${reads.length} time${reads.length === 1 ? "" : "s"}${reads.length ? ` · last ${esc(when(reads[reads.length - 1].at))} by ${esc(actorLabel(reads[reads.length - 1].actor))}` : ""}</p></section>`;
}

async function dashboard() {
  const d = await get("/api/dashboard");
  if (d.error) { view().innerHTML = `<section><p class="err">${esc(d.error)}</p></section>`; return; }
  const stages = Object.keys(STAGE_KN);
  const rows = Object.entries(d.by_village_stage);
  view().innerHTML = `<section><h2>ಡ್ಯಾಶ್‌ಬೋರ್ಡ್ / Dashboard</h2>
    <p>30 ದಿನಕ್ಕಿಂತ ಹಳೆಯ, ಮುಗಿಯದ ಪ್ರಕರಣಗಳು / Open cases older than 30 days: <b>${esc(d.older_than_30_days)}</b></p>
    <div class="table-wrap"><table><tr><th>ಗ್ರಾಮ / Village</th>${stages.map(s => `<th>${esc(STAGE_KN[s])}</th>`).join("")}</tr>
    ${rows.map(([v, by]) => `<tr><td>${esc(v)}</td>${stages.map(s => `<td>${esc(by[s] || "")}</td>`).join("")}</tr>`).join("")}</table></div>
    <h2>ಕಂದಾಯ ಕಚೇರಿ ಪರಿಶೀಲನೆ / Needs review</h2>
    ${Object.entries(d.needs_review).map(([r, n]) => `<p>${esc(n)} · ${esc(r)}</p>`).join("") || `<p class="muted">ಯಾವುದೂ ಇಲ್ಲ / none</p>`}
    <h2>ಉತ್ತರ ಸಿಗದ ಪ್ರಶ್ನೆಗಳು / Questions we could not answer <small>last 30 days; add answers for common ones to kb/faq.json</small></h2>
    ${(d.unanswered || []).map(u => `<p>${esc(u.count)} × ${esc(u.question)}</p>`).join("") || `<p class="muted">ಯಾವುದೂ ಇಲ್ಲ / none</p>`}</section>`;
}


// ---------- bilingual headings: Kannada first, English underneath ----------
function polish() {
  document.querySelectorAll("#view h2").forEach(h => {
    const t = h.firstChild;
    if (!t || t.nodeType !== 3 || h.querySelector(".en")) return;
    const i = t.nodeValue.indexOf(" / ");
    if (i < 0) return;
    const en = document.createElement("span");
    en.className = "en";
    en.textContent = t.nodeValue.slice(i + 3);
    t.nodeValue = t.nodeValue.slice(0, i);
    h.insertBefore(en, t.nextSibling);
  });
}

// ---------- guided tour (first login, replay with the Guide button) ----------
const sec = id => () => $(id);
const TOUR = {
  list: [
    {t: "Welcome to Pauti Mitra", b: "A village officer's tool that prepares a family's inheritance papers before the visit. This short tour shows what each part does. Every record here is made up."},
    {el: () => $("items"), t: "ಕೆಲಸದ ಪಟ್ಟಿ · Work-list", b: "Families to visit, taken from the government's list of land records that still show a dead owner. Each row shows how far its case has got."},
    {el: () => $("ask-q") && $("ask-q").closest("section"), t: "Ask about the process", b: "Type or speak a question. It returns one of 23 vetted answers, never generated text. An answer can take around 30 seconds."},
    {el: () => document.querySelector("#items .item.fresh") || document.querySelector("#items .item"), t: "Open a family", b: "Next opens a family that has not been started, and the tour carries on inside the case.", last: "Open a family"},
  ],
  case: [
    {el: sec("s-consent"), t: "1. Consent", b: "Nothing is saved until the family agrees."},
    {el: sec("s-family"), t: "2. Family", b: "Every child, married daughters too, so no heir is left out. In this demo, 'Fill an example family' fills it in for you."},
    {el: sec("s-land"), t: "3. Land", b: "Finds the survey number on Bhoomi. In this demo the record is made up."},
    {el: sec("s-check"), t: "4. Blockers and heirs", b: "Live checks for court cases and pending sales, then each heir's exact share. Rules written as tested code, not guessed by AI."},
    {el: sec("s-confirm"), t: "5. Read back", b: "The officer reads the result aloud and the family says yes before any papers are made."},
    {el: sec("s-papers"), t: "6. Papers", b: "One PDF pack for the visit: heirs and shares, blockers, checklist, family tree and an affidavit draft."},
  ],
};
const tkey = k => `pm-tour:v1:${(ME && (ME.phone || ME.id)) || "u"}:${k}`;
let tourEnd = null, chainTour = false;
function endTour(markAll) {
  if (tourEnd) { tourEnd(markAll); tourEnd = null; }
}
function maybeTour(kind) {
  if (localStorage.getItem("pm-notour") || localStorage.getItem(tkey(kind))) return;
  startTour(kind);
}
function startTour(kind) {
  endTour(false);
  const steps = TOUR[kind].filter(s => !s.el || s.el());
  if (!steps.length) return;
  let i = 0;
  const ov = document.createElement("div");
  ov.id = "tour";
  ov.innerHTML = `<div id="tour-spot"></div><div id="tour-card" role="dialog" aria-modal="true" aria-labelledby="tour-t">
    <p id="tour-n"></p><h3 id="tour-t"></h3><p id="tour-b"></p>
    <div class="tour-actions"><button id="tour-skip" type="button">Skip tour</button><button class="ghost small" id="tour-back" type="button">Back</button><button class="small" id="tour-next" type="button">Next</button></div></div>`;
  document.body.append(ov);
  const card = $("tour-card"), spot = $("tour-spot");
  const place = () => {
    const st = steps[i], el = st.el && st.el();
    ov.classList.toggle("full", !el);
    const W = innerWidth, H = innerHeight, cw = card.offsetWidth, ch = card.offsetHeight;
    if (!el) { card.style.left = Math.max(12, (W - cw) / 2) + "px"; card.style.top = Math.max(12, (H - ch) / 3) + "px"; return; }
    const r = el.getBoundingClientRect(), pad = 6, small = W <= 640;
    const below = r.bottom + 16 + ch < H, above = r.top - 16 - ch > 0;
    const cardTop = small ? H - ch - 12 : (below ? r.bottom + 16 : above ? r.top - 16 - ch : Math.max(12, H - ch - 12));
    card.style.left = Math.min(Math.max(12, r.left), Math.max(12, W - cw - 12)) + "px";
    card.style.top = cardTop + "px";
    // never highlight under the card: a tall step is clipped to the part you can actually see above it
    let h = r.height + pad * 2;
    if (r.top - pad < cardTop && r.bottom + pad > cardTop - 10) h = Math.max(48, cardTop - 10 - (r.top - pad));
    Object.assign(spot.style, {top: r.top - pad + "px", left: r.left - pad + "px", width: r.width + pad * 2 + "px", height: h + "px"});
  };
  const render = () => {
    const st = steps[i], el = st.el && st.el();
    $("tour-n").textContent = `${i + 1} of ${steps.length}`;
    $("tour-t").textContent = st.t;
    $("tour-b").textContent = st.b;
    $("tour-back").hidden = i === 0;
    $("tour-next").textContent = i === steps.length - 1 ? (st.last || "Done") : "Next";
    if (el) window.scrollTo({top: Math.max(0, el.getBoundingClientRect().top + scrollY - (innerWidth <= 640 ? 20 : 88)), behavior: "instant"});
    place();
    $("tour-next").focus({preventScroll: true});
  };
  if (kind === "case") view().classList.add("tour-open");
  const finish = markAll => {
    view().classList.remove("tour-open");
    removeEventListener("resize", place); removeEventListener("keydown", keys, true);
    ov.remove();
    localStorage.setItem(tkey(kind), "1");
    if (markAll) Object.keys(TOUR).forEach(k => localStorage.setItem(tkey(k), "1"));
  };
  const keys = e => {
    if (e.key === "Escape") { endTour(true); return; }
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button")].filter(b => !b.hidden);
    const at = f.indexOf(document.activeElement);
    e.preventDefault();
    f[(at + (e.shiftKey ? f.length - 1 : 1)) % f.length].focus();
  };
  tourEnd = finish;
  addEventListener("resize", place);
  addEventListener("keydown", keys, true);
  $("tour-back").onclick = () => { i--; render(); };
  $("tour-skip").onclick = () => endTour(true);
  $("tour-next").onclick = () => {
    if (i < steps.length - 1) { i++; render(); return; }
    const last = steps[i], open = last.last && (document.querySelector("#items .item.fresh") || document.querySelector("#items .item"));
    endTour(false);
    if (open) { chainTour = true; open.click(); }
  };
  render();
}
window.addEventListener("hashchange", () => endTour(false));
$("tick-pause").onclick = () => { const t = $("ticker"), on = t.classList.toggle("paused"); $("tick-pause").setAttribute("aria-pressed", String(on)); $("tick-pause").textContent = on ? "Play" : "Pause"; };
const SIZE_KEY = "pm-text-size";
const setSize = px => { document.documentElement.style.fontSize = px + "px"; localStorage.setItem(SIZE_KEY, String(px)); };
setSize(Number(localStorage.getItem(SIZE_KEY)) || 16);
$("sz-down").onclick = () => setSize(Math.max(14, Number(localStorage.getItem(SIZE_KEY)) - 1));
$("sz-up").onclick = () => setSize(Math.min(22, Number(localStorage.getItem(SIZE_KEY)) + 1));
$("sz-reset").onclick = () => setSize(16);
new MutationObserver(polish).observe($("view"), {childList: true});   // every re-render (save, check, reload) gets the Kannada/English heading split

// ---------- router ----------
async function route() {
  const h = location.hash || "#/worklist";
  if (!location.hash || h.startsWith("#/login")) { $("nav").hidden = true; return login(); }   // the bare link always opens the welcome page
  if (!ME) {
    const me = await get("/api/me").catch(() => null);
    if (!me || me.error) return;   // call() already sent us to #/login
    ME = me;
  }
  $("nav").hidden = false;
  $("nav-dash").hidden = !["supervisor", "admin"].includes(ME.role);
  const m = h.match(/^#\/case\/(\d+)(\/history)?/);
  const kind = m ? (m[2] ? null : "case") : h.startsWith("#/dashboard") ? null : "list";
  $("guide-btn").hidden = false;   // the tour can always be reopened
  if (m) await (m[2] ? history(m[1]) : caseView(m[1]));
  else if (h.startsWith("#/dashboard")) await dashboard();
  else await worklist();
  if (kind === "case" && chainTour) { chainTour = false; startTour("case"); }   // the list tour led here: keep going, even if the case tour was skipped before
  else if (kind) maybeTour(kind);
}
$("guide-btn").onclick = () => {
  const h = location.hash;
  if (/^#\/case\/\d+$/.test(h)) return startTour("case");
  if (h === "" || h.startsWith("#/worklist")) return startTour("list");
  location.hash = "#/worklist";   // history and dashboard have no tour of their own: go to the work-list and start there
  setTimeout(() => startTour("list"), 900);
};
$("logout-btn").onclick = async () => {
  await syncDrafts();
  if (drafts().length && $("logout-btn").dataset.sure !== "1") {   // unsent family details: warn once before dropping them
    $("logout-btn").dataset.sure = "1";
    $("logout-btn").textContent = "ಕಳುಹಿಸದ ವಿವರ ಅಳಿಯುತ್ತದೆ. ಮತ್ತೆ ಒತ್ತಿ / Unsent details will be deleted. Tap again";
    return;
  }
  drafts().forEach(k => localStorage.removeItem(k));   // names must not stay on a shared phone
  banner();
  try { await post("/api/logout"); } catch { /* offline: the session cookie expires by itself in 12 hours */ }
  ME = null;
  location.reload();
};
window.addEventListener("hashchange", route);
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
banner();
route();
syncDrafts();
