"""Kannada voice around the agent: a voice note in, a spoken reply out (Sarvam saaras + bulbul).

Files, not a live mic: WhatsApp voice notes arrive as .ogg/opus files, and replies go back as audio files.

  python engine/voice.py NOTE.ogg [NOTE2.ogg ...]     run each note as one turn of one case; replies saved as .mp3
  python engine/voice.py --roundtrip SCRIPT.txt OUT/   speak each line (bulbul), transcribe it back (saaras), score it
"""
import base64
import difflib
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent  # noqa: E402  (also loads .env)

STT_MODEL, TTS_MODEL = "saaras:v4", "bulbul:v4-flash"
VOICE = "chaitra_kn_conversation"   # the agent's voice
CALLER = "chetan_kn_conversation"   # only for --roundtrip test audio
KEYTERMS = ["ಹಿಸ್ಸಾ", "ಸರ್ವೆ ನಂಬರ್", "ಪೌತಿ", "ಖಾತೆ", "ಆರ್‌ಟಿಸಿ", "ವಿಲ್", "ಗ್ರಾಮ"]  # domain words Sarvam should expect
MAX_CHARS = 450                      # ponytail: per-request TTS chunk; raise if Sarvam's limit allows


def client():
    from sarvamai import SarvamAI
    return SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])


# Sent explicitly: the SDK guesses from the extension, and macOS guesses .m4a as audio/mp4a-latm, which Sarvam rejects.
AUDIO_TYPES = {".webm": "audio/webm", ".ogg": "audio/ogg", ".m4a": "audio/mp4", ".mp4": "audio/mp4", ".mp3": "audio/mpeg",
               ".wav": "audio/wav", ".aac": "audio/aac"}


def stt(c, path):
    mime = AUDIO_TYPES.get(Path(path).suffix.lower(), "application/octet-stream")
    with open(path, "rb") as f:
        r = c.speech_to_text.transcribe(file=(os.path.basename(path), f.read(), mime), model=STT_MODEL,
                                        mode="transcribe", language_code="kn-IN", **({"keyterms": KEYTERMS} if KEYTERMS else {}))
    return r.transcript


def _chunks(text):
    out, cur = [], ""
    for s in re.split(r"(?<=[.?!।])\s+", text.strip()):
        if cur and len(cur) + len(s) + 1 > MAX_CHARS:
            out.append(cur)
            cur = ""
        cur = (cur + " " + s).strip()
    return out + ([cur] if cur else [])


def tts(c, text, out_path, speaker=VOICE):
    """Speak text to an .mp3 (mp3 frames concatenate cleanly, so long replies are split and joined)."""
    audio = b""
    for part in _chunks(text):
        r = c.text_to_speech.convert(text=part, language_code="kn-IN", speaker=speaker, model=TTS_MODEL,
                                     output_audio_codec="mp3")
        audio += b"".join(base64.b64decode(a) for a in r.audios)
    Path(out_path).write_bytes(audio)
    return out_path


def speakable(text):
    """What the agent writes is for reading; drop markdown and spell out fractions before speaking."""
    text = re.sub(r"[*_#`>|]", " ", text)
    for frac, kn in (("1/2", "ಅರ್ಧ"), ("1/3", "ಮೂರನೇ ಒಂದು"), ("1/4", "ನಾಲ್ಕನೇ ಒಂದು"), ("1/6", "ಆರನೇ ಒಂದು"),
                     ("1/12", "ಹನ್ನೆರಡನೇ ಒಂದು")):
        text = text.replace(frac, f" {kn} ಭಾಗ ")
    return re.sub(r"\s+", " ", text).strip()


def run_notes(paths):
    c = client()
    case = agent.Case(f"voice-{Path(paths[0]).stem}")
    messages = [{"role": "system", "content": agent.SYSTEM}]
    for p in paths:
        heard = stt(c, p)
        print(f"\nನೀವು (heard): {heard}")
        messages.append({"role": "user", "content": heard})
        reply = agent.chat(case, messages, c)
        out = tts(c, speakable(reply), str(Path(p).with_suffix(".reply.mp3")))
        print(f"ಪೌತಿ ಮಿತ್ರ: {reply}\n  -> {out}")
    case.save()


def roundtrip(script, out_dir):
    """Speak each script line with a second voice, transcribe it back, and score the transcript."""
    c = client()
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    scores = []
    for i, line in enumerate(l for l in Path(script).read_text().splitlines() if l.strip()):
        audio = tts(c, line, f"{out_dir}/{i:02d}.mp3", speaker=CALLER)
        heard = stt(c, audio)
        s = difflib.SequenceMatcher(None, re.sub(r"\W", "", line), re.sub(r"\W", "", heard)).ratio()
        scores.append(s)
        print(f"{s:.2f}  said: {line}\n      heard: {heard}")
    print(f"mean char similarity {sum(scores) / len(scores):.3f} over {len(scores)} lines")


if __name__ == "__main__":
    assert _chunks("ಒಂದು. " * 200) and all(len(x) <= MAX_CHARS for x in _chunks("ಒಂದು. " * 200))
    assert "ನಾಲ್ಕನೇ ಒಂದು ಭಾಗ" in speakable("ರವಿಗೆ **1/4**") and "1/12" not in speakable("1/12")
    if sys.argv[1:2] == ["--roundtrip"]:
        roundtrip(sys.argv[2], sys.argv[3])
    elif sys.argv[1:]:
        run_notes(sys.argv[1:])
    else:
        print("ok")
