"""Make the imprint logos of the /international-catalogue/ page's moving strip.

    python _src/tools/urun_logolari.py FOLDER

FOLDER holds the imprints' logos as the group keeps them: .png, .jpg, .webp or
.ai / .pdf (the first page is used). A file goes with the imprint whose name is
in the file name ("okuyan-us-logo.png" is Okuyan Us Yayınları, "kafkakitap-logo.ai"
Kafka Kitap); a file that matches none is reported and left out.

Each logo is cut to its drawing (a white background becomes transparent) and
saved in assets/images/imprints/<imprint>.webp at twice the size it is shown at.
Logos of different shapes get about the same area, so a long word mark and a
square mark look equally big. Then rebuild: an imprint without a logo shows its
name in the strip.

Needs Pillow, and PyMuPDF for .ai / .pdf files.
"""
import argparse
import io
import math
import re
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "_src"))

from sitegen import urunler  # noqa: E402

OUT = ROOT / urunler.LOGOS
AREA, MAX_HEIGHT = 3600, 52  # shown size in CSS pixels: about this area, never taller than this
GENERIC = {"yayinevi", "yayinlari", "kitap", "kitaplari", "yayincilik"}


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.translate(urunler._ASCII).lower())


def _imprint_key(slug: str) -> str:
    """"okuyan-us-yayinlari" -> "okuyanus", "kafka-kitap" -> "kafka"."""
    words = [w for w in slug.split("-") if w not in GENERIC]
    return "".join(words or slug.split("-"))


def load(path: Path) -> Image.Image:
    if path.suffix.lower() in (".ai", ".pdf"):
        import fitz  # PyMuPDF
        with fitz.open(path) as doc:
            pix = doc[0].get_pixmap(dpi=300, alpha=True)
            return Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGBA")
    return Image.open(path).convert("RGBA")


def trim(image: Image.Image) -> Image.Image:
    if image.getchannel("A").getextrema()[0] == 255:  # no transparency: white is the background
        image.putalpha(image.convert("L").point(lambda v: 0 if v > 245 else 255))
    box = image.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    return image.crop(box) if box else image


def shown_size(width: int, height: int) -> tuple:
    ratio = width / height
    w = math.sqrt(AREA * ratio)
    h = min(w / ratio, MAX_HEIGHT)
    return round(h * ratio), round(h)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="folder of the imprints' logos")
    args = parser.parse_args(argv)

    imprints = {}
    for book in urunler.catalogue(ROOT):
        name = urunler._clean(book["brand"])
        imprints[urunler._slug(name)] = name
    keys = sorted(((_imprint_key(slug), slug) for slug in imprints), key=lambda k: -len(k[0]))
    OUT.mkdir(parents=True, exist_ok=True)
    done = set()
    for path in sorted(args.folder.iterdir()):
        if path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".ai", ".pdf"):
            continue
        slug = next((s for k, s in keys if k in _key(path.stem)), None)
        if not slug:
            print(f"  left out, no imprint in its name: {path.name}")
            continue
        logo = trim(load(path))
        w, h = shown_size(*logo.size)
        logo = logo.resize((w * 2, h * 2), Image.LANCZOS)
        logo.save(OUT / f"{slug}.webp", "WEBP", quality=90, method=6)
        done.add(slug)
        print(f"  {imprints[slug]}: {path.name} -> {w}×{h}")
    for slug in sorted(set(imprints) - done):
        if not (OUT / f"{slug}.webp").exists():
            print(f"  no logo yet: {imprints[slug]} (its name is shown instead)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
