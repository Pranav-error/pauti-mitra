// Launch-style product video for Pauti Mitra: designed scenes + narration + original music.
// usage: node demo-video/launch/make_launch.mjs WORK_DIR [--stills]
//   WORK_DIR must hold shots/ (capture.mjs) and vo/ (tts.py). --stills renders the scene frames only.
import { spawn, execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync, readFileSync, existsSync } from "node:fs";
import { join, resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "../..");
const WORK = resolve(process.argv[2]);
const STILLS_ONLY = process.argv.includes("--stills");
const SHOTS = join(WORK, "shots"), VO = join(WORK, "vo"), FR = join(WORK, "frames");
mkdirSync(FR, { recursive: true });
const durs = JSON.parse(readFileSync(join(VO, "durations.json"), "utf8"));
const u = f => "file://" + join(SHOTS, f);
const LOGO = "file://" + join(REPO, "server/static/img/logo.svg");
const HERO = "file://" + join(REPO, "server/static/img/hero.jpg");
const sleep = ms => new Promise(r => setTimeout(r, ms));

// ---------- design system ----------
const CSS = `*{box-sizing:border-box;margin:0}
body{width:1280px;height:720px;overflow:hidden;position:relative;background:#07100d;color:#f4f7f5;font-family:-apple-system,"SF Pro Display","Helvetica Neue",Arial,"Noto Sans Kannada","Kannada Sangam MN",sans-serif}
.bg{position:absolute;inset:0;background:radial-gradient(900px 620px at 84% 6%,rgba(124,58,237,.34),transparent 62%),radial-gradient(820px 640px at 6% 104%,rgba(28,122,74,.30),transparent 62%),linear-gradient(162deg,#0c1713,#111c18 55%,#090e0c)}
.abs{position:absolute}.c{left:0;right:0;text-align:center}
.h1{font-size:96px;font-weight:800;letter-spacing:-.03em;line-height:1.02}.h2{font-size:66px;font-weight:800;letter-spacing:-.025em;line-height:1.06}
.lead{font-size:29px;line-height:1.45;color:#b9c5be;font-weight:450}.small{font-size:19px;color:#8fa098;line-height:1.5}
.ac{color:#b9a4ff}.gr{color:#7ddba1}.dim{color:#5d6d65}
.pill{display:inline-block;padding:9px 20px;border-radius:999px;font-size:20px;font-weight:650}
.pill.y{background:#f3d36a;color:#4a3a05}.pill.p{background:rgba(185,164,255,.16);color:#d3c6ff;border:1px solid rgba(185,164,255,.4)}.pill.g{background:rgba(125,219,161,.14);color:#9ee6bb;border:1px solid rgba(125,219,161,.4)}
.logo{width:110px;height:110px;border-radius:26px;box-shadow:0 18px 50px -12px rgba(31,95,139,.7)}
.win{position:absolute;border-radius:14px;overflow:hidden;background:#fff;box-shadow:0 50px 100px -34px rgba(0,0,0,.8),0 0 0 1px rgba(255,255,255,.1)}
.win .tb{height:38px;background:#e8e9ea;display:flex;align-items:center;gap:8px;padding:0 14px}.win .tb i{display:block;width:12px;height:12px;border-radius:50%}
.win .url{margin:0 auto;display:flex;align-items:center;gap:7px;background:#fff;border-radius:8px;height:24px;padding:0 14px;font-size:13px;color:#4b5563;min-width:300px;justify-content:center}
.win .vp{overflow:hidden}.win .vp img{display:block;width:100%;height:100%;object-fit:cover}
.op{position:absolute;width:392px;height:800px;border-radius:60px;background:#0d0f10;padding:11px;box-shadow:0 0 0 2px #3b3f42 inset,0 0 0 3px #8d9296,0 50px 90px -30px rgba(0,0,0,.85);transform-origin:top left}
.op .scr{width:100%;height:100%;border-radius:50px;overflow:hidden;background:#fff;display:flex;flex-direction:column;position:relative}
.op .isl{position:absolute;top:11px;left:50%;transform:translateX(-50%);width:112px;height:32px;border-radius:20px;background:#000;z-index:3}
.op .stb{height:47px;flex:none;display:flex;align-items:flex-end;justify-content:space-between;padding:0 30px 5px 36px;font-weight:650;font-size:16px;color:#111;background:#fff}
.op img{display:block;width:100%;flex:none}.op .sb{flex:1;background:#f2f2f7;display:flex;align-items:center;justify-content:center;padding-bottom:18px}
.op .pl{display:flex;justify-content:space-between;align-items:center;gap:10px;background:#fff;border-radius:14px;height:38px;width:84%;padding:0 14px;font-size:14px;color:#222;box-shadow:0 1px 2px rgba(0,0,0,.12)}
.op .hm{position:absolute;bottom:8px;left:50%;transform:translateX(-50%);width:120px;height:5px;border-radius:3px;background:#111}
.wa{position:absolute;filter:drop-shadow(0 50px 50px rgba(0,0,0,.55))}
.chip{display:inline-flex;align-items:center;gap:12px;font-size:38px;font-weight:750;letter-spacing:-.01em}
.chip b{display:grid;place-items:center;width:58px;height:58px;border-radius:50%;background:#7c3aed;color:#fff;font-size:30px}
.list li{list-style:none;font-size:25px;line-height:1.3;padding:11px 0 11px 40px;position:relative;color:#dfe7e2;border-bottom:1px solid rgba(255,255,255,.07)}
.list li:before{content:"";position:absolute;left:0;top:19px;width:20px;height:20px;border-radius:50%;background:var(--dot)}
.col{position:absolute;top:140px;width:520px;border-radius:22px;padding:34px 38px 26px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1)}
.col h3{font-size:38px;margin-bottom:12px;letter-spacing:-.02em}`;
const page = inner => `<!doctype html><meta charset="utf-8"><style>${CSS}</style><body><div class="bg"></div>${inner}</body>`;
const LOCK = `<svg width="12" height="14" viewBox="0 0 12 14" fill="none" stroke="#6b7280" stroke-width="1.6"><rect x="1.5" y="6" width="9" height="6.5" rx="1.5"/><path d="M3.5 6V4a2.5 2.5 0 0 1 5 0v2"/></svg>`;
// crop: [x0, y0, x1] as fractions of the screenshot, to zoom in on the part that matters
const win = (img, { x, y, w, h, pos = "center top", rot = "", crop = null }) => {
  let im = `<img src="${u(img)}" style="object-position:${pos}">`;
  if (crop) { const sc = 1 / (crop[2] - crop[0]), iw = w * sc, ih = iw * 9 / 16; im = `<img src="${u(img)}" style="width:${iw}px;height:${ih}px;max-width:none;object-fit:fill;margin-left:${-crop[0] * iw}px;margin-top:${-crop[1] * ih}px">`; }
  return `<div class="win" style="left:${x}px;top:${y}px;width:${w}px;${rot ? `transform:${rot};` : ""}"><div class="tb"><i style="background:#ff5f57"></i><i style="background:#febc2e"></i><i style="background:#28c840"></i><span class="url">${LOCK}pauti-mitra-demo.onrender.com</span></div><div class="vp" style="height:${h}px">${im}</div></div>`; };
const STATUS = `<span>9:41</span><span style="display:flex;gap:6px;align-items:center"><svg width="18" height="12" viewBox="0 0 18 12" fill="#111"><rect x="0" y="8" width="3" height="4" rx="1"/><rect x="5" y="5.5" width="3" height="6.5" rx="1"/><rect x="10" y="3" width="3" height="9" rx="1"/><rect x="15" y="0" width="3" height="12" rx="1"/></svg><svg width="27" height="13" viewBox="0 0 27 13" fill="none"><rect x=".6" y=".6" width="22" height="11.8" rx="3.4" stroke="#111" opacity=".4"/><rect x="2" y="2" width="19" height="9" rx="2.2" fill="#111"/></svg></span>`;
const officer = (x, y, zoom) => `<div class="op" style="left:${x}px;top:${y}px;transform:scale(${zoom})"><div class="scr"><span class="isl"></span><div class="stb">${STATUS}</div><img src="${u("phone.png")}"><div class="sb"><div class="pl"><span style="font-weight:700">AA</span><span>pauti-mitra-demo.onrender.com</span><span>↻</span></div></div><i class="hm"></i></div></div>`;
const wa = (img, x, y, w) => `<img class="wa" src="${u(img)}" style="left:${x}px;top:${y}px;width:${w}px">`;

// ---------- scenes ----------
// L: seconds; weights split it across states; z: slow push-in per second; tr: transition into the next scene
const SC = [
  { id: "s1", L: 4.6, z: .004, tr: ["fadeblack", .8], w: [.25, .35, .4], st: [
    ``, `<div class="abs c" style="top:262px"><img class="logo" src="${LOGO}"></div>`,
    `<div class="abs c" style="top:226px"><img class="logo" src="${LOGO}"></div><div class="abs c" style="top:358px"><div class="h1" style="font-size:86px">Pauti Mitra</div><div class="lead" style="margin-top:6px;font-size:30px">ಪೌತಿ ಮಿತ್ರ</div></div>`] },
  { id: "s2", vo: "s2", z: .005, tr: ["fade", .6], w: [.34, .36, .3], st: (() => {
    const n = `<div class="abs c h1 ac" style="top:176px;font-size:178px;letter-spacing:-.04em">52.55 lakh</div>`;
    const l = `<div class="abs c lead" style="top:410px;font-size:36px;padding:0 150px">land holdings in Karnataka still stand in the names of dead farmers</div>`;
    return [n, n + l, n + l + `<div class="abs c small" style="top:610px">PTI, 23 July 2025 · Revenue Minister Krishna Byre Gowda</div>`]; })() },
  { id: "s3", vo: "s3", z: .004, tr: ["fadeblack", .8], w: [.2, .22, .24, .34], st: (() => {
    const a = `<div class="h1" style="position:absolute;left:120px;top:96px;font-size:112px">Can't sell.</div>`;
    const b = a + `<div class="h1" style="position:absolute;left:120px;top:224px;font-size:112px">Can't divide.</div>`;
    const c = b + `<div class="h1" style="position:absolute;left:120px;top:352px;font-size:112px">Can't borrow.</div>`;
    const d = `<div class="h1 dim" style="position:absolute;left:120px;top:96px;font-size:112px">Can't sell.</div><div class="h1 dim" style="position:absolute;left:120px;top:224px;font-size:112px">Can't divide.</div><div class="h1 dim" style="position:absolute;left:120px;top:352px;font-size:112px">Can't borrow.</div><div class="h2 ac" style="position:absolute;left:120px;top:520px">Something is often missing.</div>`;
    return [a, b, c, d]; })() },
  { id: "s4", vo: "s4", z: .010, tr: ["smoothleft", .7], w: [.22, .3, .48], st: (() => {
    const ph = `<div class="abs" style="inset:0;background:linear-gradient(180deg,rgba(7,16,13,.55),rgba(7,16,13,.86)),url('${HERO}') 50% 30%/cover"></div>`;
    const credit = `<div class="abs small" style="left:34px;bottom:22px;font-size:14px;color:#9aaba3">Photo: Vidhana Soudha, Bengaluru, via Pinterest</div>`;
    const lg = `<div class="abs c" style="top:150px"><img class="logo" src="${LOGO}"></div>`;
    const t = `<div class="abs c" style="top:278px"><div class="lead" style="font-size:30px;letter-spacing:.14em;text-transform:uppercase;color:#d3c6ff">Introducing</div><div class="h1" style="font-size:132px;margin-top:6px">Pauti Mitra</div></div>`;
    const g = `<div class="abs c lead" style="top:512px;font-size:40px;color:#f4f7f5;font-weight:600">Inherited land, in the right names. In Kannada.</div><div class="abs c" style="top:600px"><span class="pill y">Prototype</span>&nbsp;&nbsp;<span class="pill p">Tech4Bharat GAVS 2026</span></div>`;
    return [ph + credit + lg, ph + credit + lg + t, ph + credit + lg + t + g]; })() },
  { id: "s5", vo: "s5", z: .012, tr: ["smoothleft", .7], w: [.3, .3, .4], st: (() => {
    const w = win("heirs.png", { x: 580, y: 205, w: 640, h: 252, crop: [.19, .485, .81], rot: "perspective(1800px) rotateY(-8deg) rotateX(2deg)" });
    return [w, w + `<div class="abs h1" style="left:80px;top:196px;width:520px;font-size:92px">Every heir counted.</div>`,
      w + `<div class="abs h1" style="left:80px;top:196px;width:520px;font-size:92px">Every heir counted.</div><div class="abs lead" style="left:84px;top:470px;width:480px">Daughters included. Shares worked out by tested rules, not guessed by AI.</div>`]; })() },
  { id: "s6", vo: "s6", z: .012, tr: ["fade", .6], w: [.3, .3, .4], st: (() => {
    const w = win("heirs.png", { x: 60, y: 195, w: 640, h: 272, crop: [.19, .312, .81], rot: "perspective(1800px) rotateY(8deg) rotateX(2deg)" });
    return [w, w + `<div class="abs h1" style="left:750px;top:150px;width:470px;font-size:70px">Problems found before the visit.</div>`,
      w + `<div class="abs h1" style="left:750px;top:150px;width:470px;font-size:70px">Problems found before the visit.</div><div class="abs lead" style="left:754px;top:455px;width:430px">Court cases and pending sales are checked first.</div>`]; })() },
  { id: "s7", vo: "s7", z: .01, tr: ["smoothleft", .7], w: [.3, .35, .35], st: (() => {
    const ph = officer(560, 24, .86) + wa("wa9.png", 902, 22, 300);
    const t1 = `<div class="abs h1" style="left:70px;top:150px;width:470px;font-size:84px">Heard in Kannada.</div>`;
    const t2 = t1 + `<div class="abs lead" style="left:74px;top:420px;width:440px">On the officer's phone today. Next, on WhatsApp, with voice in and voice out.</div><div class="abs" style="left:880px;top:660px;width:340px;text-align:center"><span class="pill y" style="font-size:16px;padding:6px 14px">Preview · simulated</span></div>`;
    return [ph, ph + t1, ph + t2]; })() },
  { id: "s8", vo: "s8", z: .008, tr: ["fade", .6], w: [.2, .2, .2, .2, .2], st: [["consent.png", "Consent"], ["family.png", "Family"], ["land.png", "Land"], ["heirs.png", "Checks"], ["readback.png", "Read back"]].map(([f, label], i) =>
    win(f, { x: 270, y: 120, w: 740, h: 444, pos: "center top", rot: "perspective(2000px) rotateX(3deg)" }) +
    `<div class="abs" style="left:270px;top:44px"><span class="chip"><b>${i + 1}</b>${label}</span></div>` +
    `<div class="abs" style="left:270px;top:610px;display:flex;gap:10px">${[0, 1, 2, 3, 4].map(k => `<i style="display:block;width:${k === i ? 54 : 18}px;height:8px;border-radius:4px;background:${k <= i ? "#b9a4ff" : "rgba(255,255,255,.18)"}"></i>`).join("")}</div>`) },
  { id: "s9", vo: "s9", z: .012, tr: ["fadeblack", .8], w: [.45, .55], st: (() => {
    const pg = (f, x, y, rot, z) => `<img src="${u(f)}" style="position:absolute;left:${x}px;top:${y}px;width:330px;border-radius:6px;background:#fff;box-shadow:0 40px 80px -24px rgba(0,0,0,.85);transform:rotate(${rot}deg);z-index:${z}">`;
    const pages = pg("packpg-3.png", 520, 70, 9, 1) + pg("packpg-2.png", 400, 56, 2, 2) + pg("packpg-1.png", 290, 70, -7, 3);
    const t = `<div class="abs h1" style="left:760px;top:190px;width:460px;font-size:88px">One pack for the visit.</div><div class="abs lead" style="left:764px;top:470px;width:420px">Heirs, blockers, checklist, family tree, affidavit draft.</div>`;
    return [`<div style="position:absolute;left:-150px;top:0">${pages}</div>`, `<div style="position:absolute;left:-250px;top:0">${pages}</div>` + t]; })() },
  { id: "s10", vo: "s10", z: .005, tr: ["fade", .6], w: [.26, .3, .44], st: (() => {
    const a = `<div class="abs c" style="top:92px"><span class="pill p">Scenario · not a forecast</span></div><div class="abs c h1 ac" style="top:158px;font-size:150px;letter-spacing:-.04em">≥ ₹315 crore</div>`;
    const b = a + `<div class="abs c lead" style="top:372px;padding:0 140px;font-size:33px;color:#e5ece8">in stamp duty and registration, if just <b>1%</b> of the 52.55 lakh holdings are sold after clearing, at <b>₹10 lakh</b> each.</div>`;
    const c = b + `<div class="abs c small" style="top:560px;padding:0 120px">Assumptions: 1% sold, ₹10 lakh each, duty and fees about 6%. State receipts were about ₹22,353 crore in 2024-25 (CAG, provisional). A pilot would replace these assumptions.</div>`;
    return [a, b, c]; })() },
  { id: "s11", vo: "s11", z: .004, tr: ["fadeblack", .8], w: [.5, .5], st: (() => {
    const L = `<div class="col" style="left:100px;--dot:#7ddba1"><h3 class="gr">Built and tested</h3><ul class="list"><li>Officer app with consent and read-back gates</li><li>Heir rules, covered by tests</li><li>Live checks of Bhoomi and e-Chawadi</li><li>Papers pack and 23 vetted answers</li><li>Kannada speech in and out</li></ul></div>`;
    const R = `<div class="col" style="left:660px;--dot:#f3d36a"><h3 style="color:#f3d36a">Next</h3><ul class="list"><li>A pilot with real village officers</li><li>A lawyer's review of the heir rules</li><li>WhatsApp on a live number</li><li>A native speaker to review the Kannada</li></ul></div>`;
    return [L, L + R]; })() },
  { id: "s12", vo: "s12", L: 9.2, z: .006, tr: null, w: [.3, .3, .4], st: (() => {
    const lg = `<div class="abs c" style="top:120px"><img class="logo" src="${LOGO}"></div><div class="abs c h1" style="top:252px;font-size:104px">Pauti Mitra</div>`;
    const tg = lg + `<div class="abs c lead" style="top:392px;font-size:38px;color:#f4f7f5;font-weight:600">Inherited land, in the right names.</div>`;
    const end = tg + `<div class="abs c" style="top:470px"><span class="pill p" style="font-size:26px;padding:12px 28px">pauti-mitra-demo.onrender.com · tap Try the demo</span></div><div class="abs c small" style="top:566px">github.com/Pranav-error/pauti-mitra<br>Team qwerty · Tech4Bharat GAVS 2026 · prototype, made-up records only</div>`;
    return [lg, tg, end]; })() },
];

// ---------- timeline ----------
const HEAD = .5, TAIL = .9, STATE_OV = .4;
let t = 0; const clips = [], scenes = {}, voStarts = [];
SC.forEach((s, si) => {
  s.L = s.L ?? (HEAD + durs[s.vo] + TAIL);
  scenes[s.id] = t;
  if (s.vo) voStarts.push({ id: s.vo, at: t + HEAD });
  const sw = s.w.reduce((a, b) => a + b, 0);
  s.st.forEach((html, k) => {
    const share = s.L * s.w[k] / sw, last = k === s.st.length - 1;
    const ov = last ? (s.tr ? s.tr[1] : 0) : STATE_OV;
    clips.push({ scene: s.id, k, html, start: t, share, dur: share + ov, trans: last ? (s.tr ? s.tr[0] : null) : "fade", ov, z: s.z, sceneStart: scenes[s.id] });
    t += share;
  });
});
const TOTAL = t;
writeFileSync(join(WORK, "timeline.json"), JSON.stringify({ total: TOTAL, scenes, vo: voStarts }, null, 1));
console.log(`scenes=${SC.length} clips=${clips.length} total=${TOTAL.toFixed(1)}s`);

// ---------- render the frames ----------
const CDP = 9343;
const chrome = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", ["--headless=new", `--remote-debugging-port=${CDP}`, "--disable-gpu", "--allow-file-access-from-files", "--hide-scrollbars", `--user-data-dir=${WORK}/chrome`, "about:blank"], { stdio: "ignore" });
process.on("exit", () => { try { chrome.kill(); } catch {} });
let tabs; for (let i = 0; i < 40; i++) { try { tabs = await (await fetch(`http://127.0.0.1:${CDP}/json`)).json(); break; } catch { await sleep(250); } }
const ws = new WebSocket(tabs.find(x => x.type === "page").webSocketDebuggerUrl); await new Promise(r => (ws.onopen = r));
let mid = 0; const pend = {};
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend[m.id]) pend[m.id](m); };
const cdp = (method, params = {}) => new Promise(r => { pend[++mid] = r; ws.send(JSON.stringify({ id: mid, method, params })); });
await cdp("Page.enable"); await cdp("Emulation.setDeviceMetricsOverride", { width: 1280, height: 720, deviceScaleFactor: 2, mobile: false });
for (const c of clips) {
  const f = join(FR, `${c.scene}_${c.k}.html`);
  writeFileSync(f, page(c.html));
  await cdp("Page.navigate", { url: "file://" + f }); await sleep(450);
  const r = await cdp("Page.captureScreenshot", { format: "png" });
  c.png = join(FR, `${c.scene}_${c.k}.png`); writeFileSync(c.png, Buffer.from(r.result.data, "base64"));
}
chrome.kill();
if (STILLS_ONLY) { console.log("stills only"); process.exit(0); }

// ---------- music ----------
execFileSync(join(WORK, "vvenv/bin/python"), [join(HERE, "music.py"), join(WORK, "timeline.json"), join(WORK, "music.wav")], { stdio: "inherit" });

// ---------- assemble ----------
const FFM = "/opt/homebrew/bin/ffmpeg";
const args = ["-y", "-loglevel", "error"];
clips.forEach(c => args.push("-loop", "1", "-framerate", "30", "-t", c.dur.toFixed(3), "-i", c.png));
const nv = clips.length;
voStarts.forEach(v => args.push("-i", join(VO, v.id + ".mp3")));
args.push("-i", join(WORK, "music.wav"));
let fc = clips.map((c, i) => `[${i}:v]zoompan=z='1+${c.z}*(${(c.start - c.sceneStart).toFixed(3)}+on/30)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1920x1080:fps=30,format=yuv420p,setsar=1[v${i}]`).join(";\n");
let prev = "v0", total = clips[0].dur;
for (let i = 1; i < nv; i++) {
  const p = clips[i - 1]; const off = (total - p.ov).toFixed(3);
  fc += `;\n[${prev}][v${i}]xfade=transition=${p.trans}:duration=${p.ov}:offset=${off}[x${i}]`;
  total = total - p.ov + clips[i].dur; prev = `x${i}`;
}
fc += `;\n[${prev}]fade=t=out:st=${(TOTAL - 1.4).toFixed(2)}:d=1.4[vout]`;
// audio: narration at its start times, music ducked under it
voStarts.forEach((v, i) => { fc += `;\n[${nv + i}:a]aresample=44100,adelay=${Math.round(v.at * 1000)}|${Math.round(v.at * 1000)},volume=1.15[a${i}]`; });
fc += `;\n${voStarts.map((_, i) => `[a${i}]`).join("")}amix=inputs=${voStarts.length}:normalize=0[vo]`;
fc += `;\n[vo]pan=stereo|c0=c0|c1=c0,asplit=2[vo1][vo2];\n[${nv + voStarts.length}:a]aresample=44100,volume=0.9[mu]`;
fc += `;\n[mu][vo1]sidechaincompress=threshold=0.02:ratio=9:attack=30:release=700:makeup=1[duck]`;
fc += `;\n[duck][vo2]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aformat=sample_rates=48000:channel_layouts=stereo,afade=t=out:st=${(TOTAL - 2).toFixed(2)}:d=2[aout]`;
writeFileSync(join(WORK, "filter.txt"), fc);
const out = join(WORK, "pauti-mitra-launch.mp4");
args.push("-/filter_complex", join(WORK, "filter.txt"), "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-crf", "21", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", TOTAL.toFixed(2), out);
console.log("encoding ...");
execFileSync(FFM, args, { stdio: "inherit" });
console.log("done", out);
process.exit(0);
