// End-to-end test of the officer PWA in headless Chrome (CDP, no npm packages).
// Run: start the server with demo data, then  BASE=http://127.0.0.1:8780 node tests/e2e_pwa.mjs
import { spawn } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const BASE = process.env.BASE || "http://127.0.0.1:8780";
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const PORT = 9300 + Math.floor(Math.random() * 500);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const fail = m => { console.error("FAIL:", m); process.exit(1); };

const chrome = spawn(CHROME, ["--headless=new", "--disable-gpu", `--remote-debugging-port=${PORT}`, "--no-first-run",
  "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
  `--user-data-dir=${mkdtempSync(join(tmpdir(), "pm-e2e-"))}`, "about:blank"], { stdio: "ignore" });
process.on("exit", () => chrome.kill());

let tabs;
for (let i = 0; i < 50 && !tabs; i++) {
  try { tabs = await (await fetch(`http://127.0.0.1:${PORT}/json`)).json(); } catch { await sleep(200); }
}
const page = tabs.find(t => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise(r => ws.addEventListener("open", r));
let seq = 0;
const pending = new Map();
ws.addEventListener("message", e => {
  const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
});
const cdp = (method, params = {}) => new Promise(r => { const id = ++seq; pending.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
async function js(expr) {
  const r = await cdp("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.result?.exceptionDetails) fail(`js error in ${expr}: ${JSON.stringify(r.result.exceptionDetails).slice(0, 400)}`);
  return r.result?.result?.value;
}
async function until(expr, what, ms = 20000) {
  for (const t0 = Date.now(); Date.now() - t0 < ms; await sleep(150)) if (await js(expr)) return;
  fail(`timed out waiting for ${what}; page: ${(await js("document.body.innerText")).slice(0, 600)}`);
}
const visible = sel => js(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); return !!e && e.getClientRects().length > 0; })()`);
const click = sel => js(`document.querySelector(${JSON.stringify(sel)}).click()`);
const type = (sel, v) => js(`(e => { e.value = ${JSON.stringify(v)}; e.dispatchEvent(new Event('input')); })(document.querySelector(${JSON.stringify(sel)}))`);

await cdp("Runtime.enable");
await cdp("Network.enable");
await cdp("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
const SHOTS = process.env.SHOTS;   // optional folder: save phone screenshots for the deck
const shot = async name => {
  if (!SHOTS) return;
  const { writeFileSync } = await import("node:fs");
  const r = await cdp("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
  writeFileSync(join(SHOTS, name + ".png"), Buffer.from(r.result.data, "base64"));
};
const narrow = async where => { if (!(await js("document.documentElement.scrollWidth <= 390"))) fail(`horizontal scroll on ${where}`); };

// 1. log in, see the work-list
await cdp("Page.addScriptToEvaluateOnNewDocument", { source: "localStorage.setItem('pm-notour', '1')" });   // the tour is tested once below; elsewhere it would sit on top of the page
await cdp("Page.navigate", { url: `${BASE}/#/login` });
await until("!!document.querySelector('#login-phone')", "login form");
if (!(await js("document.body.innerText.includes('demo')"))) fail("demo login hint not shown in demo mode");
// one tap on "Try the demo" logs straight in, no typing
if (await js("document.querySelector('#nav').hidden") !== true) fail("nav visible before login");
// Chrome must not machine-translate the bilingual page (it turned the name into "Grandson's friend")
if (!(await js("document.documentElement.getAttribute('translate') === 'no' && !!document.querySelector('meta[name=google][content=notranslate]')"))) fail("page is not marked notranslate");
await js("localStorage.removeItem('pm-notour')");
await click("#demo-btn");
await until("document.querySelectorAll('.item').length === 3", "work-list after the demo button");
// guided tour: opens by itself on first login, Skip ends it for good, the Guide button brings it back
await until("!!document.querySelector('#tour-card')", "tour on first login");
if (!(await js("document.querySelector('#tour-n').textContent === '1 of 4'"))) fail("tour does not start at step 1 of 4");
await shot("tour-1");
await click("#tour-next");
await until("document.querySelector('#tour-n').textContent === '2 of 4' && document.querySelector('#tour-t').textContent.includes('Work-list')", "tour step 2");
await sleep(400);
await shot("tour-2");
if (SHOTS) {   // the same tour on a laptop screen
  await cdp("Emulation.setDeviceMetricsOverride", { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });
  await sleep(500);
  await shot("tour-desktop-2");
  await click("#tour-skip");
  await sleep(300);
  await js("window.scrollTo(0, 0)");
  await sleep(200);
  await shot("desktop-worklist");
  if (!(await js("(() => { const a = [...document.querySelectorAll('.split > section')].map(e => Math.round(e.getBoundingClientRect().bottom)); return a.length === 2 && a[0] === a[1]; })()"))) fail("the two work-list cards do not end at the same height on desktop");
  await cdp("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
  await js("localStorage.removeItem('pm-tour:v1:demo:list'); localStorage.removeItem('pm-tour:v1:demo:case'); location.reload()");
  await until("!!document.querySelector('#tour-card')", "tour again after reset");
}
await click("#tour-skip");
await until("!document.querySelector('#tour')", "tour closed by Skip");
await js("location.reload()");
await until("document.querySelectorAll('.item').length === 3", "work-list after reload");
await sleep(600);
if (await js("!!document.querySelector('#tour')")) fail("tour came back after Skip");
await click("#guide-btn");
await until("!!document.querySelector('#tour-card')", "tour from the Guide button");
// walk the whole list tour (all flags were set by the earlier Skip): "Open a family" must open a not-started family and the case tour must carry on
for (let k = 0; k < 3; k++) { await click("#tour-next"); await sleep(250); }
if (!(await js("document.querySelector('#tour-next').textContent === 'Open a family'"))) fail("last list-tour step is not 'Open a family'");
await click("#tour-next");
await until("location.hash.startsWith('#/case/') && !!document.querySelector('#tour-card') && document.querySelector('#tour-t').textContent.includes('Consent')", "case tour continues after Open a family");
await sleep(400);
if (!(await visible("#s-family"))) fail("tour step target is hidden");
// on a phone the highlight must not run under the tour card, and enough of the step must stay visible: go to the tall Family step
await click("#tour-next"); await sleep(500);
if (!(await js("document.querySelector('#tour-t').textContent.includes('Family')"))) fail("did not reach the Family tour step");
if (!(await js("(() => { const s = document.querySelector('#tour-spot').getBoundingClientRect(), c = document.querySelector('#tour-card').getBoundingClientRect(); return s.bottom <= c.top + 1 && s.height >= 60; })()"))) fail("tour highlight runs under the card or is too small to see");
await click("#tour-skip");
await js("localStorage.setItem('pm-notour', '1')");
// the bare link opens the welcome page even when logged in, with a way to carry on
await cdp("Page.navigate", { url: `${BASE}/` });
await until("!!document.querySelector('#continue-btn') && !!document.querySelector('#demo-btn')", "welcome page with Continue when logged in");
if (!(await js("document.querySelector('#nav').hidden === true"))) fail("nav visible on the welcome page");
await click("#continue-btn");
await until("document.querySelectorAll('.item').length === 3", "work-list after Continue");
await click("#logout-btn");
await until("!!document.querySelector('#login-phone')", "login form again");
await type("#login-phone", "demo");
await type("#login-pw", "demo");
await click("#login-btn");
await until("document.querySelectorAll('.item').length === 3", "3 work-list items");
await narrow("work-list");
// phone header: the navigation buttons share one row and have equal width
if (!(await js("(() => { const b = [...document.querySelectorAll('#nav .navbtn')].filter(e => e.getClientRects().length); const tops = b.map(e => Math.round(e.getBoundingClientRect().top)), w = b.map(e => Math.round(e.getBoundingClientRect().width)); return b.length >= 2 && Math.max(...tops) - Math.min(...tops) <= 2 && Math.max(...w) - Math.min(...w) <= 2; })()"))) fail("phone header buttons are not one even row");
// summary tiles on the work-list
if (!(await js("document.querySelectorAll('.stats > div').length === 4 && document.querySelector('.stats b').innerText === '3'"))) fail("work-list summary tiles missing or wrong");
// the running news ticker moves, and can be paused
if (!(await js("getComputedStyle(document.querySelector('.ticker .belt')).animationName === 'belt'"))) fail("news ticker is not running");
await click("#tick-pause");
if (!(await js("getComputedStyle(document.querySelector('.ticker .belt')).animationPlayState === 'paused'"))) fail("news ticker did not pause");
await click("#tick-pause");
// text size controls
await click("#sz-up");
if (!(await js("document.documentElement.style.fontSize === '17px'"))) fail("larger text did not apply");
await click("#sz-reset");
if (!(await js("!!document.querySelector('.band.list') && getComputedStyle(document.querySelector('.band.list')).backgroundImage.includes('banner-list.jpg')"))) fail("work-list photo band missing");
// a tapped common question answers at once from the vetted list (no Lyzr)
await until("document.querySelectorAll('#faq button.q').length === 4", "four popular questions listed");
await type("#ask-q", "married");   // live search: narrows to the matching vetted question
await until("document.querySelectorAll('#faq button.q').length === 1 && !!document.querySelector('#faq button.q[data-id=married-daughter]')", "search narrows the questions");
await type("#ask-q", "zzzz");
await until("document.querySelectorAll('#faq button.q').length === 0 && document.querySelector('#faq').innerText.includes('No vetted question')", "no match message");
await type("#ask-q", "");
await until("document.querySelectorAll('#faq button.q').length === 4", "popular questions back");
// "Ask in my own words" with nothing typed must say so, not do nothing
await click("#ask-btn");
await until("document.querySelector('#o-ask').innerText.includes('Type a question first')", "message when asking with an empty box");
if (!(await js("document.activeElement && document.activeElement.id === 'ask-q'"))) fail("empty ask did not focus the question box");
await js("document.querySelector('#faq button.q[data-id=documents]').click()");
await until("document.querySelector('#o-ask').innerText.includes('ನಾಡಕಚೇರಿ') && document.querySelector('#ask-audio')", "instant answer to a tapped question", 8000);
// a spoken answer is reached by a Listen button (phones block audio that starts by itself)
if (!(await visible("#listen-btn"))) fail("no Listen button on the answer");
await click("#listen-btn");
await until("document.querySelector('#listen-note').innerText !== ''  || !document.querySelector('#ask-audio').paused || document.querySelector('#ask-audio').readyState > 0", "Listen button reacts");
await js("document.querySelector('#faq').scrollIntoView()");
await shot("ask");
await type("#ask-q", "ದಾಖಲೆಗಳು ಏನು ಬೇಕು?");
await click("#ask-btn");
await until("document.querySelector('#o-ask').innerText.includes('ನಾಡಕಚೇರಿ')", "ask answer (fallback: Lyzr not set up in e2e)", 90000);
if (!(await js("(document.querySelector('#ask-audio')?.getAttribute('src') || '').startsWith('/api/ask/audio/')"))) fail("no listen button on the answer: " + await js("document.querySelector('#o-ask').innerHTML"));
// speak a question (fake microphone): record, stop, upload, answer
await js("document.querySelector('#o-ask').innerHTML = ''");
await click("#mic-btn");
await until("document.querySelector('#mic-btn').classList.contains('recording')", "recording started");
await sleep(1200);
await click("#mic-btn");
await until("document.querySelector('#o-ask').innerText.includes('ನಾಡಕಚೇರಿ')", "voice answer (fallback)", 90000);
await narrow("work-list with answer");
await shot("1-worklist");

// 2. one case all the way to the PDF
async function openItem(n) {
  await js(`location.hash = '#/worklist'`);
  await until("document.querySelectorAll('.item').length === 3", "work-list");
  await js(`document.querySelectorAll('.item')[${n}].click()`);
  await until("!!document.querySelector('#consent-btn')", "case page");
  await click("#consent-btn");
  await until("!!document.querySelector('#d-name') && document.querySelector('#s-family .status-tag').textContent === 'Next'", "family unlocked");
  await type("#d-name", "ರಾಮಪ್ಪ");
  await type("#d-spouse", "ಲಕ್ಷ್ಮಮ್ಮ");
  await type("#kids .p-name", "ರವಿ");
  return js("location.hash.split('/')[2]");
}
const cid = await openItem(0);
// demo helper for judges: one tap fills an example family (3 children, one died leaving a child); then put the test's own values back
await click("#example-family");
if (!(await js("document.querySelectorAll('#kids > .person').length === 3 && document.querySelector('#d-name').value === 'ರಾಮಪ್ಪ (Ramappa)'"))) fail("example family did not fill");
await click("#example-land");
if (!(await js("document.querySelector('#l-sur').value === '16'"))) fail("example land did not fill");
await js("document.querySelector('#kids').innerHTML = ''; document.querySelector('#add-kid').click()");
await type("#kids .p-name", "ರವಿ");
await type("#l-vil", ""); await type("#l-sur", ""); await type("#l-his", "");
await narrow("case page");
// the way back and the history link are buttons, not bare underlined text
if (!(await js("['a[href=\"#/worklist\"].btn', 'a[href$=\"/history\"].btn'].every(q => { const e = document.querySelector('.crumbs ' + q); return !!e && getComputedStyle(e).textDecorationLine === 'none' && e.getBoundingClientRect().height >= 34 && getComputedStyle(e).borderTopWidth !== '0px'; })"))) fail("case links are not styled as buttons");
// the case summary header lines up with the steps below it and names the next step
if (!(await js("(() => { const b = document.querySelector('.casehead').getBoundingClientRect(), s = document.querySelector('#s-consent').getBoundingClientRect(); return Math.abs(b.left - s.left) < 2 && Math.abs(b.right - s.right) < 2; })()"))) fail("case summary is not aligned with the sections");
if (!(await js("document.querySelector('.nextup b').innerText.includes('Enter the family')"))) fail("case summary does not name the next step");
// back button first and at the top-left, above the summary card
if (!(await js("(() => { const back = document.querySelector('.crumbs a'), card = document.querySelector('.casehead'); return back.getBoundingClientRect().left < 24 && back.getBoundingClientRect().bottom <= card.getBoundingClientRect().top + 1; })()"))) fail("back button is not at the top-left above the summary");
// form boxes in a row share edges: no overlap, nothing past the card edge
if (!(await js("(() => { const d = document.querySelector('#d-date').getBoundingClientRect(), r = document.querySelector('#d-rel').getBoundingClientRect(), s = document.querySelector('#s-family').getBoundingClientRect(); const overlap = !(d.right <= r.left + 1 || r.right <= d.left + 1 || d.bottom <= r.top + 1 || r.bottom <= d.top + 1); return !overlap && d.right <= s.right && r.right <= s.right; })()"))) fail("date and religion boxes overlap or overflow");
if (!(await js("['d-will', 'd-anc', 'd-dis'].every(id => document.getElementById(id).closest('label').getBoundingClientRect().height < 60)"))) fail("checkbox options are not compact");
if (!(await js("document.querySelector('#guide-btn').innerText.toLowerCase().includes('tour')"))) fail("tour button is not labelled as a tour");
await js("document.querySelector('#s-family').scrollIntoView()");
await shot("2-family");
await click("#family-btn");
await until("document.querySelector('#o-family').innerText.includes('✓')", "family saved");
if (!(await visible("#land-btn"))) fail("Land step is not usable after saving the family (still folded)");
if (!(await js("document.querySelector('#s-land .status-tag').textContent === 'Next'"))) fail("Land step not tagged Next after the family is saved");
await type("#l-vil", "ದೊಡ್ಡಮಸ್ಕಲ್");
await type("#l-sur", "16");
await click("#land-btn");
await until("document.querySelector('#o-land').innerText.includes('✓')", "land found");
if (!(await visible("#check-btn"))) fail("Check step is not usable after the land is found");
await js("document.querySelector('#s-land').scrollIntoView()");
await shot("3-land");
await click("#check-btn");
await until("document.querySelector('#o-check').innerText.includes('1/2')", "heirs shown");
if (!(await visible("#readback-btn"))) fail("Read-back step is not usable after the check");
await js("document.querySelector('#s-check').scrollIntoView()");
await shot("4-heirs");
await click("#readback-btn");
await until("!!document.querySelector('#confirm-btn')", "read-back text");
await js("document.querySelector('#s-confirm').scrollIntoView()");
await shot("5-readback");
await click("#confirm-btn");
await until("document.querySelector('#s-papers .status-tag').textContent === 'Next'", "papers step is next");
if (!(await visible("#papers-btn"))) fail("Papers step is not usable after the family confirms");
await click("#papers-btn");
await until("!!document.querySelector('#pack-link')", "pack link", 60000);
if (!(await visible(".packready")) || !(await js("document.querySelector('.packready').innerText.includes('Papers pack is ready')"))) fail("no clear 'pack is ready' card");
if (!(await js("document.querySelector('#pack-download').hasAttribute('download') && document.querySelector('#pack-download').getAttribute('download').endsWith('.pdf')"))) fail("no Download PDF button");
await js("document.querySelector('.packready').scrollIntoView({block: 'center'})");
await shot("7-pack");
// finished steps say what was decided, even when folded (reload the case: earlier steps fold, their summary lines stay visible)
await js(`location.reload()`);
await until("!!document.querySelector('#s-family .sum')", "summary lines on finished steps");
// a finished step is a real toggle: announced as a button, shows an arrow, opens and closes, works from the keyboard
if (!(await js("(() => { const h = document.querySelector('#s-family h2'); return h.getAttribute('role') === 'button' && h.tabIndex === 0 && h.getAttribute('aria-expanded') === 'false' && getComputedStyle(document.querySelector('#s-family .status-tag'), '::after').content !== 'none'; })()"))) fail("finished step is not an obvious toggle");
await js("document.querySelector('#s-family h2').dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true}))");
if (!(await visible("#d-name"))) fail("Enter on a finished step does not open it");
await js("document.querySelector('#s-family h2').click()");
if (await visible("#d-name")) fail("clicking an open finished step does not close it");
// the delete button is set apart and styled as dangerous
if (!(await js("(() => { const b = document.querySelector('#forget-btn'); return b.classList.contains('danger') && !!b.closest('.dangerzone'); })()"))) fail("delete is not set apart as a danger action");
// the History link sits at the right edge of the content
if (!(await js("(() => { const a = document.querySelector('.crumbs a.push').getBoundingClientRect(), s = document.querySelector('#s-consent').getBoundingClientRect(); return Math.abs(a.right - s.right) < 3; })()"))) fail("History link is not at the right edge");
if (!(await visible("#s-family .sum"))) fail("a folded finished step hides its summary line");
if (!(await js("document.querySelector('#s-family .sum').innerText.includes('child')"))) fail("family summary does not describe the family");
const head = await js(`fetch(document.querySelector('#pack-link').href).then(r => r.arrayBuffer()).then(b => String.fromCharCode(...new Uint8Array(b).slice(0, 4)))`);
if (head !== "%PDF") fail(`pack is not a PDF: ${head}`);
await click("#visit-btn");
await until("(document.querySelector('.casehead .chip') || {innerText: ''}).innerText.includes('Visit done')", "visit done stage");
console.log("ok full case", cid);

// 3. offline family save is kept on the phone and sent once when back online
const cid2 = await openItem(1);
await cdp("Network.emulateNetworkConditions", { offline: true, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
await click("#family-btn");
await until("!document.querySelector('#offline').hidden", "offline banner");
if (!(await js(`!!localStorage.getItem('pm_draft_${cid2}')`))) fail("draft not stored");
await cdp("Network.emulateNetworkConditions", { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
await js("window.dispatchEvent(new Event('online'))");
await js("window.dispatchEvent(new Event('online'))");   // a second sync attempt must not save twice
await until(`!localStorage.getItem('pm_draft_${cid2}') && document.querySelector('#offline').hidden`, "draft synced");
const saved = await js(`fetch('/api/cases/${cid2}').then(r => r.json()).then(c => c.children.map(k => k.name).join(','))`);
if (saved !== "ರವಿ") fail(`server has children ${saved}`);
const saves = await js(`fetch('/api/cases/${cid2}/audit').then(r => r.json()).then(a => a.filter(x => x.action === 'record_family' && x.detail === 'ok').length)`);
console.log("ok offline draft synced", cid2, "family saves:", saves);
const rows = await js(`fetch('/api/cases/${cid2}').then(r => r.json()).then(c => c.children.length)`);
if (rows !== 1) fail(`expected 1 child row, got ${rows}`);

// 4. history page
await js(`location.hash = '#/case/${cid}/history'`);
await until("document.querySelectorAll('.event').length >= 8", "history events");
await narrow("history");
await shot("6-history");
// 5. logging out on a shared phone removes unsent family names, after one warning
await cdp("Network.emulateNetworkConditions", { offline: true, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
await js(`localStorage.setItem('pm_draft_${cid}', JSON.stringify({deceased_name: 'ರಾಮಪ್ಪ'}))`);
await click("#logout-btn");
await until("document.querySelector('#logout-btn').dataset.sure === '1'", "logout warning");
if (!(await js(`!!localStorage.getItem('pm_draft_${cid}')`))) fail("draft dropped without a warning");
await click("#logout-btn");
await until(`!localStorage.getItem('pm_draft_${cid}')`, "drafts cleared on logout");
await cdp("Network.emulateNetworkConditions", { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
console.log("ok logout clears drafts");
console.log("PASS");
process.exit(0);
