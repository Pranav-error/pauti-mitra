"""How speech recognition holds up when audio is degraded like a village phone call (a stand-in until real recordings).

Takes the round-trip clips (voice.py --roundtrip SCRIPT DIR writes DIR/NN.mp3) and the same script, makes each clip:
  phone  - 8 kHz, 300-3400 Hz band, 12 kbps opus (cheap phone / WhatsApp on 2G)
  noise  - phone + loud background noise (about 5 dB SNR: field, fan, traffic)
  fast   - phone + noise + speech 20% faster
then transcribes each and scores the text against the script (same score as voice.py).
Run: python tools/stress_stt.py SCRIPT.txt CLIPS_DIR
"""
import difflib
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
import voice  # noqa: E402

PHONE = "aresample=8000,highpass=f=300,lowpass=f=3400"
VARIANTS = {
    "phone": ["-af", PHONE],
    "noise": ["-filter_complex", f"[0:a]{PHONE}[v];anoisesrc=color=pink:amplitude=0.35:r=8000[n];[v][n]amix=inputs=2:duration=first:weights=1 1"],
    "fast": ["-filter_complex", f"[0:a]{PHONE},atempo=1.2[v];anoisesrc=color=pink:amplitude=0.35:r=8000[n];[v][n]amix=inputs=2:duration=first:weights=1 1"],
}


def score(a, b):
    return difflib.SequenceMatcher(None, re.sub(r"\W", "", a), re.sub(r"\W", "", b)).ratio()


def main(script, clips):
    lines = [l for l in Path(script).read_text().splitlines() if l.strip()]
    c = voice.client()
    for name, args in VARIANTS.items():
        scores = []
        for i, line in enumerate(lines):
            src, out = Path(clips) / f"{i:02d}.mp3", Path(clips) / f"{i:02d}.{name}.ogg"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), *args, "-c:a", "libopus", "-b:a", "12k", str(out)], check=True)
            heard = voice.stt(c, str(out))
            scores.append(score(line, heard))
            if scores[-1] < 0.8:
                print(f"  [{name}] {scores[-1]:.2f} said: {line}\n           heard: {heard}")
        print(f"{name}: mean {sum(scores) / len(scores):.3f}, worst {min(scores):.2f} over {len(scores)} clips")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
