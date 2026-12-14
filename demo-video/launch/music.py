"""Original music for the launch video, synthesized in code (no samples, nothing copyrighted).
usage: music.py timeline.json out.wav   timeline.json: {"total": seconds, "scenes": {"s1": start, ...}}"""
import json, sys, wave
import numpy as np

tl = json.load(open(sys.argv[1])); T = float(tl["total"]); sc = tl["scenes"]
SR = 44100; N = int(T * SR); bpm = 88; beat = 60 / bpm
rng = np.random.default_rng(7)
t_all = np.arange(N) / SR
def key(points):                       # smooth gain envelope through (time, gain) keyframes
    xs, ys = zip(*sorted(points)); return np.interp(t_all, xs, ys)
def hz(n): return 440 * 2 ** ((n - 69) / 12)

# A minor, F, C, G (8 beats each), then a resolved C for the ending
prog = [[45, 52, 57, 60, 64], [41, 48, 53, 57, 60], [48, 55, 60, 64, 67], [43, 50, 55, 59, 62]]
chord_len = 8 * beat
pad = np.zeros(N); bass = np.zeros(N)
i = 0; t0 = 0.0
end_start = sc["s12"]
while t0 < T:
    notes = prog[i % 4] if t0 < end_start - 0.01 else [36, 48, 55, 60, 64, 67, 72]
    seg_len = chord_len if t0 < end_start - 0.01 else T - t0
    a, b = int(t0 * SR), min(N, int((t0 + seg_len + 1.4) * SR))
    tt = np.arange(b - a) / SR
    env = np.minimum(1, tt / 0.9) * np.clip((seg_len + 1.4 - tt) / 1.4, 0, 1)
    for k, n in enumerate(notes[1:]):
        f = hz(n)
        for det in (-0.0035, 0.0, 0.0035):
            ph = 2 * np.pi * f * (1 + det) * tt + 0.7 * k
            pad[a:b] += env * (np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)) * (0.06 / (1 + 0.15 * k))
    fb = hz(notes[0])
    benv = np.exp(-tt * 0.5) * np.minimum(1, tt / 0.05)
    bass[a:b] += benv * np.sin(2 * np.pi * fb * tt) * 0.26 + benv * np.sin(2 * np.pi * 2 * fb * tt) * 0.05
    t0 += chord_len; i += 1
# slow tremolo breathing on the pad
pad *= 0.9 + 0.1 * np.sin(2 * np.pi * t_all / (beat * 8))

arp = np.zeros(N); step = beat / 2; k = 0; t0 = 0.0
pattern = [0, 2, 4, 2, 1, 3, 4, 3]
while t0 < T - 0.3:
    ch = prog[int(t0 // chord_len) % 4] if t0 < end_start else [48, 55, 60, 64, 67, 72]
    n = ch[1:][pattern[k % 8] % (len(ch) - 1)] + 12
    a = int(t0 * SR); L = int(1.1 * SR); b = min(N, a + L); tt = np.arange(b - a) / SR
    e = np.exp(-tt * 5.5) * np.minimum(1, tt / 0.004); f = hz(n)
    arp[a:b] += e * (np.sin(2 * np.pi * f * tt) * 0.5 + np.sin(4 * np.pi * f * tt) * 0.15 + np.sin(6 * np.pi * f * tt) * 0.05)
    t0 += step; k += 1

kick = np.zeros(N); hat = np.zeros(N); t0 = 0.0; bi = 0
while t0 < T - 0.3:
    a = int(t0 * SR)
    L = int(0.35 * SR); b = min(N, a + L); tt = np.arange(b - a) / SR
    f = 45 + 90 * np.exp(-tt * 28)
    kick[a:b] += np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 9)
    ah = int((t0 + beat / 2) * SR); bh = min(N, ah + int(0.05 * SR))
    if bh > ah:
        nz = np.diff(rng.standard_normal(bh - ah + 1)); hat[ah:bh] += nz * np.exp(-np.arange(bh - ah) / SR * 90)
    t0 += beat; bi += 1

# riser into the first scene change, a sweep into the reveal, a boom for the ending
fx = np.zeros(N)
def riser(t_start, t_end, amp):
    a, b = int(t_start * SR), int(t_end * SR); tt = np.arange(b - a) / SR; d = t_end - t_start
    nz = rng.standard_normal(b - a); lp = np.cumsum(nz) / np.sqrt(np.arange(1, b - a + 1))      # brown-ish noise
    sweep = np.sin(2 * np.pi * np.cumsum(180 + 900 * (tt / d) ** 2) / SR)
    fx[a:b] += (np.diff(np.r_[0, lp]) * 0.35 + sweep * 0.6) * (tt / d) ** 2.2 * amp
riser(max(0, sc["s2"] - 2.6), sc["s2"], 0.22)
riser(sc["s4"] - 3.0, sc["s4"], 0.30)
def boom(t_at, amp):
    a = int(t_at * SR); b = min(N, a + int(3.5 * SR)); tt = np.arange(b - a) / SR
    fx[a:b] += np.sin(2 * np.pi * np.cumsum(70 * np.exp(-tt * 0.9) + 36) / SR) * np.exp(-tt * 1.3) * amp
boom(sc["s4"], 0.55); boom(sc["s12"], 0.5)

# arrangement
fade_in = key([(0, 0), (1.5, 1)])
pad_g = key([(0, .55), (sc["s2"], .6), (sc["s3"], .5), (sc["s4"] - .2, .55), (sc["s4"], 1.0), (sc["s10"], .9), (sc["s11"], .7), (sc["s12"], 1.0), (T - 4, .9), (T, 0)])
bass_g = key([(0, 0), (sc["s2"], .5), (sc["s3"], .8), (sc["s4"], 1.0), (sc["s10"], .6), (sc["s11"], .6), (sc["s12"], .9), (T - 5, .6), (T, 0)])
arp_g = key([(0, 0), (sc["s3"] + 2, 0), (sc["s4"] - .01, .0), (sc["s4"] + 0.5, .5), (sc["s5"], .8), (sc["s10"] - .5, .8), (sc["s10"], .25), (sc["s11"], .35), (sc["s12"] - .3, .6), (sc["s12"] + 1, .45), (T - 4, .3), (T, 0)])
kick_g = key([(0, 0), (sc["s4"] - .01, 0), (sc["s4"] + .1, .6), (sc["s10"] - .4, .55), (sc["s10"], 0), (sc["s11"] + 3, 0), (sc["s11"] + 3.5, .35), (sc["s12"] - .1, .35), (sc["s12"] + .1, 0), (T, 0)])
hat_g = key([(0, 0), (sc["s5"] - .01, 0), (sc["s5"], .5), (sc["s10"] - .4, .45), (sc["s10"], 0), (T, 0)])
mix = pad * pad_g * 0.9 + bass * bass_g * 0.9 + arp * arp_g * 0.55 + kick * kick_g * 0.42 + hat * hat_g * 0.05 + fx
mix *= fade_in * key([(0, 1), (T - 2.5, 1), (T, 0)])
left = mix; right = np.roll(pad * pad_g * 0.9, int(0.013 * SR)) * 0.35 + mix * 0.65 + np.roll(arp * arp_g * .55, int(0.02 * SR)) * 0.15
st = np.stack([left, right], 1)
st = np.tanh(st * 1.6) / 1.6
st *= 0.85 / max(1e-6, np.abs(st).max())
data = (st * 32767).astype("<i2")
with wave.open(sys.argv[2], "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data.tobytes())
print("music", round(T, 1), "s", "peak", round(float(np.abs(st).max()), 2), "rms", round(float(np.sqrt((st ** 2).mean())), 3))
