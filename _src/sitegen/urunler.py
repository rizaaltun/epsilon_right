"""The catalogue (/international-catalogue/), in English: every book of the
group's imprints, with its cover, grouped by imprint. A cap on each cover says
whether the book is active or inactive. A click on a book opens a small card
with its details. A small search box narrows the list; no country picker: it is a catalogue to
browse. The logo at the top leads to the site's home page.

The list and the classic details (author, imprint, category, binding, pages,
size, publication date, language, original title, translators, illustrators,
editors, cover) come from the group's B2B product XML, copied into
content/urunler/b2b.json by _src/tools/urun_b2b.py together with each book's
status from the group's list. The Turkish values are put into English here
(CATEGORIES, BINDINGS, LANGUAGE_NAMES).

For the books in the group's ONIX feed (content/urunler/onix.json, written by
_src/tools/urun_onix.py) the feed's format, size, weight and date are used
instead, and the card also has the description in English and Turkish. A book
the feed has no English for gets the English translated from its Turkish
description (content/urunler/translations.json, tools/urun_ceviri.py) when there
is one. When a title is also on this site (same ISBN), its English title is shown.

Covers: assets/images/urunler/<isbn>.webp thumbnails when they exist (made by
_src/tools/urun_kapaklari.py), otherwise the cover on epsilonyayingrubu.com.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

from . import seo, xlsx
from .html import esc

PATH = "international-catalogue/"
LIST_FILE = PATH + "epsilon-publishing-group-catalogue.xlsx"  # the whole list, to download
BUNDLE = "satis/assets/app.js"  # read by tools/urun_onix.py for correctly spelt names
B2B = "_src/content/urunler/b2b.json"
THUMBS = "assets/images/urunler"
LOGOS = "assets/images/imprints"  # <imprint slug>.webp, made by tools/urun_logolari.py
# The group's order of its imprints: the logos in the strip and the tabs;
# an imprint not in it comes after them.
LOGO_ORDER = ["epsilon-yayinevi", "nemesis-kitap", "okuyan-us-yayinlari", "kafka-kitap", "barometre", "diplomat",
              "nora-kitap", "serenad-yayinevi", "ucan-fil-yayinlari", "masalperest", "okuyan-koala", "senpai"]
ONIX = "_src/content/urunler/onix.json"
# {"books": {isbn: [paragraphs]}}: English descriptions translated from the Turkish ones
# (tools/urun_ceviri.py), for the books the feed has no English for
TRANSLATIONS = "_src/content/urunler/translations.json"
TITLES = "_src/content/urunler/titles.json"  # {isbn: title} chosen by hand, used as they are
LOGO = "assets/images/epg-logo-en-white.svg"
FORMATS = {"BB": "Hardback", "BC": "Paperback", "BE": "Spiral bound", "BH": "Board book", "BA": "Book"}
LANGUAGES = {"tur": "Turkish", "eng": "English"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
STORE_COVER = "https://www.epsilonyayingrubu.com/Icerik/Gorsel/Urun/{isbn}.jpg"
HERE = Path(__file__).resolve().parent

# The B2B XML's bindings. Paper names typed into the binding field are left out ("").
BINDINGS = {
    "Karton Kapak": "Paperback", "Amerikan": "Paperback", "Amerikan Cilt": "Paperback",
    "İplik - Amerikan": "Paperback, sewn", "İplik – Amerikan": "Paperback, sewn",
    "Kulaklı Karton Kapak": "Paperback with flaps", "Kulaklı Amerikan": "Paperback with flaps",
    "Kutulu Karton Kapak": "Paperback, boxed", "Fleksi Kapak": "Flexibound",
    "Sert Kapak": "Hardback", "Ciltli": "Hardback", "Şömizli Sert Kapak": "Hardback with dust jacket",
    "Board Book": "Board book", "Spiralli Kapak": "Spiral bound", "Tel Dikiş": "Saddle-stitched",
    "A Bristol 230 gr.": "", "A Bristol 230 gr": "", "Mat Kuşe 350 gr.": "", "Snowbright 55gr": "",
}
LANGUAGE_NAMES = {
    "Türkçe": "Turkish", "İngilizce": "English", "Türkçe - İngilizce": "Turkish & English",
    "Fransızca": "French", "Almanca": "German", "İtalyanca": "Italian", "İspanyolca": "Spanish",
    "Fince": "Finnish", "Tatarca": "Tatar", "Korece": "Korean", "Japonca": "Japanese",
    "Osmanlıca": "Ottoman Turkish",
}
AUTHOR_WORDS = {"Kolektif": "Various authors", "Anonim": "Anonymous", "Yazar Yok": ""}

# The catalogue's Turkish categories in English. An empty value leaves the tag out
# (sales campaigns and series names, which aren't categories). A category missing
# here is left out too, with a warning in the build output so it can be added.
CATEGORIES = {
    "Roman": "Fiction", "Türk Roman": "Turkish Fiction", "Aşk Romanları": "Romance",
    "Tarihi Roman": "Historical Fiction", "Polisiye / Gerilim": "Crime & Thriller", "Gerilim": "Thriller",
    "Gerilim/Korku": "Thriller & Horror", "Korku": "Horror", "Fantastik": "Fantasy", "Bilim Kurgu": "Science Fiction",
    "Bilim Kurgu / Fantastik": "Science Fiction & Fantasy", "Öykü": "Short Stories", "Şiir": "Poetry",
    "Deneme": "Essays", "Tiyatro": "Drama", "Edebiyat": "Literature", "Edebiyat İnceleme": "Literary Criticism",
    "Mizah": "Humour", "Çizgi Roman": "Comics & Graphic Novels", "Manga": "Manga",
    "Gençlik": "Young Adult", "Çocuk": "Children's", "Okul Öncesi": "Preschool",
    "Uçan Fil Boardbook": "Board Books", "Masalperest Boardbook": "Board Books",
    "Okuyan Koala Board Book": "Board Books",
    "Psikoloji": "Psychology", "Psikiyatri": "Psychiatry", "Kişisel Gelişim": "Self-Help", "Sağlık": "Health",
    "Beslenme": "Nutrition", "Annelik/Bebek Bakım/Eğitim": "Parenting", "Anne-Baba / Ebeveyn": "Parenting",
    "Felsefe": "Philosophy", "Tarih": "History", "Sosyoloji": "Sociology", "Bilim": "Science",
    "Araştırma /İnceleme": "Non-Fiction", "Kurgu Dışı": "Non-Fiction", "Ekonomi / Yönetim": "Business & Economics",
    "Anı": "Memoir", "Biyografi / Otobiyografi": "Biography & Autobiography", "Sanat": "Art",
    "İllüstrasyon": "Illustration", "Sinema": "Film", "Müzik": "Music", "Mitoloji": "Mythology",
    "Popüler Kültür": "Popular Culture", "Yeme / İçme": "Food & Drink", "Yemek": "Cookery", "Hobi": "Hobbies",
    "Yan Boyama": "Sprayed Edges Edition", "Board Book": "Board Books",
    "Polisiye/Gizem": "Crime & Mystery", "Medya/İletişim": "Media & Communication", "Gezi": "Travel",
    "Siyaset": "Politics", "Teknoloji": "Technology", "Sanat Tarihi": "Art History",
    "Kategori Yok": "", "Sömestr": "", "8 Mart Kitapları": "", "Yılbaşı Kitapları": "",
    "SETLER": "", "Saftirik": "",
    "Hayatı Anlamak Serisi": "", "Nihan Kaya Üçleme": "", "Odyssey Kitapları": "", "Warcraft Serisi": "",
    "Briar Kampüsü Serisi": "", "Okuyan Us": "", "Hareketli Liste": "",
}
_AGES = [(re.compile(r"(\d+)\s*-\s*(\d+)\s*Yaş"), "Ages {0}–{1}"),
         (re.compile(r"(\d+)\s*Yaş Üstü"), "Ages {0}+"),
         (re.compile(r"(\d+)\s*\+"), "Ages {0}+")]

_LIST_START = re.compile(r'\[\{isbn:"\d{13}"')  # the book list in the /satis/ bundle
_ORDER = "0123456789aâbcçdefgğhıiîjklmnoöpqrsştuûüvwxyz"
_ASCII = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiuCGIOSUAIU")
_warned = set()


def catalogue(root: Path) -> list:
    """The page's books: every book in content/urunler/b2b.json (written by
    tools/urun_b2b.py from the group's B2B XML and list), each a dict with isbn,
    status (active / inactive), title, author, brand (the imprint), category,
    pages, cover and the other details the XML gives. [] when the file is missing."""
    path = root / B2B
    if not path.exists():
        return []
    books = []
    for isbn, rec in json.loads(path.read_text(encoding="utf-8")).get("books", {}).items():
        if re.fullmatch(r"\d{13}", isbn) and rec.get("title") and rec.get("imprint"):
            books.append(dict(rec, isbn=isbn, brand=rec["imprint"]))
    return books


def tr_lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def _clean(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


CUT_AT = 50  # the group's system cuts titles here
FIRST = 200  # cards in the page itself; the script adds the rest as the reader scrolls (urunler.js)
_TITLE_FOLD = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ’‘", "cgiosuaiuCGIOSUAIU''")
_BINDING = re.compile(r"\s*(?:-\s*|\(\s*)(Sert|Karton)\s+(k\w*)\)?$", re.I)
_SMALL_WORDS = {"ve", "ile", "veya", "ya", "da", "de", "ki", "mi", "mı", "mu", "mü"}
_ACRONYMS = {"EMDR", "ABD", "DNA", "NLP", "DEHB", "OKB", "ADHD", "TED"}


def _tidy_title(title: str) -> str:
    """A title typed in capitals ("AİLE ÇEVRESİ") written like the others."""
    letters = re.sub(r"[\W\d_]", "", title)
    if len(letters) < 4 or not letters.isupper():
        return title
    words = []
    for i, (word, upper) in enumerate(zip(tr_lower(title).split(" "), title.split(" "))):
        if re.sub(r"\W", "", upper) in _ACRONYMS:
            words.append(upper)
            continue
        if i and word in _SMALL_WORDS:
            words.append(word)
            continue
        m = re.match(r"(\W*)(\w)(.*)", word)
        words.append(m.group(1) + {"i": "İ", "ı": "I"}.get(m.group(2), m.group(2).upper()) + m.group(3) if m else word)
    return " ".join(words)


def _full_title(title: str, sources: list, cut: bool = False) -> str:
    """A title cut short ("…Kapitalizmin Kısa Tar") finished from the book's
    title on the store or in the feed (tools/urun_b2b.py and urun_onix.py keep them).
    A cut "(Sert K" becomes "(Sert Kapak)". A title cut at the limit that no
    source has in full ends with "…"."""
    if len(title) < CUT_AT - 6:
        return title
    tail = title.translate(_TITLE_FOLD).lower()[-14:]
    whole = False  # a source that ends where the title ends, and isn't cut itself
    for source in sources:
        source = _clean(source)
        folded = source.translate(_TITLE_FOLD).lower()
        at = folded.find(tail)
        if at < 0 or folded.find(tail, at + 1) >= 0:
            continue
        if source[at + len(tail):].strip():
            return title + source[at + len(tail):]
        whole = whole or len(source) < CUT_AT - 1
    if whole:
        return title
    binding = _BINDING.search(title)
    if binding and "kapak".startswith(binding.group(2).lower()):
        return f"{title[:binding.start()].rstrip()} ({binding.group(1).capitalize()} Kapak)"
    if (cut or len(title) >= CUT_AT) and not re.search(r"[).?!…]$", title):
        return title.rstrip(" -–:,") + "…"
    return title


def _authors(value) -> str:
    names = (AUTHOR_WORDS.get(_clean(a), _clean(a)) for a in str(value or "").split(","))
    return ", ".join(dict.fromkeys(n for n in names if n))


def _english(table: dict, value: str, what: str) -> str:
    value = _clean(value)
    if not value or value in table:
        return table.get(value, "")
    if (what, value) not in _warned:
        _warned.add((what, value))
        print(f"warning: catalogue {what} {value!r} has no English name in sitegen/urunler.py; left out",
              file=sys.stderr)
    return ""


def _category(name: str) -> str:
    if name in CATEGORIES:
        return CATEGORIES[name]
    for pattern, label in _AGES:
        match = pattern.fullmatch(name)
        if match:
            return label.format(*match.groups())
    if name not in _warned:
        _warned.add(name)
        print(f"warning: /urunler/ category {name!r} has no English name in sitegen/urunler.py; left out",
              file=sys.stderr)
    return ""


def _categories(value) -> str:
    parts = (_category(_clean(c)) for c in str(value or "").split(",") if _clean(c))
    return " · ".join(dict.fromkeys(p for p in parts if p))


def _sort_key(title: str) -> list:
    """Turkish alphabetical order (ç after c, ı before i …), ignoring punctuation."""
    low = title.replace("I", "ı").replace("İ", "i").lower()
    return [_ORDER.index(c) if c in _ORDER else (-1 if c.isspace() else 200 + ord(c))
            for c in low if c in _ORDER or c.isspace() or c.isalpha()]


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.translate(_ASCII).lower()).strip("-")


def _webp_size(path: Path) -> tuple:
    """(width, height) of a WebP picture, read from its header."""
    head = path.read_bytes()[:30]
    kind = head[12:16]
    if kind == b"VP8X":
        return 1 + int.from_bytes(head[24:27], "little"), 1 + int.from_bytes(head[27:30], "little")
    if kind == b"VP8L":
        bits = int.from_bytes(head[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    return int.from_bytes(head[26:28], "little") & 0x3FFF, int.from_bytes(head[28:30], "little") & 0x3FFF


def _strip(root: Path, names: list) -> str:
    """The imprints' logos moving across the page; a logo opens its imprint's tab.
    The set is there three times, so the strip never runs out on a wide screen;
    only the first is read out and reached with the keyboard."""
    def mark(name, copy):
        slug = _slug(name)
        path = root / LOGOS / f"{slug}.webp"
        if path.exists():
            w, h = _webp_size(path)
            inner = f'<img src="/{LOGOS}/{slug}.webp" alt="" width="{w // 2}" height="{h // 2}">'
        else:
            inner = f'<span class="nm">{esc(name)}</span>'
        attrs = ' tabindex="-1"' if copy else f' aria-label="{esc(name)}"'
        return f'<button class="mark" type="button" data-pub="{slug}"{attrs}>{inner}</button>'
    hide = ' aria-hidden="true"'
    sets = [f'<div class="set"{hide if copy else ""}>{"".join(mark(n, copy) for n in names)}</div>'
            for copy in (False, True, True)]
    return f'<div class="marks" role="group" aria-label="Imprint logos"><div class="track">{"".join(sets)}</div></div>\n'


def _see_through(path: Path) -> bool:
    """Whether a WebP has transparency: the cover tool makes a 3D mock-up's white
    background transparent, and such a picture brings its own shadow."""
    head = path.read_bytes()[:64]
    return head[12:16] == b"VP8X" and bool(head[20] & 0x10) or b"ALPH" in head


def _cover(book: dict, thumbs: set) -> str:
    isbn = book["isbn"]
    if isbn in thumbs:
        return f"/{THUMBS}/{isbn}.webp"
    cover = book.get("cover")
    if not cover:
        return ""
    return cover if re.match(r"https?://", cover) else STORE_COVER.format(isbn=isbn)


def _onix(root: Path) -> dict:
    path = root / ONIX
    return json.loads(path.read_text(encoding="utf-8")).get("books", {}) if path.exists() else {}


def _translations(root: Path) -> dict:
    path = root / TRANSLATIONS
    return json.loads(path.read_text(encoding="utf-8")).get("books", {}) if path.exists() else {}


def _size(feed: dict) -> str:
    sides = [feed.get("width"), feed.get("height")]
    if not all(sides):
        return ""
    if feed.get("thickness"):
        sides.append(feed["thickness"])
    return " × ".join(str(s) for s in sides) + " mm"


_GLUED = re.compile(r"(?<=[a-zçğıöşü][.!?…])(?=[A-ZÇĞİÖŞÜ][a-zçğıöşü])")

# The B2B texts often end with the book's künye ("Hamur Tipi : 2. HamurSayfa Sayısı :
# 142Ebat : 13,5 x 21"), which the card shows anyway; the translations carry it over
# ("Paper type: 2nd grade. Pages: 142. Size: 13.5 x 21"). Labels, in both languages:
KUNYE_TR = ["İnce Kapak", "Hamur Tipi", "Kağıt Bilgisi", "Kâğıt Bilgisi", "Kağıt Cinsi", "Kâğıt Cinsi", "Kağıt",
            "Kâğıt", "Sayfa Sayısı", "Sayfa", "Ebat", "Kitap Boyutları", "Boyut", "ISBN No", "ISBN", "Barkod No",
            "BARKOD No", "Barkod no", "Barkod", "Bandrol", "Basım Tarihi", "Basım Bilgisi", "Basım Yeri", "Basım No",
            "Baskı Sayısı", "İlk Baskı Yılı", "Baskı Yılı", "Çıkış Tarihi", "Çıkış tarihi", "Yayın Tarihi",
            "Orijinal Dili", "Orijinal Dil", "Orijinal Adı", "Orijinal Ad", "Orjinal Adı", "Dili", "Dil", "Yayınevi",
            "Yazar", "Editör", "Yayıma Hazırlayan", "Yayına Hazırlayan", "Çeviren", "Çevirmen", "Resimleyen", "Çizer",
            "Türü", "Cilt Bilgisi", "Cilt Tipi", "Ciltli", "Kapak", "Medya Cinsi", "Fiyat"]
KUNYE_EN = ["Paper type", "Paper", "Pages", "Page count", "Number of pages", "Size", "Dimensions", "Book dimensions",
            "Book size", "ISBN No", "ISBN", "Barcode No", "Barcode", "Banderole", "Publication date", "Printing date",
            "Print date", "Release date", "Edition", "Printing", "Print run", "First published", "First edition",
            "Year of publication", "Year of first printing", "Language", "Original language", "Original title",
            "Publisher", "Author", "Editor", "Editors", "Edited by", "Translator", "Translated by", "Translation",
            "Translated from the English by", "Illustrator", "Illustrated by", "Genre", "Binding", "Cover",
            "Media type", "Price", "Prepared for publication by", "Place of printing"]


def _labels(labels: list, flags=0):
    alt = "|".join(re.escape(label) for label in sorted(labels, key=len, reverse=True))
    # at the start, after a space or a mark, or glued to the text before it ("HamurSayfa Sayısı :")
    return re.compile(rf"(?:^|(?<=[^\wçğıöşüÇĞİÖŞÜ]|[a-zçğıöşü0-9.)]))(?:{alt})(?:\s*\([^)]*\))?\s*:", flags)


_KUNYE = {
    "tr": (_labels(KUNYE_TR),
           # the same künye without colons ("Dil Türkçe Kâğıt Cinsi 1. Hamur …")
           re.compile(r"\s*\bDil (?:Türkçe|İngilizce) Kâğıt Cinsi\b.*$"),
           re.compile(r"\s*\((?:Tanıtım Bülteninden|Arka Kapak(?:tan)?)\)\s*$")),
    "en": (_labels(KUNYE_EN, re.I),  # the feed's English writes "Paper Type", "Page Count"
           re.compile(r"^\s*(?:Hardback|Paperback)\.?\s*$"),
           re.compile(r"\s*\(From the (?:publisher'?s blurb|promotional bulletin|press release)\)"
                      r"(?:\s*(?:Hardback|Paperback)\.?)?\s*$", re.I)),
}


def _without_kunye(paragraphs: list, language: str) -> list:
    """The paragraphs without the künye at their end: cut at the first label
    that has another label after it, or that ends the paragraph within 80
    letters; "(Tanıtım Bülteninden)" before it goes too."""
    labels, bare, blurb = _KUNYE[language]
    out = []
    for p in paragraphs:
        cut = next((m.start() for m in labels.finditer(p)
                    if len(labels.findall(p, m.start())) >= 2 or len(p) - m.start() <= 80), None)
        if cut is not None:
            p = p[:cut]
        p = blurb.sub("", bare.sub("", p)).strip()
        if p:
            out.append(p)
    return out


def _texts(books: list, feed_books: dict, translated: dict = None) -> dict:
    """{isbn: {"en": [...], "tr": [...]}}: the description paragraphs. English
    from the feed, else translated from the Turkish (content/urunler/translations.json);
    Turkish from the feed (written properly, see tools/urun_onix.py, and in
    paragraphs), else from the B2B XML. The group's texts often lost the line
    break between two sentences ("yolu var.Lyra"); a space goes back there. The
    künye at the end of a text is left out (_without_kunye), and a Turkish
    text that is then only the book's title is no description."""
    out = {}
    for book in books:
        feed = feed_books.get(book["isbn"], {})
        turkish = feed.get("description_tr") or book.get("description_tr") or []
        english = feed.get("description") or (translated or {}).get(book["isbn"]) or []
        turkish = _without_kunye([_GLUED.sub(" ", _clean(p)) for p in turkish if _clean(p)], "tr")
        if tr_lower(" ".join(turkish)).rstrip(" .") == tr_lower(_clean(book["title"])):
            turkish = []
        texts = {"en": _without_kunye([_clean(p) for p in english if _clean(p)], "en"), "tr": turkish}
        texts = {k: v for k, v in texts.items() if v}
        if texts:
            out[book["isbn"]] = texts
    return dict(sorted(out.items()))


def _details(ctx, books: list, feed_books: dict) -> dict:
    """{isbn: the card's details}. Keys are short because every book has them:
    t English title, c category, f format, p pages, s size, w weight,
    pd publication date, l language, ot original title, ol original language,
    tr translators, il illustrators, ed editors. The feed's format, size and
    weight come first, the B2B date; names come from the B2B XML, which spells them
    with their Turkish letters. The descriptions are in a file of their own (_texts)."""
    site = {}
    for site_book in ctx.books.values():
        isbn = re.sub(r"\D", "", str(site_book.get("isbn") or ""))
        if isbn:
            site[isbn] = site_book
    out = {}
    for book in books:
        isbn, feed, own = book["isbn"], feed_books.get(book["isbn"], {}), site.get(book["isbn"], {})
        card = {}
        title = _clean(own.get("english_title"))
        if title and title != _clean(own.get("title")):
            card["t"] = title
        card["c"] = _categories(book.get("category"))
        card["f"] = FORMATS.get(feed.get("form"), "") or _english(BINDINGS, book.get("binding"), "binding")
        pages = feed.get("pages") or book.get("pages")
        card["p"] = str(pages) if isinstance(pages, int) and pages > 0 else ""
        sides = book.get("size") or []
        card["s"] = _size(feed) or (" × ".join(str(s) for s in sides) + " mm" if len(sides) == 2 else "")
        card["w"] = f'{feed["weight"]} g' if feed.get("weight") else ""
        # The B2B date, which the page is sorted by; the feed's only when B2B has none.
        year, _, month = str(book.get("published") or feed.get("published") or "").partition("-")
        card["pd"] = f"{MONTHS[int(month) - 1]} {year}" if month.isdigit() and 1 <= int(month) <= 12 else year
        language = _english(LANGUAGE_NAMES, book.get("language"), "language")
        card["l"] = LANGUAGES.get(feed.get("language"), "") or language
        original = _clean(book.get("original_title"))
        card["ot"] = original if original and original.casefold() != _clean(book["title"]).casefold() else ""
        original_language = _english(LANGUAGE_NAMES, book.get("original_language"), "language")
        card["ol"] = original_language if original_language not in ("", card["l"]) else ""
        card["tr"] = book.get("translators") or feed.get("translators") or []
        card["il"] = book.get("illustrators") or feed.get("illustrators") or []
        card["ed"] = book.get("editors") or feed.get("editors") or []
        out[isbn] = {k: v for k, v in card.items() if v}
    return dict(sorted(out.items()))


def _card(book: dict, thumbs: dict) -> str:
    title = _clean(book["title"])
    cover = _cover(book, thumbs)
    kind = "cv mock" if thumbs.get(book["isbn"]) else "cv"
    # The cap on the cover: whether the book is active or inactive in the group's list.
    cap = ('<span class="tag off">Inactive</span>' if book.get("status") == "inactive"
           else '<span class="tag">Active</span>')
    art = (f'<span class="{kind}">{cap}<img src="{esc(cover)}" alt="" loading="lazy" decoding="async"></span>' if cover
           else f'<span class="cv none" data-t="{esc(title)}">{cap}</span>')
    return (f'<li><button class="bk" type="button" data-isbn="{book["isbn"]}">{art}<b>{esc(title)}</b>'
            f'<span class="au">{esc(_authors(book.get("author")))}</span></button></li>')


def _row(book: dict, index: int, thumbs: dict) -> list:
    """A book for the script, which makes its card the way _card does:
    [ISBN, title, author, imprint (its place among the imprint tabs), flags, cover].
    Flags: 1 inactive, 2 a 3D mock-up. Cover: 1 our thumbnail, 0 none, else its address."""
    cover = _cover(book, thumbs)
    flags = (1 if book.get("status") == "inactive" else 0) | (2 if cover and thumbs.get(book["isbn"]) else 0)
    return [book["isbn"], _clean(book["title"]), _authors(book.get("author")), index, flags,
            1 if book["isbn"] in thumbs else cover or 0]


def render(ctx) -> dict:
    """{path: text}: the page, its descriptions files and the Excel list, or {} when there is no
    book list (content/urunler/b2b.json)."""
    books = catalogue(Path(ctx.root))
    if not books:
        return {}
    feed_books = _onix(Path(ctx.root))
    chosen = Path(ctx.root, TITLES)
    chosen = json.loads(chosen.read_text(encoding="utf-8")) if chosen.exists() else {}
    for book in books:
        sources = (book.get("titles") or []) + (feed_books.get(book["isbn"], {}).get("titles") or [])
        book["title"] = _clean(chosen.get(book["isbn"])) or _tidy_title(
            _full_title(_clean(book["title"]), sources, book.get("cut", False)))
    thumbs = {p.stem: _see_through(p) for p in Path(ctx.root, THUMBS).glob("*.webp")}
    groups = {}
    for book in books:
        groups.setdefault(_clean(book["brand"]), []).append(book)
    # The group's order of its imprints (LOGO_ORDER), for the logos and the tabs;
    # an imprint not in it comes after them, the biggest first.
    rank = {slug: i for i, slug in enumerate(LOGO_ORDER)}
    order = sorted(groups, key=lambda name: (rank.get(_slug(name), len(rank)), -len(groups[name]), _sort_key(name)))

    # Books new to the catalogue first, the last added on top ("added": the day
    # tools/urun_b2b.py first found them in the XML), whatever their printing
    # date. Then newest first, by the printing date in the B2B list (the feed's
    # date only when the list has none); books of the same month A–Z, undated ones last.
    when = {b["isbn"]: str(b.get("published") or feed_books.get(b["isbn"], {}).get("published") or "")
            for b in books}
    newest = sorted(books, key=lambda b: _sort_key(_clean(b["title"])))
    newest.sort(key=lambda b: when[b["isbn"]], reverse=True)  # a stable sort keeps A–Z within a month
    newest.sort(key=lambda b: str(b.get("added") or ""), reverse=True)

    def heading(slug, name, cards=""):
        return (f'<section class="pub" data-slug="{slug}" data-name="{esc(name)}" aria-labelledby="p-{slug}"{"" if cards else " hidden"}>'
                f'<h2 id="p-{slug}">{esc(name)}</h2>'
                f'<ul class="grid">{cards}</ul></section>')

    # "All" is one list of every imprint; an imprint's tab shows its own list.
    # Only the first books are in the page as cards; the script makes the rest
    # from the rows (#c-books) as the reader scrolls down to them.
    tabs = [f'<button class="tab" type="button" data-pub="all" aria-pressed="true">All<small>{len(books):,}</small></button>']
    sections = [heading("all", "All books", "".join(_card(b, thumbs) for b in newest[:FIRST]))]
    for name in order:
        slug = _slug(name)
        tabs.append(f'<button class="tab" type="button" data-pub="{slug}" aria-pressed="false">{esc(name)}'
                    f'<small>{len(groups[name]):,}</small></button>')
        sections.append(heading(slug, name))
    place = {name: i for i, name in enumerate(order)}
    rows = [_row(b, place[_clean(b["brand"])], thumbs) for b in newest]

    total, imprints = f"{len(books):,}", len(order)
    inactive = sum(1 for b in books if b.get("status") == "inactive")
    description = (f"{total} Turkish editions from {imprints} imprints of Epsilon Publishing Group, "
                   "with their covers and bibliographic details. Click a book for its details.")
    title = f"International Catalogue — {ctx.settings['site_name']}"
    canonical = seo.url(ctx, PATH)
    details = _details(ctx, books, feed_books)
    notes = json.dumps(details, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    rows = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    # The category picker: every category a book has, ages first (youngest first), then A–Z.
    tally = {}
    for card in details.values():
        for name in filter(None, card.get("c", "").split(" · ")):
            tally[name] = tally.get(name, 0) + 1
    def by_age(name):
        age = re.match(r"Ages (\d+)", name)
        return (0, int(age.group(1)), name) if age else (1, 0, name.lower())
    cat_options = "".join(f'<option value="{esc(n)}" data-label="{esc(n)}">{esc(n)} ({tally[n]:,})</option>' for n in sorted(tally, key=by_age))
    filters = (
        '<div class="bar picks">'
        '<div class="pick"><label for="f-cat">Category</label><select id="f-cat">'
        f'<option value="" data-label="All categories">All categories ({len(books):,})</option>{cat_options}</select>'
        '<button class="clr" type="button" aria-label="Clear the category" hidden><svg viewBox="0 0 24 24" width="12" height="12" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button></div>'
        '<div class="pick"><label for="f-st">Status</label><select id="f-st">'
        f'<option value="" data-label="Any status">Any status ({len(books):,})</option>'
        f'<option value="active" data-label="Active">Active ({len(books) - inactive:,})</option>'
        f'<option value="inactive" data-label="Inactive">Inactive ({inactive:,})</option></select>'
        '<button class="clr" type="button" aria-label="Clear the status" hidden><svg viewBox="0 0 24 24" width="12" height="12" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button></div>'
        '<form class="find" role="search"><svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">'
        '<circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="1.6"/>'
        '<path d="M15.5 15.5 21 21" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>'
        '<input id="q" type="search" placeholder="Search title, author, ISBN" aria-label="Search by title, author or ISBN"'
        ' autocomplete="off" spellcheck="false" enterkeyhint="search"></form></div>'
    )
    # The descriptions are most of the data, so a card fetches them when it opens.
    # In ten files by the ISBN's last digit, so a card fetches only its own tenth.
    shards = {str(d): {} for d in range(10)}
    for isbn, entry in _texts(books, feed_books, _translations(Path(ctx.root))).items():
        shards[isbn[-1]][isbn] = entry
    texts = {f"{PATH}texts/{d}.json": json.dumps(s, ensure_ascii=False, separators=(",", ":")) + "\n"
             for d, s in shards.items()}
    version = hashlib.sha1("".join(texts.values()).encode("utf-8")).hexdigest()[:10]
    texts_url = f"/{PATH}texts/{{n}}.json?v={version}"
    css = (HERE / "urunler.css").read_text(encoding="utf-8")
    js = (HERE / "urunler.js").read_text(encoding="utf-8")
    page = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{esc(title)}</title>"
        f'<meta name="description" content="{esc(description)}">'
        f'<link rel="canonical" href="{esc(canonical)}">'
        '<meta property="og:type" content="website">'
        f'<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}">'
        f'<meta property="og:url" content="{esc(canonical)}">\n'
        '<link rel="preconnect" href="https://fonts.googleapis.com">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Serif:ital,wght@0,400;1,400&display=swap">\n'
        f"<style>{css}</style></head><body>\n"
        f'<header class="mast"><a href="/" aria-label="Epsilon Publishing Group home page">'
        f'<img src="/{LOGO}" alt="Epsilon Publishing Group" width="116" height="50"></a></header>\n'
        '<div class="hero"><p class="eyebrow">Epsilon Publishing Group</p>'
        f'<h1><a class="home" href="/{PATH}" title="Show every imprint">Catalogue</a></h1>'
        f'<a class="dl" href="/{LIST_FILE}" download><svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">'
        '<path d="M12 4v11m-5-5 5 5 5-5M5 20h14" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>'
        'Download the full list</a></div>\n'
        f'{_strip(Path(ctx.root), order)}'
        '<div class="tabs"><div class="bar"><span class="lab" aria-hidden="true">Imprints</span><div class="row">'
        '<button class="sc l" type="button" aria-label="Earlier imprints" hidden><svg viewBox="0 0 24 24" width="26" height="26"'
        ' aria-hidden="true"><path d="M14 7l-5 5 5 5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></button>'
        f'<nav class="pubs" aria-label="Imprints">{"".join(tabs)}</nav>'
        '<button class="sc r" type="button" aria-label="More imprints" hidden><svg viewBox="0 0 24 24" width="26" height="26"'
        ' aria-hidden="true"><path d="M10 7l5 5-5 5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></button></div>'
        f'</div>{filters}</div>\n'
        f'<main id="katalog" data-texts="{texts_url}" data-thumbs="/{THUMBS}/"><p class="empty" id="empty" hidden></p>'
        f'{"".join(sections)}<div id="more"></div></main>\n'
        '<footer class="foot">Epsilon Publishing Group</footer>\n'
        '<button class="up" id="up" type="button" aria-label="Back to the top"><svg viewBox="0 0 24 24" width="22" height="22"'
        ' aria-hidden="true"><path d="M12 19V5m-6 6 6-6 6 6" fill="none" stroke="currentColor" stroke-width="1.8"'
        ' stroke-linecap="round" stroke-linejoin="round"/></svg></button>\n'
        '<dialog id="card" aria-labelledby="c-title"><div class="sheet">'
        '<button class="x" type="button" aria-label="Close"><svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">'
        '<path d="M6 6l12 12M18 6 6 18" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg></button>'
        '<div class="c-cover"><img id="c-img" alt=""><span id="c-none" class="cv none" hidden></span></div>'
        '<div class="c-body"><h2 id="c-title"></h2><p class="c-au" id="c-au"></p>'
        '<dl id="c-facts"></dl><div class="c-desc" id="c-desc" hidden><div class="c-dh"><h3>About the book</h3>'
        '<div class="langs" id="c-langs" role="group" aria-label="Language of the description">'
        '<button type="button" data-lang="en" aria-pressed="true">English</button>'
        '<button type="button" data-lang="tr" aria-pressed="false">Turkish</button></div></div><div id="c-text"></div>'
        '<button class="more" id="c-more" type="button" hidden>Read more</button></div></div>'
        '<div class="c-nav"><button id="c-prev" type="button">← Previous book</button>'
        '<button id="c-next" type="button">Next book →</button></div></div></dialog>\n'
        f'<script type="application/json" id="c-books">{rows}</script>\n'
        f'<script type="application/json" id="c-notes">{notes}</script>\n'
        f"<script>{js}</script></body></html>\n"
    )
    return {PATH + "index.html": page, **texts, LIST_FILE: _workbook(newest, details)}


def _workbook(books: list, details: dict) -> bytes:
    """The whole list as an Excel file, in the order given (the page's: newest
    first), with the card's details."""
    header = ["ISBN", "Title", "English title", "Author", "Imprint", "Category", "Format", "Pages", "Size",
              "Published", "Language", "Original title", "Original language", "Translator", "Illustrator", "Status"]
    rows = []
    for book in books:
        card = details.get(book["isbn"], {})
        rows.append([
            book["isbn"], _clean(book["title"]), card.get("t", ""), _authors(book.get("author")), _clean(book["brand"]),
            card.get("c", "").replace(" · ", ", "), card.get("f", ""), int(card["p"]) if card.get("p") else "",
            card.get("s", ""), card.get("pd", ""), card.get("l", ""), card.get("ot", ""), card.get("ol", ""),
            ", ".join(card.get("tr", [])), ", ".join(card.get("il", [])),
            "Inactive" if book.get("status") == "inactive" else "Active",
        ])
    widths = [16, 46, 32, 26, 20, 28, 16, 7, 16, 14, 12, 36, 16, 26, 22, 10]
    return xlsx.workbook("Catalogue", header, rows, widths)
