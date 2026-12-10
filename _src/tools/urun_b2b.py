"""Copy the book list of the /international-catalogue/ page and each book's
details from the group's B2B product XML into _src/content/urunler/b2b.json.

    python _src/tools/urun_b2b.py XML --list LIST.xlsx [--pages DIR]
    python _src/tools/urun_b2b.py XML                     the daily update

XML is the B2B product XML of epsilonyayingrubu.com, its address or a saved copy.
It also carries prices and stock, so neither the file nor its address is kept in
the repository, and only the details below are copied.

LIST.xlsx is the catalogue list exported from the group's system, with a
"Durum" / "Status" column: the books of the list go on the page, each marked
active or inactive (Aktif / Active, Pasif / Inactive) as the list says.
Without a list (the daily update, .github/workflows/update-catalogue.yml), the
books of the XML go on the page, each active or inactive by the XML's stock:
active from ACTIVE_FROM copies ("300+", "1000+" or an exact count), inactive
below; a book whose stock the XML doesn't give keeps its status (a new one is
active). The stock itself is not kept. If the XML has far fewer books than the
page, nothing is written, as the XML is then likely cut short.
Display stands (category "Stand") are left out.

Kept per ISBN: status, title, author, imprint, category, pages, binding, size,
publication date, language, original title and language, translators,
illustrators, editors, the cover's address and the Turkish description, all as
the XML writes them (in Turkish; sitegen/urunler.py puts them into English), and
for a book that came later the day it first did ("added"; the page shows these
books first, the last added on top). The system cuts titles at
50 letters, so for a title that long the book's page on the store is read too
(its title is sometimes whole), once: a book whose title has not changed keeps
what was found then. --pages keeps those pages to reuse next time.

Run it again when the list changes; the file is replaced. Then make the small
covers (tools/urun_kapaklari.py) and rebuild.
"""
import argparse
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "_src"))
sys.path.insert(0, str(ROOT / "_src/tools"))

from sitegen import urunler  # noqa: E402
from urun_onix import fetch_store  # noqa: E402

OUT = ROOT / urunler.B2B
ACTIVE_FROM = 10  # without a list: a book with this many copies in stock or more is active, fewer inactive
MONTHS_TR = ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim",
             "kasım", "aralık"]


def _value(item, tag) -> str:
    """A field's text; the XML writes "'" for an empty one, and "&amp;" for "&"
    in some names even after XML decoding."""
    value = re.sub(r"\s+", " ", html.unescape(item.findtext(tag) or "")).strip()
    return "" if value in ("'", "-", "0") else value


def _names(value: str) -> list:
    return [n.strip() for n in re.split(r"[,;]", value) if n.strip()]


def _size(value: str) -> list:
    """[width, height] in mm from "135X210" or "13,5X21" (cm), or []."""
    match = re.fullmatch(r"([\d.,]+)\s*[xX×*]\s*([\d.,]+)", value)
    if not match:
        return []
    sides = [float(s.replace(",", ".")) for s in match.groups()]
    if all(s < 60 for s in sides):  # centimetres
        sides = [s * 10 for s in sides]
    sides = [round(s) for s in sides]
    return sides if all(50 <= s <= 600 for s in sides) else []


def _date(value: str) -> str:
    """"YYYY-MM" or "YYYY" from "2017-04-25", "Mart 2025" or "2019"."""
    match = re.match(r"(\d{4})-(\d{2})", value)
    if match:
        return f"{match.group(1)}-{match.group(2)}"
    match = re.fullmatch(r"(\w+)\s+(\d{4})", value)
    month = urunler.tr_lower(match.group(1)) if match else ""
    if month in MONTHS_TR:
        return f"{match.group(2)}-{MONTHS_TR.index(month) + 1:02d}"
    match = re.fullmatch(r"\d{4}", value)
    return value if match else ""


def _paragraphs(value: str, title: str) -> list:
    """The book's Turkish description (the XML's "detay") as paragraphs, or []
    when it is empty or only repeats the title."""
    text = html.unescape(re.sub(r"<[^>]+>", "\n", value or "")).replace("\xad", "")
    paragraphs = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\s*\n\s*", text)]
    paragraphs = [p for p in paragraphs if p and p != "'"]
    joined = " ".join(paragraphs)
    return [] if len(joined) < 40 or joined.casefold() == title.casefold() else paragraphs


def read_xml(source: str) -> bytes:
    if re.match(r"https?://", source):
        request = urllib.request.Request(source, headers={"User-Agent": "Mozilla/5.0 (catalogue tool)"})
        with urllib.request.urlopen(request, timeout=300) as response:
            return response.read()
    return Path(source).read_bytes()


def statuses(path: Path) -> dict:
    """{isbn: "active" | "inactive"} from the exported list (.xlsx, read without
    any spreadsheet library: shared strings and the first sheet)."""
    with zipfile.ZipFile(path) as z:
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = z.read("xl/sharedStrings.xml").decode("utf-8")
            strings = [html.unescape(re.sub(r"<[^>]+>", "", s)) for s in re.findall(r"<si>(.*?)</si>", shared, re.S)]
        sheet = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
    rows = {}
    for col, row, attrs, inner in re.findall(r'<c r="([A-Z]+)(\d+)"([^>]*?)(?:/>|>(.*?)</c>)', sheet, re.S):
        if 't="inlineStr"' in attrs:
            value = html.unescape(re.sub(r"<[^>]+>", "", inner or ""))
        else:
            found = re.search(r"<v>(.*?)</v>", inner or "")
            if not found:
                continue
            value = strings[int(found.group(1))] if 't="s"' in attrs else found.group(1)
        rows.setdefault(int(row), {})[col] = value.strip()
    isbn_col = status_col = None
    for row in sorted(rows):
        names = {v.lower(): c for c, v in rows[row].items()}
        isbn_col = names.get("barkod") or names.get("isbn")
        status_col = names.get("durum") or names.get("status")
        if isbn_col and status_col:
            break
    if not (isbn_col and status_col):
        raise SystemExit(f"{path.name}: no Barkod/ISBN and Durum/Status columns found")
    out = {}
    for cells in rows.values():
        isbn, status = cells.get(isbn_col, ""), cells.get(status_col, "").lower()
        if re.fullmatch(r"\d+(\.0)?|\d\.\d+E\+?12", isbn):
            isbn = str(int(float(isbn)))
        if not re.fullmatch(r"\d{13}", isbn):
            continue
        if status.startswith(("aktif", "active")):
            out[isbn] = "active"
        elif status.startswith(("pasif", "inactive")):
            out[isbn] = "inactive"
    return out


def stock_status(item) -> str:
    """"active" or "inactive" from the book's stock in the XML ("300+", "1000+"
    or an exact count, which can be below 0), or "" when the XML gives none."""
    value = (item.findtext("stok") or "").strip().rstrip("+")
    if not re.fullmatch(r"-?\d+", value):
        return ""
    return "active" if int(value) >= ACTIVE_FROM else "inactive"


def record(item) -> dict:
    covers = [u.text.strip() for u in item.findall("resim/resimurl") if (u.text or "").strip()]
    pages = _value(item, "sayfasayisi")
    rec = {
        "title": _value(item, "urunadi"),
        "author": _value(item, "yazar"),
        "imprint": _value(item, "yayinevi"),
        "category": _value(item, "kategori"),
        "pages": int(pages) if pages.isdigit() and int(pages) > 0 else None,
        "binding": _value(item, "ciltbilgisi"),
        "size": _size(_value(item, "boyutlar")),
        "published": _date(_value(item, "BasimTarihi")),
        "language": _value(item, "Dil"),
        "original_title": _value(item, "ozgunadi"),
        "original_language": _value(item, "orjinaldil"),
        "translators": _names(_value(item, "Ceviren")),
        "illustrators": _names(_value(item, "Resimleyen")),
        "editors": _names(_value(item, "editor")),
        "cover": covers[0] if covers else "",
        "description_tr": _paragraphs(item.findtext("detay"), _value(item, "urunadi")),
        # Cut by the system (also when the cut fell on a space, which _value takes off).
        "cut": len(item.findtext("urunadi") or "") >= urunler.CUT_AT,
    }
    return {k: v for k, v in rec.items() if v}


def store_title(isbn: str, cache) -> str:
    page = fetch_store(isbn, cache)
    start = page.find('id="detay"')
    head = re.search(r"<h5>(.*?)</h5>", page[start:start + 3000], re.S) if start >= 0 else None
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", head.group(1)))).strip() if head else ""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("xml", help="the B2B product XML: its address or a saved copy")
    parser.add_argument("--list", type=Path, help="the exported catalogue list (.xlsx); without it the books "
                                                  "keep their status, and a new one is active")
    parser.add_argument("--pages", type=Path, help="folder to keep the store pages in, to reuse them next time")
    args = parser.parse_args(argv)

    before = json.loads(OUT.read_text(encoding="utf-8"))["books"] if OUT.exists() else {}
    root = ET.fromstring(read_xml(args.xml))
    items = {re.sub(r"\D", "", it.findtext("barkod") or ""): it for it in root.iter("stok") if it.find("barkod") is not None}
    if args.list:
        listed = statuses(args.list)
    else:
        listed = {isbn: stock_status(items[isbn]) or before.get(isbn, {}).get("status", "active")
                  for isbn in items if re.fullmatch(r"\d{13}", isbn)}
    books, stands = {}, 0
    for isbn in sorted(set(listed) & set(items)):
        rec = record(items[isbn])
        if rec.get("category", "").strip() == "Stand":
            stands += 1
            continue
        if rec.get("title") and rec.get("imprint"):
            books[isbn] = dict(rec, status=listed[isbn])
    missing = sorted(set(listed) - set(items))
    if not args.list and len(books) < 0.95 * len(before):
        raise SystemExit(f"The XML has {len(books)} books and the page {len(before)}: "
                         f"{OUT.relative_to(ROOT)} is left as it is (is the XML whole?)")

    cut = [isbn for isbn, rec in books.items() if len(rec["title"]) >= urunler.CUT_AT - 6]
    for isbn in [i for i in cut if before.get(i, {}).get("title") == books[i]["title"]]:  # looked up before
        cut.remove(isbn)
        if before[isbn].get("titles"):
            books[isbn]["titles"] = before[isbn]["titles"]
    if cut:
        if args.pages:
            args.pages.mkdir(parents=True, exist_ok=True)
        print(f"{len(cut)} long titles: reading their store pages…")
        with ThreadPoolExecutor(max_workers=2) as pool:  # the store fails under more load
            for isbn, name in zip(cut, pool.map(lambda i: store_title(i, args.pages), cut)):
                if name and name != books[isbn]["title"]:
                    books[isbn]["titles"] = [name]

    # The day a book first came into the catalogue; the page puts these books first.
    today = datetime.now(timezone(timedelta(hours=3))).date().isoformat()  # Istanbul
    for isbn, rec in books.items():
        if before.get(isbn, {}).get("added"):
            rec["added"] = before[isbn]["added"]
        elif before and isbn not in before:
            rec["added"] = today

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"books": books}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    inactive = sum(1 for rec in books.values() if rec["status"] == "inactive")
    print(f"{len(books)} books written to {OUT.relative_to(ROOT)} ({len(books) - inactive} active, "
          f"{inactive} inactive; {stands} display stands left out)")
    for isbn in sorted(set(books) - set(before)):
        print(f"  new: {isbn} {books[isbn]['title']}")
    for isbn in sorted(set(before) - set(books)):
        print(f"  gone: {isbn} {before[isbn]['title']}")
    for status in ("active", "inactive"):
        now = [i for i in books if i in before and before[i].get("status") != status == books[i]["status"]]
        if now:
            print(f"  {len(now)} books are {status} now")
    if missing and args.list:
        print(f"{len(missing)} books of the list are not in the XML: {', '.join(missing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
