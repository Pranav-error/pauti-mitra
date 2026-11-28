"""Turn clean RTC images into phone-photo-like copies (stand-in until real photos): tilt, perspective, uneven light,
blur, lower resolution, heavy JPEG. Copies the label .json next to each so tools/eval_reader.py can score them.
Run: python tools/photo_sim.py SRC_DIR OUT_DIR [seed]
"""
import glob
import os
import random
import shutil
import sys

from PIL import Image, ImageDraw, ImageFilter


def phone(img, rng):
    img = img.convert("RGB")
    w, h = img.size
    # perspective: corners pulled in by up to 4%
    d = [rng.uniform(0, 0.04) for _ in range(8)]
    quad = (d[0] * w, d[1] * h, d[2] * w, h - d[3] * h, w - d[4] * w, h - d[5] * h, w - d[6] * w, d[7] * h)
    img = img.transform((w, h), Image.QUAD, quad, Image.BICUBIC, fillcolor=(200, 200, 190))
    img = img.rotate(rng.uniform(-3, 3), Image.BICUBIC, expand=True, fillcolor=(200, 200, 190))
    # uneven light: a soft shadow from one side
    shade = Image.new("L", img.size, 0)
    ImageDraw.Draw(shade).rectangle([0, 0, int(img.width * rng.uniform(0.2, 0.5)), img.height], fill=int(rng.uniform(40, 90)))
    img = Image.composite(Image.new("RGB", img.size, (0, 0, 0)), img, shade.filter(ImageFilter.GaussianBlur(img.width // 10)))
    img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.6, 1.4)))           # focus / hand shake
    scale = rng.uniform(0.55, 0.75)                                             # phone photo of a full page
    return img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)


def main(src, out, seed=7):
    rng = random.Random(seed)
    os.makedirs(out, exist_ok=True)
    for f in sorted(glob.glob(os.path.join(src, "*.jpg"))):
        name = os.path.basename(f)
        phone(Image.open(f), rng).save(os.path.join(out, name), quality=int(rng.uniform(45, 70)))
        shutil.copy(f[:-4] + ".json", os.path.join(out, name[:-4] + ".json"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 7)
