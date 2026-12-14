// Launch film, v2: every frame is rendered by Chrome from an animation timeline (smooth sub-pixel camera, eased reveals timed to the
// narration, real transitions), so nothing is stepped or rounded the way ffmpeg's zoompan was. Then music + sound design + mix.
// usage: node demo-video/launch/motion.mjs WORK_DIR [--test]   (--test renders a few frames only)
import { spawn, execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync, readFileSync, rmSync } from "node:fs";
import { join, resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(HERE, "../..");
const WORK = resolve(process.argv[2]);
const TEST = process.argv.includes("--test"), ASM = process.argv.includes("--assemble-only");   // --assemble-only: keep the frames and music, redo the audio mix and the encode
const SHOTS = join(WORK, "shots"), VO = join(WORK, "vo"), FR = join(WORK, "mframes");
if (!ASM) rmSync(FR, { recursive: true, force: true }); mkdirSync(FR, { recursive: true });
const durs = JSON.parse(readFileSync(join(VO, "durations.json"), "utf8"));
const VOTXT = JSON.parse(readFileSync(join(HERE, "vo.json"), "utf8"));
const u = f => "file://" + join(SHOTS, f);
const LOGO = "file://" + join(REPO, "server/static/img/logo.svg");
const HERO = "file://" + join(REPO, "server/static/img/hero.jpg");
const sleep = ms => new Promise(r => setTimeout(r, ms));
const FPS = 30, HEAD = .5, TAIL = .9, MUSIC_DB = process.env.MUSIC_DB || "-13";

// ---------- design system ----------
const CSS = `*{box-sizing:border-box;margin:0}
html,body{width:1280px;height:720px;overflow:hidden;background:#000}
#stage{position:absolute;inset:0;overflow:hidden;background:#07100d;color:#f4f7f5;font-family:-apple-system,"SF Pro Display","Helvetica Neue",Arial,"Noto Sans Kannada","Kannada Sangam MN",sans-serif}
.sc{position:absolute;inset:0;overflow:hidden;display:none}
.bg{position:absolute;inset:-70px;background:radial-gradient(900px 620px at 84% 6%,rgba(124,58,237,.34),transparent 62%),radial-gradient(820px 640px at 6% 104%,rgba(28,122,74,.30),transparent 62%),linear-gradient(162deg,#0c1713,#111c18 55%,#090e0c)}
.cam{position:absolute;inset:0;transform-origin:50% 50%;will-change:transform}
.el{position:absolute;inset:0;pointer-events:none;opacity:0}
.abs{position:absolute}.c{left:0;right:0;text-align:center}
.h1{font-size:96px;font-weight:800;letter-spacing:calc(-.03em + var(--tk,0em));line-height:1.02}.h2{font-size:66px;font-weight:800;letter-spacing:-.025em;line-height:1.06}
.lead{font-size:29px;line-height:1.45;color:#b9c5be;font-weight:450}.small{font-size:19px;color:#8fa098;line-height:1.5}
.ac{color:#b9a4ff}.gr{color:#7ddba1}
.pill{display:inline-block;padding:9px 20px;border-radius:999px;font-size:20px;font-weight:650}
.pill.y{background:#f3d36a;color:#4a3a05}.pill.p{background:rgba(185,164,255,.16);color:#d3c6ff;border:1px solid rgba(185,164,255,.4)}
.logo{width:110px;height:110px;border-radius:26px;box-shadow:0 18px 50px -12px rgba(31,95,139,.7)}
.glow{position:absolute;width:520px;height:520px;border-radius:50%;background:radial-gradient(closest-side,rgba(124,58,237,.38),transparent);filter:blur(10px)}
.win{position:absolute;border-radius:14px;overflow:hidden;background:#fff;box-shadow:0 50px 100px -34px rgba(0,0,0,.8),0 0 0 1px rgba(255,255,255,.1)}
.win .tb{height:38px;background:#e8e9ea;display:flex;align-items:center;gap:8px;padding:0 14px}.win .tb i{display:block;width:12px;height:12px;border-radius:50%}
.win .url{margin:0 auto;display:flex;align-items:center;gap:7px;background:#fff;border-radius:8px;height:24px;padding:0 14px;font-size:13px;color:#4b5563;min-width:300px;justify-content:center}
.win .vp{overflow:hidden}.win .vp img{display:block}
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
.col h3{font-size:38px;margin-bottom:12px;letter-spacing:-.02em}
#fade{position:absolute;inset:0;background:#000;opacity:1;pointer-events:none;z-index:50}`;
const LOCK = `<svg width="12" height="14" viewBox="0 0 12 14" fill="none" stroke="#6b7280" stroke-width="1.6"><rect x="1.5" y="6" width="9" height="6.5" rx="1.5"/><path d="M3.5 6V4a2.5 2.5 0 0 1 5 0v2"/></svg>`;
const win = (img, { x, y, w, h, rot = "", crop = null }) => {
  let im = `<img src="${u(img)}" style="width:100%;height:100%;object-fit:cover;object-position:center top">`;
  if (crop) { const sc = 1 / (crop[2] - crop[0]), iw = w * sc, ih = iw * 9 / 16; im = `<img src="${u(img)}" style="width:${iw}px;height:${ih}px;max-width:none;margin-left:${-crop[0] * iw}px;margin-top:${-crop[1] * ih}px">`; }
  return `<div class="win" style="left:${x}px;top:${y}px;width:${w}px;${rot ? `transform:${rot};` : ""}"><div class="tb"><i style="background:#ff5f57"></i><i style="background:#febc2e"></i><i style="background:#28c840"></i><span class="url">${LOCK}pauti-mitra-demo.onrender.com</span></div><div class="vp" style="height:${h}px">${im}</div></div>`; };
const STATUS = `<span>9:41</span><span style="display:flex;gap:6px;align-items:center"><svg width="18" height="12" viewBox="0 0 18 12" fill="#111"><rect x="0" y="8" width="3" height="4" rx="1"/><rect x="5" y="5.5" width="3" height="6.5" rx="1"/><rect x="10" y="3" width="3" height="9" rx="1"/><rect x="15" y="0" width="3" height="12" rx="1"/></svg><svg width="27" height="13" viewBox="0 0 27 13" fill="none"><rect x=".6" y=".6" width="22" height="11.8" rx="3.4" stroke="#111" opacity=".4"/><rect x="2" y="2" width="19" height="9" rx="2.2" fill="#111"/></svg></span>`;
const officer = (x, y, zoom) => `<div class="op" style="left:${x}px;top:${y}px;transform:scale(${zoom})"><div class="scr"><span class="isl"></span><div class="stb">${STATUS}</div><img src="${u("phone.png")}"><div class="sb"><div class="pl"><span style="font-weight:700">AA</span><span>pauti-mitra-demo.onrender.com</span><span>↻</span></div></div><i class="hm"></i></div></div>`;
const wa = (img, x, y, w) => `<img class="wa" src="${u(img)}" style="left:${x}px;top:${y}px;width:${w}px">`;

// when (seconds into the scene) a phrase of the narration begins, estimated from its position in the text
const T = (key, phrase) => { const t = VOTXT[key].toLowerCase(), i = t.indexOf(phrase.toLowerCase()); if (i < 0) throw new Error(`phrase not in ${key}: ${phrase}`); return Math.max(.25, HEAD + durs[key] * (i / t.length) * .97 - .1); };

// ---------- scenes: elements with their own reveal times ----------
// el: {h, at, k: up|pop|fade|inr|inl|track, o: transform-origin, d: seconds, out: fade-out time, dimAt, sfx}
const SC = [
  { id: "s1", L: 5.6, z: .006, tr: ["fadeblack", .9], els: [
    { h: `<div class="glow" style="left:380px;top:100px"></div>`, at: .8, k: "fade", d: 1.8, sfx: false },
    { h: `<div class="abs c" style="top:240px"><img class="logo" src="${LOGO}"></div>`, at: 1.0, k: "pop", o: "50% 38%", d: .9 },
    { h: `<div class="abs c" style="top:372px"><div class="h1" style="font-size:86px">Pauti Mitra</div></div>`, at: 2.3, k: "track", d: 1.3 },
    { h: `<div class="abs c lead" style="top:476px;font-size:30px">ಪೌತಿ ಮಿತ್ರ</div>`, at: 3.1, k: "fade", d: .9, sfx: false }] },
  { id: "s2", vo: "s2", z: .006, tr: ["fade", .7], els: [
    { h: `<div class="abs c h1 ac" style="top:170px;font-size:184px;letter-spacing:-.04em">52.55 lakh</div>`, at: .35, k: "pop", o: "50% 30%", d: 1 },
    { h: `<div class="abs c lead" style="top:410px;font-size:36px;padding:0 150px">land holdings in Karnataka still stand in the names of dead farmers</div>`, at: T("s2", "land records still carry"), k: "up", d: .8 },
    { h: `<div class="abs c small" style="top:610px">PTI, 23 July 2025 · Revenue Minister Krishna Byre Gowda</div>`, at: T("s2", "of someone who has passed") , k: "fade", d: .8, sfx: false }] },
  { id: "s3", vo: "s3", z: .005, tr: ["fadeblack", .9], els: [
    { h: `<div class="h1" style="position:absolute;left:120px;top:96px;font-size:112px">Can't sell.</div>`, at: T("s3", "can't sell"), k: "up", d: .7, dimAt: T("s3", "something is often") },
    { h: `<div class="h1" style="position:absolute;left:120px;top:224px;font-size:112px">Can't divide.</div>`, at: T("s3", "can't divide"), k: "up", d: .7, dimAt: T("s3", "something is often") },
    { h: `<div class="h1" style="position:absolute;left:120px;top:352px;font-size:112px">Can't borrow.</div>`, at: T("s3", "can't borrow"), k: "up", d: .7, dimAt: T("s3", "something is often") },
    { h: `<div class="h2 ac" style="position:absolute;left:120px;top:520px">Something is often missing.</div>`, at: T("s3", "something is often"), k: "up", d: .8 }] },
  { id: "s4", vo: "s4", z: .012, dx: -3, tr: ["slide", .8], els: [
    { h: `<div class="abs" style="inset:-40px;background:linear-gradient(180deg,rgba(7,16,13,.5),rgba(7,16,13,.88)),url('${HERO}') 50% 30%/cover"></div><div class="abs small" style="left:34px;bottom:22px;font-size:14px;color:#9aaba3">Photo: Vidhana Soudha, Bengaluru, via Pinterest</div>`, at: 0, k: "fade", d: 1.4, sfx: false },
    { h: `<div class="abs c" style="top:150px"><img class="logo" src="${LOGO}"></div>`, at: .5, k: "pop", o: "50% 30%", d: .8 },
    { h: `<div class="abs c" style="top:288px"><div class="lead" style="font-size:30px;letter-spacing:.14em;text-transform:uppercase;color:#d3c6ff">Introducing</div></div>`, at: T("s4", "introducing") , k: "up", d: .7 },
    { h: `<div class="abs c" style="top:326px"><div class="h1" style="font-size:132px">Pauti Mitra</div></div>`, at: T("s4", "pauti mitra") + .15, k: "pop", o: "50% 45%", d: .9 },
    { h: `<div class="abs c lead" style="top:512px;font-size:40px;color:#f4f7f5;font-weight:600">Inherited land, in the right names. In Kannada.</div>`, at: T("s4", "inherited land"), k: "up", d: .8 },
    { h: `<div class="abs c" style="top:600px"><span class="pill y">Prototype</span>&nbsp;&nbsp;<span class="pill p">Tech4Bharat GAVS 2026</span></div>`, at: T("s4", "in kannada"), k: "fade", d: .8, sfx: false }] },
  { id: "s5", vo: "s5", z: .01, dx: -4, tr: ["slide", .8], els: [
    { h: win("heirs.png", { x: 580, y: 205, w: 640, h: 252, crop: [.19, .485, .81], rot: "perspective(1800px) rotateY(-8deg) rotateX(2deg)" }), at: .3, k: "inr", d: 1 },
    { h: `<div class="abs h1" style="left:80px;top:196px;width:520px;font-size:92px">Every heir counted.</div>`, at: T("s5", "every heir"), k: "up", d: .8 },
    { h: `<div class="abs lead" style="left:84px;top:470px;width:480px">Daughters included. Shares worked out by tested rules, not guessed by AI.</div>`, at: T("s5", "daughters included"), k: "up", d: .8 }] },
  { id: "s6", vo: "s6", z: .01, dx: 4, tr: ["fade", .7], els: [
    { h: win("heirs.png", { x: 60, y: 195, w: 640, h: 272, crop: [.19, .312, .81], rot: "perspective(1800px) rotateY(8deg) rotateX(2deg)" }), at: .3, k: "inl", d: 1 },
    { h: `<div class="abs h1" style="left:750px;top:150px;width:470px;font-size:70px">Problems found before the visit.</div>`, at: T("s6", "every problem"), k: "up", d: .8 },
    { h: `<div class="abs lead" style="left:754px;top:455px;width:430px">Court cases and pending sales are checked first.</div>`, at: T("s6", "court cases"), k: "up", d: .8 }] },
  { id: "s7", vo: "s7", z: .008, tr: ["slide", .8], els: [
    { h: officer(560, 24, .86), at: .4, k: "up", d: 1 },
    { h: wa("wa9.png", 902, 22, 300), at: .8, k: "up", d: 1 },
    { h: `<div class="abs h1" style="left:70px;top:150px;width:470px;font-size:84px">Heard in Kannada.</div>`, at: T("s7", "every family"), k: "up", d: .8 },
    { h: `<div class="abs lead" style="left:74px;top:420px;width:440px">On the officer's phone today. Next, on WhatsApp, with voice in and voice out.</div>`, at: T("s7", "on the officer"), k: "up", d: .8 },
    { h: `<div class="abs" style="left:880px;top:664px;width:340px;text-align:center"><span class="pill y" style="font-size:16px;padding:6px 14px">Preview · simulated</span></div>`, at: T("s7", "and next"), k: "fade", d: .7 }] },
  { id: "s8", vo: "s8", z: .006, tr: ["fade", .7], els: (() => {
    const steps = [["consent.png", "Consent", "from consent"], ["family.png", "Family", "to the family"], ["land.png", "Land", "to the land"], ["heirs.png", "Checks", "to the checks"], ["readback.png", "Read back", "to a read-back"]];
    return steps.map(([f, label, ph], i) => ({
      h: win(f, { x: 270, y: 120, w: 740, h: 444, rot: "perspective(2000px) rotateX(3deg)" }) + `<div class="abs" style="left:270px;top:44px"><span class="chip"><b>${i + 1}</b>${label}</span></div>` +
        `<div class="abs" style="left:270px;top:610px;display:flex;gap:10px">${[0, 1, 2, 3, 4].map(k => `<i style="display:block;width:${k === i ? 54 : 18}px;height:8px;border-radius:4px;background:${k <= i ? "#b9a4ff" : "rgba(255,255,255,.18)"}"></i>`).join("")}</div>`,
      at: i === 0 ? .35 : T("s8", ph), k: i === 0 ? "up" : "fade", d: .45, out: i === 4 ? undefined : T("s8", steps[i + 1][2]) + .25 })); })() },
  { id: "s9", vo: "s9", z: .01, tr: ["fade", .7], els: (() => {
    const pg = (f, x, y, rot) => `<img src="${u(f)}" style="position:absolute;left:${x}px;top:${y}px;width:330px;border-radius:6px;background:#fff;box-shadow:0 40px 80px -24px rgba(0,0,0,.85);transform:rotate(${rot}deg)">`;
    return [
      { h: `<div style="position:absolute;left:-150px;top:0">${pg("packpg-3.png", 520, 70, 9)}</div>`, at: .35, k: "up", d: 1 },
      { h: `<div style="position:absolute;left:-150px;top:0">${pg("packpg-2.png", 400, 56, 2)}</div>`, at: .55, k: "up", d: 1 },
      { h: `<div style="position:absolute;left:-150px;top:0">${pg("packpg-1.png", 290, 70, -7)}</div>`, at: .75, k: "up", d: 1 },
      { h: `<div class="abs h1" style="left:760px;top:190px;width:460px;font-size:88px">One pack for the visit.</div>`, at: T("s9", "one pack"), k: "up", d: .8 },
      { h: `<div class="abs lead" style="left:764px;top:470px;width:420px">Heirs, blockers, checklist, family tree, affidavit draft.</div>`, at: T("s9", "the heirs"), k: "up", d: .8 }]; })() },
  { id: "a1", vo: "a1", z: .008, tr: ["slide", .8], els: [
    { h: `<div class="abs h1" style="left:80px;top:150px;width:540px;font-size:80px">Fixed answers.<br>Not AI-written.</div>`, at: T("a1", "families can ask"), k: "up", d: .8 },
    { h: win("answer.png", { x: 700, y: 120, w: 500, h: 430, crop: [.525, .12, .885], rot: "perspective(1800px) rotateY(-7deg) rotateX(2deg)" }), at: .4, k: "inr", d: 1 },
    { h: `<div class="abs" style="left:80px;top:392px"><span class="pill p" style="font-size:26px;padding:10px 24px">Tap</span></div>`, at: T("a1", "by tap"), k: "pop", o: "20% 50%", d: .6 },
    { h: `<div class="abs" style="left:190px;top:392px"><span class="pill p" style="font-size:26px;padding:10px 24px">Type</span></div>`, at: T("a1", "by typing"), k: "pop", o: "30% 50%", d: .6 },
    { h: `<div class="abs" style="left:318px;top:392px"><span class="pill p" style="font-size:26px;padding:10px 24px">Speak</span></div>`, at: T("a1", "or by voice"), k: "pop", o: "40% 50%", d: .6 },
    { h: `<div class="abs lead" style="left:84px;top:480px;width:520px;font-size:27px">An AI only picks which of <b style="color:#f4f7f5">23 fixed answers</b> fits. The family gets our own words, in Kannada and English.</div>`, at: T("a1", "an a i only"), k: "up", d: .8 }] },
  { id: "a2", vo: "a2", z: .008, tr: ["fadeblack", .9], els: [
    { h: `<div class="abs h1" style="left:80px;top:70px;font-size:84px">Private by design.</div>`, at: .4, k: "up", d: .8 },
    { h: win("consent.png", { x: 730, y: 150, w: 470, h: 430, crop: [.2, .1, .8], rot: "perspective(1800px) rotateY(-7deg) rotateX(2deg)" }), at: .9, k: "inr", d: 1 },
    ...[["Nothing saved until the family agrees", "nothing is saved", 200], ["Delete everything, any time. Automatic after 90 days.", "delete everything", 290], ["Never asks for Aadhaar numbers or OTPs", "never asks", 380], ["Every action recorded, without names", "every action", 470]].map(([txt, ph, y]) => (
      { h: `<div class="abs" style="left:80px;top:${y}px;width:620px;display:flex;gap:18px;align-items:center"><span style="flex:none;width:44px;height:44px;border-radius:50%;background:rgba(125,219,161,.16);border:2px solid #7ddba1;display:grid;place-items:center"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#7ddba1" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7"/></svg></span><span style="font-size:31px;line-height:1.25;font-weight:600">${txt}</span></div>`, at: T("a2", ph), k: "up", d: .7 }))] },
  { id: "s10", vo: "s10", z: .004, tr: ["fade", .7], els: [
    { h: `<div class="abs h2" style="left:120px;top:150px;font-size:70px">Land that can be sold.</div>`, at: T("s10", "land that can be sold"), k: "up", d: .8, out: T("s10", "our scenario") - .1 },
    { h: `<div class="abs h2 ac" style="left:120px;top:290px;font-size:70px">Scheme money that reaches<br>the right families.</div>`, at: T("s10", "scheme money"), k: "up", d: .8, out: T("s10", "our scenario") - .1 },
    { h: `<div class="abs c" style="top:92px"><span class="pill p">Scenario · not a forecast</span></div>`, at: T("s10", "our scenario"), k: "up", d: .7 },
    { h: `<div class="abs c h1 ac" style="top:158px;font-size:150px;letter-spacing:-.04em">≥ ₹315 crore</div>`, at: T("s10", "our scenario") + .9, k: "pop", o: "50% 30%", d: .9 },
    { h: `<div class="abs c lead" style="top:372px;padding:0 140px;font-size:33px;color:#e5ece8">in stamp duty and registration, if just <b>1%</b> of the 52.55 lakh holdings are sold after clearing, at <b>₹10 lakh</b> each.</div>`, at: T("s10", "if just one percent"), k: "up", d: .8 },
    { h: `<div class="abs c small" style="top:560px;padding:0 120px">Assumptions: 1% sold, ₹10 lakh each, duty and fees about 6%. State receipts were about ₹22,353 crore in 2024-25 (CAG, provisional). A pilot would replace these assumptions.</div>`, at: T("s10", "a scenario, built"), k: "fade", d: .9, sfx: false }] },
  { id: "a3", vo: "a3", z: .004, tr: ["fadeblack", .9], els: [
    { h: `<div class="col" style="left:70px;top:104px;width:540px;height:500px"><h3 class="ac">Who pays</h3></div>`, at: T("a3", "free for families") - .2, k: "up", d: .8 },
    { h: `<div class="abs" style="left:108px;top:196px;width:470px"><div class="h2 gr" style="font-size:54px">Free</div><div class="lead" style="font-size:26px">for families</div></div>`, at: T("a3", "free for families"), k: "up", d: .7 },
    { h: `<div class="abs" style="left:108px;top:318px;width:470px"><div style="font-size:30px;font-weight:700">Banks, NBFCs, co-ops</div><div class="lead" style="font-size:24px">pay per land report</div></div>`, at: T("a3", "banks and service"), k: "up", d: .7 },
    { h: `<div class="abs" style="left:108px;top:430px;width:470px"><div style="font-size:30px;font-weight:700">Service centres</div><div class="lead" style="font-size:24px">pay per application · prices not set yet</div></div>`, at: T("a3", "per application"), k: "up", d: .7 },
    { h: `<div class="col" style="left:660px;top:104px;width:560px;height:500px"><h3 class="gr">What we measured</h3></div>`, at: T("a3", "what we measured"), k: "up", d: .8 },
    { h: `<div class="abs" style="left:700px;top:196px;width:490px"><div class="h2 ac" style="font-size:62px">82.5%</div><div class="lead" style="font-size:23px">of RTC records found from a clean image (40 real RTCs)</div></div>`, at: T("a3", "eighty-two"), k: "pop", o: "10% 50%", d: .8 },
    { h: `<div class="abs" style="left:700px;top:330px;width:490px"><div class="h2 ac" style="font-size:62px">96%</div><div class="lead" style="font-size:23px">speech accuracy on phone-quality audio</div></div>`, at: T("a3", "ninety-six"), k: "pop", o: "10% 50%", d: .8 },
    { h: `<div class="abs" style="left:700px;top:464px;width:490px"><div class="h2 ac" style="font-size:62px">₹3 to 8.5</div><div class="lead" style="font-size:23px">for a full WhatsApp voice case</div></div>`, at: T("a3", "and three to eight"), k: "pop", o: "10% 50%", d: .8 },
    { h: `<div class="abs c small" style="top:640px">Simulated audio and photos, not yet real villages.</div>`, at: T("a3", "on simulated"), k: "fade", d: .8, sfx: false }] },
  { id: "s11", vo: "s11", z: .004, tr: ["fadeblack", .9], els: [
    { h: `<div class="col" style="left:100px;--dot:#7ddba1"><h3 class="gr">Built and tested</h3><ul class="list"><li>Officer app with consent and read-back gates</li><li>Heir rules, covered by tests</li><li>Live checks of Bhoomi and e-Chawadi</li><li>Papers pack and 23 vetted answers</li><li>Kannada speech in and out</li></ul></div>`, at: .5, k: "up", d: .9 },
    { h: `<div class="col" style="left:660px;--dot:#f3d36a"><h3 style="color:#f3d36a">Next</h3><ul class="list"><li>A pilot with real village officers</li><li>A lawyer's review of the heir rules</li><li>WhatsApp on a live number</li><li>A native speaker to review the Kannada</li></ul></div>`, at: T("s11", "next:"), k: "up", d: .9 }] },
  { id: "s12", vo: "s12", L: 9.6, z: .006, tr: null, els: [
    { h: `<div class="glow" style="left:380px;top:20px"></div>`, at: .2, k: "fade", d: 2, sfx: false },
    { h: `<div class="abs c" style="top:120px"><img class="logo" src="${LOGO}"></div>`, at: .3, k: "pop", o: "50% 30%", d: .9 },
    { h: `<div class="abs c h1" style="top:252px;font-size:104px">Pauti Mitra</div>`, at: .7, k: "track", d: 1.2 },
    { h: `<div class="abs c lead" style="top:392px;font-size:38px;color:#f4f7f5;font-weight:600">Inherited land, in the right names.</div>`, at: T("s12", "inherited land"), k: "up", d: .8 },
    { h: `<div class="abs c" style="top:470px"><span class="pill p" style="font-size:26px;padding:12px 28px">pauti-mitra-demo.onrender.com · tap Try the demo</span></div>`, at: 3.4, k: "up", d: .8 },
    { h: `<div class="abs c small" style="top:566px">github.com/Pranav-error/pauti-mitra<br>Team qwerty · Tech4Bharat GAVS 2026 · prototype, made-up records only</div>`, at: 4.2, k: "fade", d: 1, sfx: false }] },
];

// ---------- timeline ----------
let t0 = 0; const sfx = [], scenes = {}, voStarts = [];
SC.forEach((s, i) => {
  s.L = s.L ?? (HEAD + durs[s.vo] + TAIL); s.start = t0; s.end = t0 + s.L; scenes[s.id] = s.start;
  if (s.vo) voStarts.push({ id: s.vo, at: s.start + HEAD });
  s.dx = s.dx ?? 0; s.dy = s.dy ?? 0; t0 += s.L;
});
SC.forEach((s, i) => { s.trOut = s.tr ? { type: s.tr[0], ov: s.tr[1] } : null; s.trIn = i > 0 ? SC[i - 1].trOut : null; });
const TOTAL = t0;
SC.forEach(s => s.els.forEach(e => { if (e.sfx !== false) sfx.push({ t: +(s.start + e.at).toFixed(2), type: e.k === "pop" || e.k === "track" ? "pop" : "tick" }); }));
SC.forEach(s => { if (s.trOut) sfx.push({ t: +s.end.toFixed(2), type: "whoosh", ov: s.trOut.ov }); });
const s4 = SC.find(s => s.id === "s4"), s12 = SC.find(s => s.id === "s12");
sfx.push({ t: +(s4.start + s4.els[3].at).toFixed(2), type: "impact" }, { t: +(s12.start + .3).toFixed(2), type: "impact2" });
writeFileSync(join(WORK, "timeline.json"), JSON.stringify({ total: TOTAL, scenes, vo: voStarts, sfx }, null, 1));
console.log(`scenes=${SC.length} total=${TOTAL.toFixed(1)}s frames=${Math.round(TOTAL * FPS)} sfx=${sfx.length}`);

// ---------- the page ----------
const DATA = { total: TOTAL, scenes: SC.map(s => ({ id: s.id, start: s.start, end: s.end, z: s.z, dx: s.dx, dy: s.dy, trIn: s.trIn, trOut: s.trOut, els: s.els.map(e => ({ at: e.at, k: e.k, o: e.o || "50% 50%", d: e.d || .7, out: e.out, dimAt: e.dimAt })) })) };
const FRAME_JS = `
const D=%DATA%; const cl=x=>Math.min(1,Math.max(0,x)); const ease=x=>1-Math.pow(1-cl(x),3); const eio=x=>{x=cl(x);return x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2};
window.frame=function(t){
  for(const s of D.scenes){
    const sec=document.getElementById('sc_'+s.id);
    let a=1,tx=0;
    if(s.trIn){const p=cl((t-(s.start-s.trIn.ov/2))/s.trIn.ov); if(s.trIn.type==='fadeblack')a*=p<=.5?0:ease((p-.5)*2); else a*=ease(p); if(s.trIn.type==='slide')tx+=(1-ease(p))*70;}
    if(s.trOut){const p=cl((t-(s.end-s.trOut.ov/2))/s.trOut.ov); if(s.trOut.type==='fadeblack')a*=p>=.5?0:1-ease(p*2); else a*=1-ease(p); if(s.trOut.type==='slide')tx-=ease(p)*70;}
    if(a<=.002){sec.style.display='none';continue;} sec.style.display='block'; sec.style.opacity=a;
    const lt=t-s.start; sec.querySelector('.bg').style.transform='translate('+(-lt*4)+'px,'+(lt*2)+'px)';
    sec.querySelector('.cam').style.transform='translate('+(tx+s.dx*lt)+'px,'+(s.dy*lt)+'px) scale('+(1+s.z*Math.max(lt,0))+')';
    s.els.forEach((e,i)=>{
      const el=document.getElementById('el_'+s.id+'_'+i); let p=(t-(s.start+e.at))/e.d; let op=0,tr='',tk=null;
      if(p>0){const q=ease(p); op=q;
        if(e.k==='up')tr='translateY('+((1-q)*28)+'px)'; else if(e.k==='pop'){op=ease(p*1.4);tr='scale('+(.9+.1*q)+')';} else if(e.k==='inr')tr='translateX('+((1-q)*90)+'px)'; else if(e.k==='inl')tr='translateX('+(-(1-q)*90)+'px)'; else if(e.k==='track')tk=.32*(1-eio(p));
        if(e.out!==undefined){op*=1-ease((t-(s.start+e.out))/.35);}
        if(e.dimAt!==undefined){op*=1-.68*ease((t-(s.start+e.dimAt))/.5);}}
      el.style.opacity=op; el.style.transform=tr; el.style.transformOrigin=e.o; el.style.setProperty('--tk',tk===null?'0em':tk+'em');
    });
  }
  const f=document.getElementById('fade'); f.style.opacity=Math.max(1-cl(t/.9), cl((t-(D.total-1.6))/1.6));
};`;
const html = `<!doctype html><meta charset="utf-8"><style>${CSS}</style><body><div id="stage">${SC.map(s => `<section class="sc" id="sc_${s.id}"><div class="bg"></div><div class="cam">${s.els.map((e, i) => `<div class="el" id="el_${s.id}_${i}">${e.h}</div>`).join("")}</div></section>`).join("")}<div id="fade"></div></div><script>${FRAME_JS.replace("%DATA%", JSON.stringify(DATA))}</script>`;
writeFileSync(join(WORK, "stage.html"), html);

// ---------- render ----------
if (ASM) { await assemble(); process.exit(0); }
const CDP = 9344;
const chrome = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", ["--headless=new", `--remote-debugging-port=${CDP}`, "--disable-gpu", "--allow-file-access-from-files", "--hide-scrollbars", `--user-data-dir=${WORK}/chrome2`, "about:blank"], { stdio: "ignore" });
process.on("exit", () => { try { chrome.kill(); } catch {} });
let tabs; for (let i = 0; i < 40; i++) { try { tabs = await (await fetch(`http://127.0.0.1:${CDP}/json`)).json(); break; } catch { await sleep(250); } }
const ws = new WebSocket(tabs.find(x => x.type === "page").webSocketDebuggerUrl); await new Promise(r => (ws.onopen = r));
let mid = 0; const pend = {};
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend[m.id]) pend[m.id](m); };
const cdp = (method, params = {}) => new Promise(r => { pend[++mid] = r; ws.send(JSON.stringify({ id: mid, method, params })); });
await cdp("Page.enable"); await cdp("Emulation.setDeviceMetricsOverride", { width: 1280, height: 720, deviceScaleFactor: 1.5, mobile: false });
await cdp("Page.navigate", { url: "file://" + join(WORK, "stage.html") }); await sleep(2500);
const N = Math.round(TOTAL * FPS); const tStart = Date.now();
const frames = process.env.FRAMES ? process.env.FRAMES.split(",").map(Number) : TEST ? [0, 40, 100, 130, 190, 300, 420, 560, 640, 700, 760, 900, 1100, 1400, 1700, 2000, 2300, 2500, 2700, 2900, 3100].filter(f => f < N) : [...Array(N).keys()];
for (const f of frames) {
  await cdp("Runtime.evaluate", { expression: `frame(${(f / FPS).toFixed(4)})` });
  const r = await cdp("Page.captureScreenshot", { format: "jpeg", quality: 92 });
  writeFileSync(join(FR, `f${String(f).padStart(5, "0")}.jpg`), Buffer.from(r.result.data, "base64"));
  if (f % 300 === 0) console.log("frame", f, "/", N, ((Date.now() - tStart) / 1000).toFixed(0) + "s");
}
chrome.kill();
if (TEST) { console.log("test frames done"); process.exit(0); }

// ---------- music + sound design ----------
execFileSync(join(WORK, "vvenv/bin/python"), [join(HERE, "music2.py"), join(WORK, "timeline.json"), join(WORK, "music2.wav")], { stdio: "inherit" });

// ---------- assemble ----------
async function assemble() {
const nvo = voStarts.length;
const args = ["-y", "-loglevel", "error", "-framerate", String(FPS), "-i", join(FR, "f%05d.jpg")];
voStarts.forEach(v => args.push("-i", join(VO, v.id + ".mp3")));
args.push("-i", join(WORK, "music2.wav"));
let fc = voStarts.map((v, i) => `[${i + 1}:a]aresample=48000,pan=stereo|c0=c0|c1=c0,adelay=${Math.round(v.at * 1000)}|${Math.round(v.at * 1000)},volume=1.15[a${i}]`).join(";\n");
fc += `;\n${voStarts.map((_, i) => `[a${i}]`).join("")}amix=inputs=${nvo}:normalize=0[vo];\n[vo]asplit=2[vo1][vo2];\n[${nvo + 1}:a]aresample=48000,volume=${MUSIC_DB}dB[mu]`;
fc += `;\n[mu][vo1]sidechaincompress=threshold=0.02:ratio=8:attack=60:release=1100:makeup=1[duck]`;
fc += `;\n[duck][vo2]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aformat=sample_rates=48000:channel_layouts=stereo,afade=t=out:st=${(TOTAL - 2.2).toFixed(2)}:d=2.2[aout]`;
writeFileSync(join(WORK, "filter2.txt"), fc);
const out = join(WORK, "pauti-mitra-launch-v2.mp4");
args.push("-/filter_complex", join(WORK, "filter2.txt"), "-map", "0:v", "-map", "[aout]", "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", TOTAL.toFixed(2), out);
console.log("encoding ...");
execFileSync("/opt/homebrew/bin/ffmpeg", args, { stdio: "inherit" });
console.log("done", out);
}
await assemble();
process.exit(0);
