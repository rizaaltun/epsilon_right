"""Copy what the international catalogue needs from the group's ONIX 3.0 feed
(the one sent to Nielsen / Gardners) into _src/content/urunler/onix.json.

    python _src/tools/urun_onix.py /path/to/EPSILNONIX20261110.xml
    python _src/tools/urun_onix.py FEED --no-store    without the Turkish descriptions

Run it again whenever a new feed comes; the file is replaced. The feed itself
stays outside the repository.

Kept per ISBN: format, page count, size and weight, publication date, language,
translators / illustrators / editors, and the English and Turkish descriptions.

The feed writes Turkish without Turkish letters ("Hayatta en cok istediginiz
sey") and runs some lines together ("sayesindecocuklari"). So the Turkish
description is taken from the book's page on epsilonyayingrubu.com, found by
ISBN, which carries the same text written properly. When that page has no
description, the feed's text is used if every word in it can be given its
Turkish letters from words seen on the store pages; otherwise the book gets no
Turkish description. A contributor's name gets its Turkish letters back when
the same person is an author in the /satis/ catalogue.
"""
import argparse
import collections
import difflib
import html
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "_src"))

from sitegen import jslit, urunler  # noqa: E402

OUT = ROOT / "_src/content/urunler/onix.json"
NS = "{http://ns.editeur.org/onix/3.0/reference}"
ROLES = {"B06": "translators", "A12": "illustrators", "B01": "editors"}
_FOLD = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiuCGIOSUAIU")
STORE_PAGE = "https://www.epsilonyayingrubu.com/Istem/Urun/Detay.aspx?Barcode={isbn}"
MIN_STORE_TEXT = 150  # shorter store "descriptions" are only the title or the imprint
URLS = re.compile(r"https?://\S+|www\.\S+")
WORD = re.compile(r"[^\W\d_]+")
CAN_CHANGE = re.compile(r"[cgiosuaCGIOSUA]")  # letters the feed may have written for ç ğ ı ö ş ü â


def text(el, path):
    found = el.find(_ns(path))
    return (found.text or "").strip() if found is not None else ""


def _ns(path: str) -> str:
    return "/".join(part if part in (".", "") else NS + part for part in path.split("/"))


def _satis_books() -> list:
    """Every book in the /satis/ bundle (titles and authors are spelt properly there)."""
    bundle = (ROOT / urunler.BUNDLE).read_text(encoding="utf-8")
    books = []
    for match in urunler._LIST_START.finditer(bundle):
        try:
            value, _ = jslit.parse_at(bundle, match.start())
        except (ValueError, IndexError):
            continue
        books += [b for b in value if isinstance(b, dict)]
    return books


def _known_names() -> list:
    """Every correctly spelt person name we have: /satis/ and site authors."""
    names = []
    for book in _satis_books():
        names += str(book.get("author") or "").split(",")
    for path in (ROOT / "_src/content/authors").glob("*.json"):
        names.append(json.loads(path.read_text(encoding="utf-8")).get("name") or "")
    return [re.sub(r"\s+", " ", n).strip() for n in names if n and n.strip()]


def _key(word: str) -> str:
    return word.translate(_FOLD).lower()


def _tr_lower(word: str) -> str:
    return word.replace("İ", "i").replace("I", "ı").lower()


def _with_case(spelling: str, like: str) -> str:
    """spelling (lower case) written in the case of the feed's word."""
    if like.isupper() and len(like) > 1:
        return spelling.replace("i", "İ").replace("ı", "I").upper()
    if like[:1].isupper():
        return {"i": "İ", "ı": "I"}.get(spelling[:1], spelling[:1].upper()) + spelling[1:]
    return spelling


def fetch_store(isbn: str, cache) -> str:
    """The book's page on the group's store, or "" when there is none. The store
    answers some requests with an error page, so each is tried a few times."""
    saved = cache / f"{isbn}.html" if cache else None
    if saved and saved.exists():
        return saved.read_text(encoding="utf-8", errors="replace")
    request = urllib.request.Request(STORE_PAGE.format(isbn=isbn),
                                     headers={"User-Agent": "Mozilla/5.0 (catalogue feed tool)"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                page = response.read(3_000_000).decode("utf-8", errors="replace")
        except Exception:  # try again
            page = ""
        if 'id="detay"' in page or ("<html" in page and len(page) > 10000):
            if saved:
                saved.write_text(page, encoding="utf-8")
            return page
        time.sleep(1.5 * (attempt + 1))
    return ""


def store_parts(page: str, title: str) -> tuple:
    """(title, description paragraphs) on a store page, or ("", []) unless the
    page is for this book (its title matches the feed's)."""
    start = page.find('id="detay"')
    if start < 0:
        return "", []
    head = re.search(r"<h5>(.*?)</h5>\s*<span>(.*?)</span>", page[start:start + 3000], re.S)
    if not head:
        return "", []
    name, author = (re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", g))).strip() for g in head.groups())
    # The store adds "(Karton Kapak)" or the series to a title, the feed shortens some.
    words = [{_key(w) for w in WORD.findall(re.sub(r"\(.*?\)", " ", t))} for t in (name, title)]
    fewer = min(words, key=len)
    if not fewer or len(words[0] & words[1]) < 0.6 * len(fewer):
        return "", []
    body_start = start + head.end()
    body_end = page.find('<div class="col-', body_start)
    block = re.sub(r"\s+", " ", page[body_start:body_end if body_end > 0 else body_start + 30000])
    block = re.sub(r"(?i)</p>|<br\s*/?>|</div>|</li>|</h\d>", "\n", block)
    block = html.unescape(re.sub(r"<[^>]+>", "", block)).replace("\xa0", " ").replace("´", "'")
    lines = [re.sub(r'^(["“])\s+', r"\1", re.sub(r"\s+", " ", URLS.sub("", line)).strip()) for line in block.split("\n")]
    lines = [line for line in lines if re.search(r"\w", line)]
    # Some pages repeat the title and the author above the text.
    bare = {_key(name), _key(re.sub(r"\s*\(.*?\)\s*$", "", name)), _key(author), _key(title)}
    while lines and _key(lines[0]) in bare:
        lines.pop(0)
    # A line break in the middle of a sentence is not a new paragraph.
    joined = []
    for line in lines:
        if joined and not re.search(r"[.!?…:;\"”»)'’]$", joined[-1]) and re.match(r"[a-zçğıöşü]", line):
            joined[-1] += " " + line
        else:
            joined.append(line)
    return name, joined


class Respeller:
    """Gives the feed's Turkish text its letters back, word by word, from the
    spellings seen in properly written text. Returns None when any word that
    could need Turkish letters is unknown or has no clear spelling."""

    def __init__(self, texts):
        self.seen = collections.defaultdict(collections.Counter)
        for text in texts:
            for word in WORD.findall(text):
                self.seen[_key(word)][_tr_lower(word)] += 1

    def __call__(self, text: str, strict: bool = True):
        """strict=False keeps an unclear word as the feed has it instead."""
        parts = re.split(r"([^\W\d_]+)", text)
        for i in range(1, len(parts), 2):
            word = parts[i]
            if not CAN_CHANGE.search(word):
                continue
            options = self.seen.get(_key(word))
            spelling, count = options.most_common(1)[0] if options else ("", 0)
            if not options or count < 0.9 * sum(options.values()):
                if strict:
                    return None
                continue
            parts[i] = _with_case(spelling, word)
        return "".join(parts)


class Speller:
    """Puts the Turkish letters back into a name the feed wrote without them.

    A whole name we know is used as it is. Otherwise each word is looked up
    among the words of known names; the name changes only when every word is
    either already a known spelling or has exactly one known spelling with
    Turkish letters. Anything uncertain stays as the feed has it."""

    def __init__(self, known, from_feed):
        self.full, self.words, self.exact = {}, {}, set()
        for name in known:
            self.full.setdefault(name.translate(_FOLD).casefold(), name)
            for word in name.split(" "):
                self.exact.add(word)
                self.words.setdefault(word.translate(_FOLD).casefold(), set()).add(word)
        # The feed's own names are only trusted for the words that do have Turkish letters.
        for name in from_feed:
            for word in name.split(" "):
                if re.search(r"[çğıöşüÇĞİÖŞÜ]", word):
                    self.exact.add(word)
                    self.words.setdefault(word.translate(_FOLD).casefold(), set()).add(word)

    def __call__(self, name: str) -> str:
        if name.translate(_FOLD).casefold() in self.full:
            return self.full[name.translate(_FOLD).casefold()]
        out = []
        for word in name.split(" "):
            if not re.search(r"[A-Za-z]", word):
                out.append(word)
                continue
            options = self.words.get(word.translate(_FOLD).casefold(), set())
            if len(options) != 1:  # unknown, or known in more than one spelling
                return name
            out.append(next(iter(options)))
        return " ".join(out)


def paragraphs(raw: str) -> list:
    return [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", raw or "") if p.strip()]


def product(p, spell) -> dict:
    out = {}
    form = text(p, ".//DescriptiveDetail/ProductForm")
    if form:
        out["form"] = form
    pages = text(p, ".//DescriptiveDetail/Extent/ExtentValue")
    if pages.isdigit() and int(pages) > 0:
        out["pages"] = int(pages)
    for m in p.iter(NS + "Measure"):
        kind, value, unit = text(m, "MeasureType"), text(m, "Measurement"), text(m, "MeasureUnitCode")
        key = {"01": "height", "02": "width", "03": "thickness", "08": "weight"}.get(kind)
        if key and value and unit in ("mm", "gr"):
            out[key] = int(float(value))
    date = text(p, ".//PublishingDetail/PublishingDate/Date")
    if re.fullmatch(r"\d{8}", date):
        out["published"] = f"{date[:4]}-{date[4:6]}"
    language = text(p, ".//DescriptiveDetail/Language/LanguageCode")
    if language:
        out["language"] = language
    for c in p.iter(NS + "Contributor"):
        key = ROLES.get(text(c, "ContributorRole"))
        name = re.sub(r"\s+", " ", text(c, "PersonName")).strip()
        if key and name:
            name = spell(name)
            if name not in out.setdefault(key, []):
                out[key].append(name)
    texts = {}
    for tc in p.iter(NS + "TextContent"):
        for t in tc.iter(NS + "Text"):
            texts[(text(tc, "TextType"), t.get("language"))] = t.text or ""
    description = paragraphs(URLS.sub("", texts.get(("03", "eng")) or texts.get(("02", "eng")) or ""))
    if description:
        out["description"] = description
    # Used by main() to find the Turkish description; not written out.
    out["_tr"] = URLS.sub("", texts.get(("03", "tur")) or texts.get(("02", "tur")) or "")
    out["_title"] = text(p, ".//DescriptiveDetail/TitleDetail/TitleElement/TitleText")
    subtitle = text(p, ".//DescriptiveDetail/TitleDetail/TitleElement/Subtitle")
    out["_full_title"] = out["_title"] + (f" - {subtitle}" if subtitle else "")
    return out


def add_turkish(records: dict, cache) -> collections.Counter:
    """Fill in each book's "description_tr" (see the module docstring), and
    "titles": the book's title on the store and the feed's full title with its
    Turkish letters put back where they are clear. The /satis/ titles are cut
    at 50 letters; the catalogue finishes a cut one from these."""
    isbns = [isbn for isbn, r in records.items() if r["_tr"]]
    with ThreadPoolExecutor(max_workers=2) as pool:
        pages = dict(zip(isbns, pool.map(lambda isbn: fetch_store(isbn, cache), isbns)))
    parts = {isbn: store_parts(pages[isbn], records[isbn]["_title"]) for isbn in isbns}
    store = {isbn: lines for isbn, (_, lines) in parts.items()}
    spell = Respeller([" ".join(lines) for lines in store.values()]
                      + [name for name, _ in parts.values()]
                      + [f"{b.get('title') or ''} {b.get('author') or ''}" for b in _satis_books()])
    for isbn in isbns:
        titles = [parts[isbn][0], spell(records[isbn]["_full_title"], strict=False)]
        records[isbn]["titles"] = list(dict.fromkeys(t for t in titles if t))
    tally = collections.Counter()
    for isbn in isbns:
        record, lines = records[isbn], store[isbn]
        if len(" ".join(lines)) >= MIN_STORE_TEXT:
            record["description_tr"] = lines
            same = difflib.SequenceMatcher(None, [_key(w) for w in WORD.findall(record["_tr"])],
                                           [_key(w) for w in WORD.findall(" ".join(lines))], autojunk=False)
            tally["store, same text as the feed" if same.ratio() >= 0.85 else "store, text differs from the feed"] += 1
            continue
        respelt = spell(record["_tr"])
        if respelt:
            record["description_tr"] = paragraphs(respelt)
            tally["feed, letters put back"] += 1
        else:
            tally["none (no store text, feed text unclear)"] += 1
    return tally


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("feed", type=Path, help="the ONIX 3.0 feed (.xml)")
    parser.add_argument("--no-store", action="store_true", help="leave out the Turkish descriptions")
    parser.add_argument("--pages", type=Path, help="folder to keep the store pages in, to reuse them next time")
    args = parser.parse_args(argv)
    root = ET.parse(args.feed).getroot()
    if root.tag != NS + "ONIXMessage":
        print("not an ONIX 3.0 reference-tag file")
        return 1
    feed_names = [re.sub(r"\s+", " ", text(c, "PersonName")).strip() for c in root.iter(NS + "Contributor")]
    spell = Speller(_known_names(), feed_names)
    records = {}
    for p in root.iter(NS + "Product"):
        isbn = next((text(i, "IDValue") for i in p.iter(NS + "ProductIdentifier")
                     if text(i, "ProductIDType") == "15"), "")
        if re.fullmatch(r"\d{13}", isbn):
            records[isbn] = product(p, spell)
    if not args.no_store:
        if args.pages:
            args.pages.mkdir(parents=True, exist_ok=True)
        print("Turkish descriptions (from the store pages, a few minutes):")
        for source, n in sorted(add_turkish(records, args.pages).items()):
            print(f"  {n:4}  {source}")
    for record in records.values():
        for key in ("_tr", "_title", "_full_title"):
            record.pop(key, None)
    sent = text(root, "Header/SentDateTime")[:8]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"feed": args.feed.name, "sent": sent, "books": dict(sorted(records.items()))},
                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    books = urunler.catalogue(ROOT)
    covered = sum(1 for b in books or [] if b["isbn"] in records)
    turkish = sum(1 for b in books or [] if records.get(b["isbn"], {}).get("description_tr"))
    print(f"{len(records)} books written to {OUT.relative_to(ROOT)}; "
          f"{covered} of {len(books or [])} catalogue books are in the feed, {turkish} with a Turkish description")
    return 0


if __name__ == "__main__":
    sys.exit(main())
