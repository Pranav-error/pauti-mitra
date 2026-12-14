// Records the Pauti Mitra walkthrough: starts a throwaway local copy of the app (same code and sample data as the hosted demo),
// drives it in headless Chrome, captures each beat with a caption, then builds an mp4 with ffmpeg.
// usage: node demo-video/make_video.mjs OUT_DIR
import { spawn, execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync, readFileSync, rmSync } from "node:fs";
import { join, resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "..");
const OUT = resolve(process.argv[2] || join(REPO, "demo-video", "out"));
const PORT = 8830, CDP_PORT = 9341;
const BASE = `http://127.0.0.1:${PORT}`;
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const PDFTOPPM = "/opt/homebrew/bin/pdftoppm";
rmSync(OUT, { recursive: true, force: true });
mkdirSync(OUT, { recursive: true });
const sleep = ms => new Promise(r => setTimeout(r, ms));

// ---------- throwaway app server (samples on, no paid keys) ----------
const fernet = execFileSync(join(REPO, ".venv313/bin/python"), ["-c", "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"]).toString().trim();
const server = spawn(join(REPO, ".venv313/bin/uvicorn"), ["server.main:app", "--host", "127.0.0.1", "--port", String(PORT), "--log-level", "warning"], {
  cwd: REPO, stdio: "ignore",
  env: { ...process.env, PAUTI_SECRET: "video", PAUTI_FERNET_KEY: fernet, PAUTI_ADAPTERS: "demo", DATABASE_URL: `sqlite:///${OUT}/v.db`, PAUTI_FILES: `${OUT}/files`, LYZR_API_KEY: "", LYZR_AGENT_ID: "", SARVAM_API_KEY: "" },
});
const chrome = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${CDP_PORT}`, "--disable-gpu", "--hide-scrollbars", `--user-data-dir=${OUT}/chrome`, "about:blank"], { stdio: "ignore" });
const cleanup = () => { try { server.kill(); } catch {} try { chrome.kill(); } catch {} };
process.on("exit", cleanup);
for (let i = 0; i < 80; i++) { try { if ((await fetch(`${BASE}/healthz`)).ok) break; } catch {} await sleep(250); }

// ---------- CDP ----------
let tabs;
for (let i = 0; i < 40; i++) { try { tabs = await (await fetch(`http://127.0.0.1:${CDP_PORT}/json`)).json(); break; } catch { await sleep(250); } }
const ws = new WebSocket(tabs.find(t => t.type === "page").webSocketDebuggerUrl);
await new Promise(r => (ws.onopen = r));
let mid = 0; const pend = {};
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend[m.id]) pend[m.id](m); };
const cdp = (method, params = {}) => new Promise(r => { pend[++mid] = r; ws.send(JSON.stringify({ id: mid, method, params })); });
const js = async expr => { const r = await cdp("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true }); if (r.result?.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0, 300)); return r.result?.result?.value; };
await cdp("Page.enable"); await cdp("Runtime.enable");
const desktop = () => cdp("Emulation.setDeviceMetricsOverride", { width: 1280, height: 720, deviceScaleFactor: 1.5, mobile: false });
await desktop();
const until = async (expr, what, ms = 40000) => { for (const t0 = Date.now(); Date.now() - t0 < ms; await sleep(150)) if (await js(expr)) return; throw new Error("timed out: " + what); };
const go = async (url, wait = 900) => { await cdp("Page.navigate", { url }); await sleep(wait); };

// ---------- beats ----------
const beats = []; let n = 0;
const shot = async (dur, caption) => {
  if (caption !== undefined) await cap(caption);
  const r = await cdp("Page.captureScreenshot", { format: "png" });
  const f = join(OUT, `f${String(++n).padStart(3, "0")}.png`);
  writeFileSync(f, Buffer.from(r.result.data, "base64"));
  beats.push({ f, dur });
};
const cap = text => js(`(() => { let d = document.getElementById('vcap'); if (!d) { d = document.createElement('div'); d.id = 'vcap';
  d.style.cssText = 'position:fixed;left:50%;bottom:20px;transform:translateX(-50%);width:max-content;max-width:1060px;background:rgba(15,22,19,.93);color:#fff;padding:12px 24px;border-radius:12px;font:600 21px/1.35 -apple-system,Helvetica,Arial,sans-serif;text-align:center;z-index:99999;box-shadow:0 8px 30px rgba(0,0,0,.35)'; document.body.appendChild(d); }
  d.innerHTML = ${JSON.stringify(text || "")}; d.style.display = ${JSON.stringify(text || "")} ? 'block' : 'none'; })()`);
const ring = async sel => { await js(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); if (!e) return; e.scrollIntoView({block: 'center'}); const r = e.getBoundingClientRect();
  let d = document.getElementById('vring'); if (!d) { d = document.createElement('div'); d.id = 'vring'; document.body.appendChild(d); }
  d.style.cssText = 'position:fixed;z-index:99998;pointer-events:none;border:4px solid #7c3aed;border-radius:14px;background:rgba(124,58,237,.14);box-shadow:0 0 0 6px rgba(124,58,237,.18);left:' + (r.left - 6) + 'px;top:' + (r.top - 6) + 'px;width:' + (r.width + 12) + 'px;height:' + (r.height + 12) + 'px'; })()`); await sleep(250); };
const unring = () => js(`(() => { const d = document.getElementById('vring'); if (d) d.remove(); })()`);
const click = async sel => { await unring(); await js(`document.querySelector(${JSON.stringify(sel)}).click()`); await sleep(500); };
const center = sel => js(`document.querySelector(${JSON.stringify(sel)}).scrollIntoView({block: 'center'})`);

const cardCSS = `*{box-sizing:border-box}body{margin:0;width:1280px;height:720px;font-family:-apple-system,"Helvetica Neue",Arial,"Noto Sans Kannada","Kannada Sangam MN",sans-serif;display:flex;flex-direction:column;justify-content:center;padding:0 110px}
.dark{background:#17201c;color:#f1f4f2}.light{background:#f3f4f1;color:#17201c}h1{font-size:68px;line-height:1.08;margin:0 0 20px;letter-spacing:-.01em}h2{font-size:46px;line-height:1.15;margin:0 0 22px}
p{font-size:26px;line-height:1.5;margin:0 0 14px;max-width:1000px}.mute{color:#a8b3ac}.light .mute{color:#58635d}.chips{display:flex;gap:12px;flex-wrap:wrap;margin-top:26px}
.chip{border:1px solid #556;border-radius:999px;padding:8px 18px;font-size:18px;color:#d6ded9}.pu{color:#a78bfa}.light .pu{color:#7c3aed}.logo{width:84px;height:84px;border-radius:20px;margin-bottom:26px}
.cols{display:flex;gap:26px}.col{flex:1;background:#fff;border:1px solid #dde2dd;border-radius:16px;padding:24px 28px}.col h3{margin:0 0 12px;font-size:25px}.col ul{margin:0;padding-left:22px;font-size:21px;line-height:1.55}
.big{font-size:60px;font-weight:800;color:#7c3aed;line-height:1}small{display:block;font-size:17px;color:#58635d;margin-top:14px}`;
const card = async (name, theme, body, wait = 500) => { const f = join(OUT, `${name}.html`); writeFileSync(f, `<!doctype html><meta charset="utf-8"><style>${cardCSS}</style><body class="${theme}">${body}</body>`); await go("file://" + f, wait); };
const LOGO = "file://" + join(REPO, "server/static/img/logo.svg");

// ===== 1. title =====
await card("title", "dark", `<img class="logo" src="${LOGO}"><h1>Pauti Mitra</h1><p>Inherited land, in the right names. In Kannada.</p><p class="mute">Prototype walkthrough, from the officer's first tap to the family's papers.</p>
  <div class="chips"><span class="chip">Tech4Bharat GAVS 2026</span><span class="chip">Theme 1.2 · Real Estate and Land</span><span class="chip">Team qwerty</span><span class="chip">Made-up records only</span></div>`);
await shot(4);
// ===== 2. problem =====
await card("problem", "dark", `<p class="pu" style="font-size:22px;font-weight:700">THE PROBLEM</p><h1>52.55 lakh land holdings in Karnataka still stand in the names of dead farmers.</h1>
  <p>The state is moving them to the heirs, free of charge, door to door. Families still arrive unprepared: heirs missed, a court case found at the counter, papers missing.</p><p class="mute" style="font-size:20px">Source: PTI, 23 July 2025, Revenue Minister Krishna Byre Gowda.</p>`);
await shot(7);

// ===== 3. welcome and login =====
await go(BASE + "/", 1800);
await shot(3, "Open the link. No sign-up: tap <b>Try the demo</b>.");
await ring("#demo-btn"); await shot(1.6, "Open the link. No sign-up: tap <b>Try the demo</b>.");
await click("#demo-btn");
await until("document.querySelectorAll('#items .item').length === 3", "work-list");
await sleep(900);
await shot(3, "First login: a short tour starts by itself and explains each part.");
await js("document.querySelector('#tour-next').click()"); await sleep(600);
await shot(3, "It points at each part of the page, with a plain explanation.");
await js("document.querySelector('#tour-skip').click()"); await sleep(500);

// ===== 4. work-list =====
await js("window.scrollTo(0, 0)");
await shot(5.5, "The work-list: families to visit, a summary, and the news strip. Three <b>made-up</b> sample families, each at a different stage.");
// ===== 5. instant answers =====
await ring("#faq .q[data-id=documents]"); await shot(1.4, "Common questions get an instant answer from <b>23 vetted answers</b>.");
await click("#faq .q[data-id=documents]");
await until("document.querySelector('#o-ask').innerText.includes('Aadhaar') || document.querySelector('#o-ask').innerText.length > 80", "answer");
await center("#o-ask"); await shot(6, "Kannada and English, with a spoken version. <b>No AI-written text ever reaches a family.</b>");

// ===== 6. a finished case =====
await js("window.scrollTo(0, 0)");
await click("#items .item:nth-child(1)");
await until("!!document.querySelector('.casehead')", "case page");
await js("window.scrollTo(0, 0)"); await sleep(400);
await shot(6, "A finished case: who died, the land, the next step, and one line on every step.");

// ===== 7. a fresh case, end to end =====
await js("location.hash = '#/worklist'"); await until("document.querySelectorAll('#items .item').length === 3", "list");
await ring("#items .item.fresh"); await shot(1.6, "Now a fresh family, end to end.");
await click("#items .item.fresh");
await until("!!document.querySelector('#consent-btn')", "fresh case");
const caseId = await js("location.hash.split('/')[2]");
await js("window.scrollTo(0, 0)"); await sleep(300);
await shot(3.5, "A new case. Six short steps, one at a time. Next: get the family's consent.");
await center("#consent-btn"); await ring("#consent-btn"); await shot(2.6, "<b>1. Consent.</b> Nothing is saved until the family agrees.");
await click("#consent-btn");
await until("!!document.querySelector('#example-family')", "family step open");
await sleep(400); await center("#s-family");
await ring("#example-family"); await shot(2.2, "<b>2. Family.</b> Every child, married daughters too. (Demo shortcut: fill an example family.)");
await click("#example-family"); await sleep(400); await center("#s-family");
await shot(4.2, "Ramappa died leaving a widow, a son, a daughter, and a dead son's family.");
await click("#family-btn");
await until("document.querySelector('#o-family').innerText.includes('✓')", "family saved");
await shot(2.4, "Saved. The next step opens by itself.");
await center("#s-land"); await ring("#land-btn");
await click("#example-land"); await sleep(300); await center("#s-land"); await ring("#land-btn");
await shot(2.4, "<b>3. Land.</b> Village and survey number, looked up on the land record.");
await click("#land-btn");
await until("document.querySelector('#o-land').innerText.includes('✓')", "land found");
if (await js("!!document.querySelector('#o-land .err, #o-land .warn')")) throw new Error("land step shows a warning: the example family does not match the demo RTC owner");
await center("#s-land"); await shot(4.2, "Found. The record is made up in this demo, and the dead owner is still on it.");
await center("#check-btn"); await ring("#check-btn"); await shot(2, "<b>4. Blockers and heirs.</b>");
await click("#check-btn");
await until("document.querySelector('#o-check').innerText.includes('1/8')", "heirs");
await js("(() => { const r = document.querySelector('#s-check').getBoundingClientRect(); window.scrollBy(0, r.top - 96); })()"); await sleep(300);   // table fully above the caption bar
await shot(8, "Court cases and pending sales are checked. Each heir's <b>exact share</b> is worked out by tested rules, not guessed by AI.");
await center("#readback-btn"); await ring("#readback-btn"); await shot(1.8, "<b>5. Read back.</b>");
await click("#readback-btn");
await until("!!document.querySelector('#confirm-btn')", "readback");
await center("#s-confirm"); await shot(6, "The result is read out in Kannada. The family hears it before anything is made.");
await ring("#confirm-btn"); await shot(1.8, "The family says yes.");
await click("#confirm-btn");
await until("document.querySelector('#s-papers .status-tag').textContent === 'Next'", "papers step");
await center("#papers-btn"); await ring("#papers-btn"); await shot(2, "<b>6. Papers.</b> One tap makes the pack.");
await click("#papers-btn"); await sleep(900);
await shot(2.2, "Making the pack. About ten seconds.");
await until("!!document.querySelector('.packready')", "pack", 90000);
await center(".packready"); await sleep(300);
await shot(5, "<b>The papers pack is ready.</b> Open it, or download the PDF.");

// the pack itself
const b64 = await js(`fetch('/api/cases/${caseId}/pack').then(r => r.arrayBuffer()).then(b => { let s = ''; const u = new Uint8Array(b); for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode(...u.subarray(i, i + 8192)); return btoa(s); })`);
writeFileSync(join(OUT, "pack.pdf"), Buffer.from(b64, "base64"));
execFileSync(PDFTOPPM, ["-r", "110", "-png", join(OUT, "pack.pdf"), join(OUT, "packpg")]);
const pages = execFileSync("/bin/ls", [OUT]).toString().split("\n").filter(x => /^packpg-\d+\.png$/.test(x));
const PACK_CAPS = [
  "Page 1: the heirs and their exact shares, with each heir's area.",
  "Blockers found on this land, and the documents the family needs.",
  "The family tree drawing, and an affidavit draft with a false-affidavit warning.",
  "The Aadhaar OTP-day list: who must be reachable on the officer's visit.",
];
for (let i = 0; i < Math.min(pages.length, 4); i++) {
  const f = join(OUT, `pg${i}.html`);
  writeFileSync(f, `<!doctype html><meta charset="utf-8"><style>body{margin:0;width:1280px;height:720px;background:#2b3330;display:grid;place-items:center}img{height:610px;box-shadow:0 20px 50px rgba(0,0,0,.5);background:#fff}</style><body><img src="${pages[i]}"></body>`);
  await go("file://" + f, 500); await shot(i === 0 ? 5 : 4, PACK_CAPS[i]);
}

// ===== 8. history =====
await go(BASE + `/#/case/${caseId}/history`, 1500);
await shot(5, "Every action is recorded in a history, <b>without names</b>.");

// ===== 9. on a phone =====
await go(BASE + `/#/case/1`, 1500);
await cdp("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
await go(BASE + `/#/case/1`, 1500); await js("location.reload()"); await sleep(1800); await js("window.scrollTo(0, 0)"); await cap(""); await sleep(300);
const pr = await cdp("Page.captureScreenshot", { format: "png" }); writeFileSync(join(OUT, "phone.png"), Buffer.from(pr.result.data, "base64"));
await desktop();
writeFileSync(join(OUT, "phone.html"), `<!doctype html><meta charset="utf-8"><style>body{margin:0;width:1280px;height:720px;background:#f3f4f1;font-family:-apple-system,Helvetica,Arial,sans-serif;display:flex;align-items:center;gap:70px;padding:0 120px}
.ph{width:340px;height:668px;border-radius:44px;background:#17201c;padding:11px;flex:none;box-shadow:0 30px 60px -24px rgba(0,0,0,.45)}.ph div{width:100%;height:100%;border-radius:34px;overflow:hidden;background:#fff}.ph img{width:100%;display:block}
h1{font-size:46px;line-height:1.12;margin:0 0 18px}p{font-size:25px;line-height:1.5;color:#34423b;margin:0 0 12px;max-width:560px}</style>
<body><div class="ph"><div><img src="phone.png"></div></div><section><h1>Built for a phone, too</h1><p>The same app, on the officer's phone, in Kannada and English.</p><p>Family details are kept on the phone when there is no network, and sent when it returns.</p></section></body>`);
await go("file://" + join(OUT, "phone.html"), 700); await shot(6);

// ===== 10. WhatsApp preview (simulated) =====
const WA = "file://" + join(HERE, "whatsapp_preview.html");
const WA_STEPS = [
  [2, "Preview, <b>simulated</b>: WhatsApp is not connected to a live number yet. These are real agent replies, replayed.", 4.5],
  [3, "A family member sends a <b>Kannada voice note</b>. The agent asks for consent first.", 5.5],
  [6, "One question at a time: the father's name, then every child, daughters too.", 6],
  [9, "Land found, no court case, and every heir's share, read back in Kannada.", 8],
  [11, "After the family says yes, the <b>PDF pack arrives on WhatsApp</b>, with a spoken reply.", 7],
];
for (const [k, text, dur] of WA_STEPS) { await go(`${WA}?n=${k}`, 700); await shot(dur, text); }

// ===== 11. government benefit =====
await card("gov", "light", `<h2>What the state gains: a scenario, not a forecast</h2><div class="cols">
  <div class="col"><h3>Land that can be sold</h3><div class="big">≥ ₹315 cr</div><p style="font-size:20px;margin-top:14px">Stamps and registration brought in about <b>₹22,353 crore</b> in 2024-25 (CAG, provisional). If just 1% of the 52.55 lakh holdings are sold after clearing, at an assumed ₹10 lakh each, a sale pays about 6% in duty and fees.</p><small>Our assumptions: 1% sold, ₹10 lakh each. A pilot would replace them.</small></div>
  <div class="col"><h3>Money to the right families</h3><div class="big">₹60 cr / year</div><p style="font-size:20px;margin-top:14px">Land in a dead person's name blocks schemes such as PM-Kisan. Every 1 lakh such records still being paid is ₹6,000 × 1 lakh a year.</p><small>Arithmetic only. How many records are actually paid is not known.</small></div>
  <div class="col"><h3>Next, not built yet</h3><div class="big" style="font-size:40px;line-height:1.2">Conversion fees</div><p style="font-size:20px;margin-top:14px">State audits repeatedly find conversion fines not levied. Our map checks could flag land used differently from its record.</p><small>A roadmap idea, after a pilot.</small></div></div>`, 600);
await shot(10);
// ===== 12. built vs next =====
await card("status", "light", `<h2>Built and tested, and what is still needed</h2><div class="cols">
  <div class="col"><h3 style="color:#1c7a4a">Built and tested</h3><ul><li>Officer app, with consent and read-back gates</li><li>Heir rules for the Hindu Succession Act, tested</li><li>Live checks of Bhoomi and e-Chawadi (made-up records in this demo)</li><li>Bilingual papers pack, 23 vetted answers</li><li>Kannada speech in and out</li><li>Automatic tests, and a browser test of the whole flow</li></ul></div>
  <div class="col"><h3 style="color:#935500">Still needed</h3><ul><li>WhatsApp connected to a real number (the chat shown was a preview)</li><li>Real village officers and real phone audio</li><li>A lawyer to check the heir rules and the pack</li><li>A native speaker to review the Kannada</li><li>Official data feeds from the department</li></ul></div></div>`, 600);
await shot(11);
// ===== 13. end =====
await card("end", "dark", `<img class="logo" src="${LOGO}"><h1>Try it</h1><p>pauti-mitra-demo.onrender.com &nbsp;·&nbsp; tap <b>Try the demo</b></p><p class="mute">Code: github.com/Pranav-error/pauti-mitra</p>
  <div class="chips"><span class="chip">Free for families</span><span class="chip">Banks and service centres pay per report or application</span><span class="chip">Team qwerty</span></div>`);
await shot(7);

// ---------- build the video ----------
const list = beats.map(b => `file '${b.f}'\nduration ${b.dur}`).join("\n") + `\nfile '${beats.at(-1).f}'\n`;
writeFileSync(join(OUT, "list.txt"), list);
const total = beats.reduce((s, b) => s + b.dur, 0);
const mp4 = join(OUT, "pauti-mitra-demo.mp4");
execFileSync("/opt/homebrew/bin/ffmpeg", ["-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", join(OUT, "list.txt"),
  "-vf", `scale=1920:1080:flags=lanczos,fps=30,format=yuv420p,fade=t=in:st=0:d=0.6,fade=t=out:st=${(total - 0.8).toFixed(1)}:d=0.8`,
  "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-movflags", "+faststart", mp4]);
console.log(`beats=${beats.length} seconds=${total.toFixed(1)} -> ${mp4}`);
cleanup();
process.exit(0);
