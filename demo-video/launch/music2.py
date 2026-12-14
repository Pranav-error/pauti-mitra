"""Score + sound design for the Pauti Mitra launch film, synthesized in code (original; no samples, nothing copyrighted).
Approach, as in many product-launch films: a warm pad in a big room (convolution reverb), bell and mallet motifs, sub bass, very
little in the first seconds, one clear lift at the reveal, then a calm, forward groove; UI ticks on reveals, whooshes on transitions,
a deep impact on "Introducing Pauti Mitra" and on the closing logo.
usage: music2.py timeline.json out.wav"""
import json, sys, wave
import numpy as np

tl = json.load(open(sys.argv[1])); T = float(tl["total"]); sc = tl["scenes"]; sfx = tl["sfx"]
SR = 44100; N = int(T * SR); BPM = 92; BEAT = 60 / BPM
rng = np.random.default_rng(11)
dry = np.zeros(N); wet = np.zeros(N)      # dry bus, and a bus sent through the reverb


def hz(n): return 440.0 * 2 ** ((n - 69) / 12)
def put(bus, x, t, gain=1.0):
    a = int(t * SR)
    if a >= N or a + len(x) <= 0: return
    s0 = max(0, -a); b = min(N, a + len(x))
    bus[max(a, 0):b] += x[s0:s0 + (b - max(a, 0))] * gain
def tt(d): return np.arange(int(d * SR)) / SR
def movavg(x, k): return np.convolve(x, np.ones(k) / k, mode="same")

# ---- voices ----
def bell(f, d=3.0, amp=1.0):                 # glockenspiel / vibraphone-like
    t = tt(d); y = np.zeros_like(t)
    for r, a, dec in ((1, 1.0, 2.2), (2.76, .34, 4.0), (5.4, .14, 7.0), (8.93, .05, 11.0)):
        y += a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * dec)
    return y * np.minimum(1, t / .003) * amp
def mallet(f, d=1.4, amp=1.0):                # marimba-like pluck
    t = tt(d); y = np.zeros_like(t)
    for r, a, dec in ((1, 1.0, 4.5), (4.0, .22, 11.0), (9.8, .06, 20.0)):
        y += a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * dec)
    return y * np.minimum(1, t / .004) * amp
def pad(f, d, att=1.0, rel=1.4, amp=1.0):    # soft detuned stack, few harmonics (warm, not buzzy)
    t = tt(d + rel); y = np.zeros_like(t)
    for det in (-.004, 0, .004):
        for h in range(1, 7):
            y += np.sin(2 * np.pi * f * h * (1 + det) * t + h) / (h ** 1.5)
    env = np.minimum(1, t / att) * np.clip((d + rel - t) / rel, 0, 1)
    return y * env * amp * (.9 + .1 * np.sin(2 * np.pi * .18 * t))
def sub(f, d, amp=1.0, dec=.7):
    t = tt(d); return np.sin(2 * np.pi * f * t) * np.exp(-t * dec) * np.minimum(1, t / .03) * amp
def kick(amp=1.0):
    t = tt(.4); ph = 2 * np.pi * np.cumsum(46 + 95 * np.exp(-t * 30)) / SR
    return np.sin(ph) * np.exp(-t * 8.5) * amp
def noise_shape(d, bright_from, bright_to, env_pow=1.0, amp=1.0):   # dark -> bright (or reverse) noise sweep
    n = int(d * SR); w = rng.standard_normal(n); x = np.linspace(0, 1, n)
    dark = movavg(w, 160); mid = movavg(w, 24); light = w - movavg(w, 6)
    s = bright_from + (bright_to - bright_from) * x
    y = dark * np.clip(1 - 2 * s, 0, 1) + mid * (1 - np.abs(2 * s - 1)) + light * np.clip(2 * s - 1, 0, 1)
    env = np.sin(np.pi * np.clip(x, 0, 1)) ** env_pow if env_pow else x
    return y * env * amp
def whoosh(ov): return noise_shape(max(.7, ov * 1.7), 0.05, 0.9, 1.4, .5)
def riser(d, amp=1.0):
    n = int(d * SR); x = np.linspace(0, 1, n); w = rng.standard_normal(n)
    y = (movavg(w, 40) * (1 - x) + (w - movavg(w, 5)) * x) * x ** 2.4
    sweep = np.sin(2 * np.pi * np.cumsum(160 + 1500 * x ** 2.2) / SR) * x ** 2.8 * .25
    return (y * .9 + sweep) * amp
def impact(amp=1.0):
    t = tt(4.0)
    boom = np.sin(2 * np.pi * np.cumsum(74 * np.exp(-t * .8) + 33) / SR) * np.exp(-t * 1.1)
    crack = movavg(rng.standard_normal(len(t)), 30) * np.exp(-t * 7) * .5
    return (boom * .9 + crack) * amp

# ---- reverb: a big, soft room (stereo impulse response, FFT convolution) ----
def make_ir(seed, T60=2.9, pre=.028):
    r = np.random.default_rng(seed); n = int(SR * (T60 + pre)); t = np.arange(n) / SR
    ir = r.standard_normal(n) * np.exp(-np.clip(t - pre, 0, None) * 6.9 / T60); ir[: int(pre * SR)] = 0
    ir = movavg(ir, 6)                                  # damp the highs
    for d, a in ((.037, .5), (.059, .35), (.083, .25)): ir[int(d * SR)] += a * 3
    return ir / np.sqrt((ir ** 2).sum())
def conv(x, ir):
    n = 1 << int(np.ceil(np.log2(len(x) + len(ir)))); return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ir, n), n)[: len(x)]

# ---- arrangement ----
S = {k: float(v) for k, v in sc.items()}
tense = [[57, 60, 64, 69], [53, 57, 60, 65], [57, 60, 64, 69], [55, 59, 62, 67]]      # Am F Am G
hope = [[48, 55, 60, 64, 67], [55, 59, 62, 67, 71], [57, 60, 64, 69, 72], [53, 57, 60, 65, 69]]   # C G Am F
roots = {"tense": [45, 41, 45, 43], "hope": [36, 43, 45, 41]}
CH = 4 * BEAT
plan = []        # (t, length, notes, root, kind)
t = 0.0; i = 0
while t < S["s4"] - .01:
    L = min(CH, S["s4"] - t); plan.append((t, L, tense[i % 4], roots["tense"][i % 4], "tense")); t += L; i += 1
t = S["s4"]; i = 0
while t < S["s10"] - .01:
    L = min(CH, S["s10"] - t); plan.append((t, L, hope[i % 4], roots["hope"][i % 4], "hope")); t += L; i += 1
t = S["s10"]; i = 0
while t < S["s11"] - .01:
    L = min(2 * CH, S["s11"] - t); plan.append((t, L, tense[i % 4], roots["tense"][i % 4], "tense")); t += L; i += 1
t = S["s11"]; i = 0
while t < S["s12"] - .01:
    L = min(CH, S["s12"] - t); plan.append((t, L, hope[i % 4], roots["hope"][i % 4], "hope")); t += L; i += 1
plan.append((S["s12"], T - S["s12"], [48, 55, 60, 64, 67, 71, 72], 36, "end"))

def key(points):
    xs, ys = zip(*sorted(points)); return np.interp(np.arange(N) / SR, xs, ys)
pad_g = key([(0, 0), (.9, 0), (3.4, .55), (S["s2"], .5), (S["s3"], .6), (S["s4"] - .01, .55), (S["s4"] + .05, 1.0), (S["s10"], .8), (S["s11"], .7), (S["s12"], 1.0), (T - 3, .8), (T, 0)])
for (t0, L, notes, root, kind) in plan:
    g = 1.0
    for k, n in enumerate(notes):
        put(wet, pad(hz(n), L, att=1.1, rel=1.5, amp=.055 / (1 + .12 * k)), t0 - .15, g)
bass_g = key([(0, 0), (S["s2"], .0), (S["s2"] + 1, .55), (S["s4"] - .01, .6), (S["s4"], 1.0), (S["s10"] - .01, .95), (S["s10"], .45), (S["s11"], .5), (S["s12"], 1.0), (T - 3, .7), (T, 0)])
bass = np.zeros(N)
for (t0, L, notes, root, kind) in plan:
    put(bass, sub(hz(root), min(L + .4, 3.2), amp=.55, dec=.55), t0, 1.0)
dry += bass * bass_g

# heartbeat tension under the statistic and the problem (s2, s3)
for k in range(int((S["s4"] - S["s2"]) / 1.18)):
    t0 = S["s2"] + .4 + k * 1.18
    if t0 < S["s4"] - .5:
        put(dry, sub(52, .5, amp=.55, dec=7), t0); put(dry, sub(52, .5, amp=.4, dec=8), t0 + .26)

# bells: opening, tension pulse, reveal motif, ending motif
put(wet, bell(hz(76), 3.5, .5), 1.0); put(wet, bell(hz(81), 3.5, .42), 2.3); put(wet, bell(hz(64), 4, .3), 2.3)
for k in range(int((S["s4"] - S["s2"]) / (2 * BEAT))):
    t0 = S["s2"] + 1.0 + k * 2 * BEAT
    if t0 < S["s4"] - 1.2: put(wet, bell(hz(81), 3.0, .16 + .05 * (k % 2)), t0)
imp = [e["t"] for e in sfx if e["type"] == "impact"][0]
motif = [76, 79, 81, 79, 76, 74, 72]       # E G A G E D C
for k, n in enumerate(motif):
    put(wet, bell(hz(n + 12 if k in (2,) else n), 3.2, .42 if k != 2 else .38), imp + .35 + k * BEAT * .75)
imp2 = [e["t"] for e in sfx if e["type"] == "impact2"][0]
for k, n in enumerate([72, 76, 79, 84]):
    put(wet, bell(hz(n), 4.5, .4), imp2 + .6 + k * BEAT)
put(wet, bell(hz(88), 6, .3), imp2 + .6 + 4 * BEAT)

# arps (mallets) with the scene's energy
arp_g = key([(0, 0), (S["s3"] + 1.5, 0), (S["s4"] - 2.0, .5), (S["s4"] - .01, .0), (S["s4"] + 2.5, .0), (S["s5"], .55), (S["s10"] - 1.0, .6), (S["s10"] - .01, .0), (S["s11"] + 2, .0), (S["s11"] + 4, .35), (S["s12"] - .01, .45), (S["s12"] + 5, .3), (T - 2.5, 0)])
arp = np.zeros(N); step = BEAT / 2
pat = [0, 2, 1, 3, 2, 4, 3, 1]
for (t0, L, notes, root, kind) in plan:
    if kind == "end": continue
    for k in range(int(L / step)):
        n = notes[1:][pat[k % 8] % (len(notes) - 1)] + 12
        put(arp, mallet(hz(n), 1.2, .5), t0 + k * step)
wet += arp * arp_g * .9

# soft pulse in the groove (scenes 5-9 and the build in 11)
kick_g = key([(0, 0), (S["s5"] - .01, 0), (S["s5"], .5), (S["s10"] - .6, .5), (S["s10"] - .2, 0), (S["s11"] + 5, 0), (S["s11"] + 5.5, .3), (S["s12"] - .05, .3), (S["s12"] + .05, 0), (T, 0)])
kk = np.zeros(N); tk = S["s5"]
while tk < S["s10"]:
    for b in (0, 2): put(kk, kick(.8), tk + b * BEAT)
    tk += 4 * BEAT
tk = S["s11"] + 5.0
while tk < S["s12"] - .3:
    put(kk, kick(.7), tk); tk += BEAT
dry += kk * kick_g
hat_g = key([(0, 0), (S["s6"] - .01, 0), (S["s6"], .5), (S["s10"] - 1.0, .5), (S["s10"] - .3, 0), (T, 0)])
hat = np.zeros(N); th = S["s6"] + BEAT / 2
while th < S["s10"] - .3:
    nz = np.diff(rng.standard_normal(int(.06 * SR) + 1)) * np.exp(-tt(.06) * 70) * .18; put(hat, nz, th); th += BEAT
dry += hat * hat_g

# ---- sound design from the picture ----
pent = [76, 79, 81, 84, 86]
ti = 0
for e in sfx:
    ty, te = e["type"], e["t"]
    if ty == "tick":
        put(wet, mallet(hz(pent[ti % 5] + 12), .5, .15), te - .02); ti += 1
    elif ty == "pop":
        put(wet, bell(hz(88), 1.8, .13), te); put(dry, sub(80, .4, amp=.35, dec=8), te)
    elif ty == "whoosh":
        put(wet, whoosh(e.get("ov", .8)), te - e.get("ov", .8) * .9, .9)
    elif ty == "impact":
        put(dry, impact(.95), te - .05); put(wet, bell(hz(84), 5, .25), te); put(wet, bell(hz(91), 5, .16), te)
    elif ty == "impact2":
        put(dry, impact(.8), te - .05)
put(wet, riser(S["s2"] - .5 - 0, .55), 0.0) if False else None
put(wet, riser(2.2, .5), S["s2"] - 2.2)
put(wet, riser(3.6, .8), S["s4"] - 3.6)
put(wet, riser(1.8, .4), S["s10"] - 1.8 + .0) if False else None

# ---- mix ----
irL, irR = make_ir(5), make_ir(9)
wl, wr = conv(wet, irL), conv(wet, irR)
dl = dry + wet * .22; dr = dry + np.roll(wet, int(.011 * SR)) * .22
L = dl * .9 + wl * 1.0; R = dr * .9 + wr * 1.0
fade = key([(0, 0), (.4, 1), (T - 2.5, 1), (T, 0)])
st = np.stack([L * fade, R * fade], 1)
st = np.tanh(st * 1.15) / 1.15
st *= .89 / max(1e-6, np.abs(st).max())
data = (st * 32767).astype("<i2")
with wave.open(sys.argv[2], "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data.tobytes())
print("music2", round(T, 1), "s peak", round(float(np.abs(st).max()), 2), "rms", round(float(np.sqrt((st ** 2).mean())), 3), "sfx", len(sfx))
