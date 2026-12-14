# Demo videos

- `make_video.mjs`: a captioned walkthrough of the app (no audio).
- `launch/`: the launch-style video with narration and music. **`motion.mjs` is the current builder** (Chrome renders every frame from an animation timeline, `music2.py` scores it); `make_launch.mjs` and `music.py` are the first version, kept for reference (its ffmpeg zoom caused a visible shake).
  - `capture.mjs` takes clean screenshots of a throwaway local copy of the app.
  - `tts.py` makes the narration (Sarvam bulbul:v3, English). Needs `SARVAM_API_KEY` in `.env`. Lines are in `vo.json`.
  - `music.py` synthesizes an original track with numpy (no samples, nothing copyrighted).
  - `make_launch.mjs` lays out the scenes, aligns them to the narration, and assembles the mp4 with ffmpeg.
- `whatsapp_preview.html` is a **simulated** WhatsApp chat replaying a real agent run (`wa_messages.json`, from a saved demo-mode run with made-up data). WhatsApp is not connected to a live number.
## The videos (in `videos/`)

- `PautiMitra-launch-film.mp4` (2:35, with narration and music): the launch-style film. The WhatsApp scene is a **simulated preview**.
- `PautiMitra-walkthrough-captioned.mp4` (3:06, captions only): the full officer flow, step by step, on a local copy of the app with made-up records.

Both can be rebuilt with the scripts above. Records shown are made up.
