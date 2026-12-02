"""Small cover images for the /international-catalogue/ page.

    python _src/tools/urun_kapaklari.py             make the missing ones
    python _src/tools/urun_kapaklari.py --from DIR  remake them from a folder of
                                                    covers named <isbn>.jpg (e.g.
                                                    the covers sent to Gardners)
    python _src/tools/urun_kapaklari.py --prune     also delete covers of books
                                                    no longer in the catalogue

For every book in the catalogue (content/urunler/b2b.json) without
assets/images/urunler/<isbn>.webp, it downloads the cover from
epsilonyayingrubu.com once and saves a 360px-wide WebP. With --from, a book's
cover in that folder is used instead (and replaces its small cover). The
originals are up to a few MB each, too heavy for a page full of covers. Until a
book has its small cover the page shows the original, so running this is never urgent.

Needs Pillow (pip install Pillow). Then rebuild: python _src/build.py
"""
import argparse
import io
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "_src"))

from sitegen import urunler  # noqa: E402

WIDTH = 360
QUALITY = 72
LIMIT = 25 * 1024 * 1024  # refuse anything bigger than any real cover


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (catalogue cover tool)"})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("file too large")
    return data


def sources(book: dict) -> list:
    cover = book.get("cover") or ""
    return list(dict.fromkeys(([cover] if cover.startswith("http") else [])
                              + [urunler.STORE_COVER.format(isbn=book["isbn"])]))


def local_cover(isbn: str, folder) -> Path:
    if folder:
        for ext in (".jpg", ".jpeg", ".png", ".webp", ".JPG", ".JPEG", ".PNG"):
            if (folder / (isbn + ext)).is_file():
                return folder / (isbn + ext)
    return None


def fit(image, ratio=None):
    """Take away the white canvas some cover files have around the cover.

    A flat cover on a white canvas (all four edges of the cover solid, the
    canvas a different shape) is cut out. A 3D mock-up of a book on white
    (a squarer picture, a lot of white, white corners) is cut out and its white
    background made transparent. A photo of a book whose edges are too light to
    count as solid is cut out when what is on the canvas has the book's
    proportions (ratio, height / width from the feed, or else a usual book
    shape) and the canvas doesn't. Anything else is left as it is, because a
    cover can itself be white up to its edges."""
    from PIL import Image, ImageChops, ImageDraw

    w, h = image.size
    mask = ImageChops.difference(image, Image.new("RGB", image.size, "white")).convert("L")
    mask = mask.point(lambda v: 255 if v > 14 else 0)
    box = mask.getbbox()
    if not box:
        return image
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    margin = 1 - bw * bh / (w * h)
    if margin < 0.04:
        return image
    inset = max(2, round(min(bw, bh) * 0.01))

    def solid(area):
        pixels = list(mask.crop(area).getdata())
        return sum(1 for v in pixels if v) / max(1, len(pixels))

    edges = [solid((x0, y0 + inset, x1, y0 + inset + 1)), solid((x0, y1 - inset - 1, x1, y1 - inset)),
             solid((x0 + inset, y0, x0 + inset + 1, y1)), solid((x1 - inset - 1, y0, x1 - inset, y1))]
    if min(edges) >= 0.85 and abs(h / w - bh / bw) > 0.12:
        return image.crop(box)
    cut = image.crop(box)
    corners = [(0, 0), (bw - 1, 0), (0, bh - 1), (bw - 1, bh - 1)]
    white_canvas = all(min(image.getpixel(c)) > 240 for c in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)])

    def see_through_corners():
        """The white around the book made transparent, or None when a white
        cover would go see-through in the middle too."""
        clear = cut.convert("RGBA")
        for corner in corners:
            if min(cut.getpixel(corner)) > 240:
                ImageDraw.floodfill(clear, corner, (255, 255, 255, 0), thresh=24)
        middle = list(clear.getchannel("A").crop((bw // 5, bh // 5, bw * 4 // 5, bh * 4 // 5)).getdata())
        return clear if sum(1 for a in middle if a == 0) / max(1, len(middle)) < 0.02 else None

    if h / w <= 1.45 and margin >= 0.25 and min(edges) < 0.25 and all(min(cut.getpixel(c)) > 240 for c in corners):
        return see_through_corners() or image
    # A flat book on a white canvas, e.g. a board book with round corners.
    if white_canvas and margin >= 0.1 and min(edges) >= 0.6:
        if any(min(cut.getpixel(c)) > 240 for c in corners):
            return see_through_corners() or cut
        return cut
    book_shaped = abs(bh / bw - ratio) <= 0.06 * ratio if ratio else 1.3 <= bh / bw <= 1.65
    if white_canvas and margin >= 0.15 and book_shaped and abs(h / w - bh / bw) > 0.2:
        return cut
    return image


def cut_out(image):
    """A cover file that is already see-through around the book: cut it to the
    book and keep it see-through. One that only had see-through margins
    becomes a plain picture again."""
    alpha = image.getchannel("A")
    box = alpha.point(lambda v: 255 if v > 8 else 0).getbbox()
    if box:
        image = image.crop(box)
    if image.getchannel("A").getextrema()[0] >= 250:
        return image.convert("RGB")
    return image


def make(book: dict, folder: Path, local=None, feed=None) -> str:
    from PIL import Image

    errors = []
    size = (feed or {}).get(book["isbn"], {})
    sides = book.get("size") or [None, None]
    try:
        ratio = float(size.get("height") or sides[1]) / float(size.get("width") or sides[0])
    except (TypeError, ValueError, ZeroDivisionError):
        ratio = None
    found = local_cover(book["isbn"], local)
    for url in ([found] if found else []) + sources(book):
        try:
            data = url.read_bytes() if isinstance(url, Path) else fetch(url)
            image = Image.open(io.BytesIO(data))
            image.load()
        except Exception as err:  # try the next source
            errors.append(f"{url}: {err}")
            continue
        see_through = False
        if image.mode in ("RGBA", "LA", "P"):
            image = image.convert("RGBA")
            see_through = image.getchannel("A").getextrema()[0] < 128
            if not see_through:
                flat = Image.new("RGB", image.size, "white")
                flat.paste(image, mask=image.getchannel("A"))
                image = flat
        else:
            image = image.convert("RGB")
        if image.width > 2 * WIDTH:
            image = image.resize((2 * WIDTH, round(image.height * 2 * WIDTH / image.width)), Image.LANCZOS)
        image = cut_out(image) if see_through else fit(image, ratio)
        if image.width > WIDTH:
            image = image.resize((WIDTH, round(image.height * WIDTH / image.width)), Image.LANCZOS)
        out = io.BytesIO()
        image.save(out, "WEBP", quality=QUALITY, method=6)
        (folder / f"{book['isbn']}.webp").write_bytes(out.getvalue())
        return f"ok      {book['isbn']}  {len(out.getvalue()) // 1024} KB" + ("  (from folder)" if url is found else "")
    return f"FAILED  {book['isbn']}  " + " | ".join(errors)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--prune", action="store_true", help="delete covers of books no longer in the catalogue")
    parser.add_argument("--from", dest="local", type=Path, help="folder of covers named <isbn>.jpg to use first")
    args = parser.parse_args(argv)
    if args.local and not args.local.is_dir():
        parser.error(f"{args.local} is not a folder")

    books = urunler.catalogue(ROOT)
    if not books:
        print(f"No book list ({urunler.B2B}); run tools/urun_b2b.py first.")
        return 1
    folder = ROOT / urunler.THUMBS
    folder.mkdir(parents=True, exist_ok=True)
    have = {p.stem for p in folder.glob("*.webp")}
    wanted = {b["isbn"] for b in books}
    missing = [b for b in books if b["isbn"] not in have or local_cover(b["isbn"], args.local)]
    print(f"{len(books)} books, {len(missing)} small covers to make")

    feed = urunler._onix(ROOT)  # book sizes, to tell a cover's shape
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = []
        for result in pool.map(lambda b: make(b, folder, args.local, feed), missing):
            results.append(result)
            if len(results) % 100 == 0:
                print(f"  {len(results)} / {len(missing)}", flush=True)
    failed = [r for r in results if r.startswith("FAILED")]
    for line in failed:
        print(line)
    print(f"made {len(results) - len(failed)}, failed {len(failed)}")

    stale = sorted(have - wanted)
    if stale and args.prune:
        for isbn in stale:
            (folder / f"{isbn}.webp").unlink()
        print(f"removed {len(stale)} covers of books no longer in the catalogue")
    elif stale:
        print(f"{len(stale)} covers belong to books no longer in the catalogue (--prune deletes them)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
