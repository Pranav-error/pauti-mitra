"""Narration: Sarvam bulbul:v3, English (India), speaker shubh. usage: tts.py OUT_DIR  (needs SARVAM_API_KEY in .env)"""
import base64, json, subprocess, sys
from pathlib import Path
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "engine"))
import voice  # noqa: E402  (loads .env)

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
c = voice.client()
lines = json.loads((HERE / "vo.json").read_text())
durs = {}
for k, text in lines.items():
    f = out / f"{k}.mp3"
    if f.exists() and "--force" not in sys.argv:       # keep lines already approved; only new or changed lines are generated
        pass
    else:
        audio = b""
        for part in voice._chunks(text):
            r = c.text_to_speech.convert(text=part, language_code="en-IN", speaker="shubh", model="bulbul:v3", output_audio_codec="mp3")
            audio += b"".join(base64.b64decode(a) for a in r.audios)
        f.write_bytes(audio)
    d = float(subprocess.check_output(["/opt/homebrew/bin/ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]).decode().strip())
    durs[k] = round(d, 2); print(k, durs[k], "s", len(text), "chars")
(out / "durations.json").write_text(json.dumps(durs, indent=1))
