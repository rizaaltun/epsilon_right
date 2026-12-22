"""Add English descriptions translated from the Turkish ones to the international
catalogue: _src/content/urunler/translations.json, {"books": {isbn: [paragraphs]}}.

    python _src/tools/urun_ceviri.py "Parti 001 - Active - EN.txt" [more files...]

The files are the replies to the translation batches ("Parti NNN - ….txt", one
entry per book: a header line "=== <ISBN> | <title> | <author> ===" and the
Turkish text under it), the same headers with the English under them. Text
copied out of a chat may have its line breaks as U+2028 and its blank lines
gone: each line under a header is one paragraph.

A book's English from the ONIX feed (content/urunler/onix.json) comes first;
these are used only where the feed has none. A file read again replaces its
books' texts; books from other files are kept. "Turkey" is written "Türkiye",
as everywhere on the site.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "_src"))

from sitegen import urunler  # noqa: E402

OUT = ROOT / urunler.TRANSLATIONS
HEADER = re.compile(r"^=== (\d{13}) \|[^\n]*===[ \t]*$", re.M)


def entries(text: str) -> dict:
    """{isbn: [paragraphs]} from one reply."""
    text = text.replace("\r\n", "\n").replace(" ", "\n").replace(" ", "\n")
    parts = HEADER.split(text)
    if parts[0].strip():
        print(f"  left out, before the first header: {parts[0].strip()[:80]!r}")
    out = {}
    for isbn, body in zip(parts[1::2], parts[2::2]):
        paragraphs = [re.sub(r"\bTurkey\b", "Türkiye", urunler._clean(line)) for line in body.split("\n")]
        paragraphs = [p for p in paragraphs if p]
        if isbn in out:
            print(f"  {isbn} twice; the last one is kept")
        if paragraphs:
            out[isbn] = paragraphs
        else:
            print(f"  {isbn} has no text")
    return out


def main(argv=None) -> int:
    files = (argv if argv is not None else sys.argv[1:])
    if not files:
        print(__doc__)
        return 2
    books = {b["isbn"]: b for b in urunler.catalogue(ROOT)}
    feed = urunler._onix(ROOT)
    saved = json.loads(OUT.read_text(encoding="utf-8")).get("books", {}) if OUT.exists() else {}
    added = 0
    for name in files:
        print(name)
        found = entries(Path(name).read_text(encoding="utf-8"))
        for isbn, paragraphs in found.items():
            if isbn not in books:
                print(f"  {isbn} is not in the catalogue; left out")
                continue
            if feed.get(isbn, {}).get("description"):
                print(f"  {isbn} already has the feed's English; left out")
                continue
            added += isbn not in saved
            saved[isbn] = paragraphs
        print(f"  {len(found)} books")
    OUT.write_text(json.dumps({"books": dict(sorted(saved.items()))}, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    print(f"{added} new, {len(saved)} books translated in all: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
