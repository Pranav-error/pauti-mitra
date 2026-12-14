// Clean screenshots (no captions or rings) of a throwaway local copy of the app, for the launch video.
// usage: node demo-video/launch/capture.mjs SHOTS_DIR
import { spawn, execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync, rmSync } from "node:fs";
import { join, resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "../..");
const OUT = resolve(process.argv[2]);
const PORT = 8831, CDP_PORT = 9342, BASE = `http://127.0.0.1:${PORT}`;
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
rmSync(OUT, { recursive: true, force: true }); mkdirSync(OUT, { recursive: true });
const sleep = ms => new Promise(r => setTimeout(r, ms));

const fernet = execFileSync(join(REPO, ".venv313/bin/python"), ["-c", "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"]).toString().trim();
const server = spawn(join(REPO, ".venv313/bin/uvicorn"), ["server.main:app", "--host", "127.0.0.1", "--port", String(PORT), "--log-level", "warning"], {
  cwd: REPO, stdio: "ignore",
  env: { ...process.env, PAUTI_SECRET: "launch", PAUTI_FERNET_KEY: fernet, PAUTI_ADAPTERS: "demo", DATABASE_URL: `sqlite:///${OUT}/v.db`, PAUTI_FILES: `${OUT}/files`, LYZR_API_KEY: "", LYZR_AGENT_ID: "", SARVAM_API_KEY: "" } });
const chrome = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${CDP_PORT}`, "--disable-gpu", "--hide-scrollbars", `--user-data-dir=${OUT}/chrome`, "about:blank"], { stdio: "ignore" });
const cleanup = () => { try { server.kill(); } catch {} try { chrome.kill(); } catch {} };
process.on("exit", cleanup);
for (let i = 0; i < 80; i++) { try { if ((await fetch(`${BASE}/healthz`)).ok) break; } catch {} await sleep(250); }
let tabs; for (let i = 0; i < 40; i++) { try { tabs = await (await fetch(`http://127.0.0.1:${CDP_PORT}/json`)).json(); break; } catch { await sleep(250); } }
const ws = new WebSocket(tabs.find(t => t.type === "page").webSocketDebuggerUrl); await new Promise(r => (ws.onopen = r));
let mid = 0; const pend = {};
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend[m.id]) pend[m.id](m); };
const cdp = (method, params = {}) => new Promise(r => { pend[++mid] = r; ws.send(JSON.stringify({ id: mid, method, params })); });
const js = async expr => { const r = await cdp("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true }); if (r.result?.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0, 300)); return r.result?.result?.value; };
await cdp("Page.enable"); await cdp("Runtime.enable");
await cdp("Page.addScriptToEvaluateOnNewDocument", { source: "localStorage.setItem('pm-notour','1')" });
const desktop = () => cdp("Emulation.setDeviceMetricsOverride", { width: 1280, height: 720, deviceScaleFactor: 2, mobile: false });
await desktop();
const until = async (expr, what, ms = 40000) => { for (const t0 = Date.now(); Date.now() - t0 < ms; await sleep(150)) if (await js(expr)) return; throw new Error("timed out: " + what); };
const go = async (url, wait = 900) => { await cdp("Page.navigate", { url }); await sleep(wait); };
const snap = async (name, clip) => { const r = await cdp("Page.captureScreenshot", { format: "png", ...(clip ? { clip: { ...clip, scale: 2 } } : {}) }); writeFileSync(join(OUT, name + ".png"), Buffer.from(r.result.data, "base64")); console.log("shot", name); };
const click = async sel => { await js(`document.querySelector(${JSON.stringify(sel)}).click()`); await sleep(500); };
const top = () => js("window.scrollTo(0, 0)");
const scrollTo = (sel, offset = 90) => js(`(() => { const r = document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect(); window.scrollBy(0, r.top - ${offset}); })()`);

// welcome (logged out)
await go(BASE + "/", 1800); await snap("welcome");
await click("#demo-btn");
await until("document.querySelectorAll('#items .item').length === 3", "work-list"); await sleep(800); await top(); await snap("worklist");
// instant answer
await click("#faq .q[data-id=documents]"); await until("document.querySelector('#o-ask').innerText.length > 80", "answer");
await js("document.querySelector('#s-ask').scrollIntoView({block: 'center'})"); await sleep(300); await snap("answer");
// finished sample case
await js("location.hash = '#/worklist'"); await until("document.querySelectorAll('#items .item').length === 3", "list"); await top();
await click("#items .item:nth-child(1)"); await until("!!document.querySelector('.casehead')", "case"); await top(); await sleep(400); await snap("finished");
// fresh case, end to end
await js("location.hash = '#/worklist'"); await until("document.querySelectorAll('#items .item').length === 3", "list");
await click("#items .item.fresh"); await until("!!document.querySelector('#consent-btn')", "fresh"); const caseId = await js("location.hash.split('/')[2]");
await top(); await snap("consent");
await click("#consent-btn"); await until("!!document.querySelector('#example-family')", "family step");
await click("#example-family"); await sleep(300); await scrollTo("#s-family", 80); await snap("family");
await click("#family-btn"); await until("document.querySelector('#o-family').innerText.includes('✓')", "family saved");
await click("#example-land"); await click("#land-btn"); await until("document.querySelector('#o-land').innerText.includes('✓')", "land");
if (await js("!!document.querySelector('#o-land .err, #o-land .warn')")) throw new Error("land step shows a warning");
await scrollTo("#s-land", 80); await snap("land");
await click("#check-btn"); await until("document.querySelector('#o-check').innerText.includes('1/8')", "heirs");
await scrollTo("#s-check", 80); await sleep(300); await snap("heirs");
await click("#readback-btn"); await until("!!document.querySelector('#confirm-btn')", "readback");
await scrollTo("#s-confirm", 80); await snap("readback");
await click("#confirm-btn"); await until("document.querySelector('#s-papers .status-tag').textContent === 'Next'", "papers step");
await click("#papers-btn"); await until("!!document.querySelector('.packready')", "pack", 90000);
await scrollTo("#s-papers", 90); await sleep(300); await snap("pack");
const b64 = await js(`fetch('/api/cases/${caseId}/pack').then(r => r.arrayBuffer()).then(b => { let s = ''; const u = new Uint8Array(b); for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode(...u.subarray(i, i + 8192)); return btoa(s); })`);
writeFileSync(join(OUT, "pack.pdf"), Buffer.from(b64, "base64"));
execFileSync("/opt/homebrew/bin/pdftoppm", ["-r", "130", "-f", "1", "-l", "4", "-png", join(OUT, "pack.pdf"), join(OUT, "packpg")]);
await go(BASE + `/#/case/${caseId}/history`, 1500); await top(); await snap("history");
// the officer's phone
await go(BASE + "/#/case/1", 1500);
await cdp("Emulation.setDeviceMetricsOverride", { width: 390, height: 716, deviceScaleFactor: 3, mobile: true });   // the page area of an 844pt phone, under a status bar and above a browser bar
await js("location.reload()"); await sleep(2000); await top(); await snap("phone"); await desktop();
// the WhatsApp preview phone (simulated)
await cdp("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 2, mobile: false });
await cdp("Emulation.setDefaultBackgroundColorOverride", { color: { r: 0, g: 0, b: 0, a: 0 } });   // transparent corners around the phone
for (const k of [3, 6, 9, 11]) {
  await go(`file://${join(HERE, "..", "whatsapp_preview.html")}?n=${k}&cap=1`, 900);
  const r = await js("(() => { const b = document.querySelector('.phone').getBoundingClientRect(); return {x: b.x, y: b.y, width: b.width, height: b.height}; })()");
  await snap(`wa${k}`, r);
}
await cdp("Emulation.setDefaultBackgroundColorOverride", {});
console.log("done", OUT); cleanup(); process.exit(0);
