"""Book detail pages: /books/<slug>/."""

import re
from urllib.parse import quote

from . import covers, genres, samples, seo, shell
from .components import FILL, HERO_SIZES, aspect, book_card, breadcrumb, cover_img, section_heading
from .html import esc, prefix_for

DETAIL_ROWS = [
    ("original_title", "Original title"),
    ("original_language", "Original language"),
    ("english_title", "English title"),
    ("imprint", "Imprint"),
    ("pages", "Pages"),
    ("publication_year", "Publication year"),
    ("illustrator", "Illustrator"),
    ("age_group", "Age group"),
]   # the ISBN is not shown on the page; it goes only into the structured data
RAIL_SIZE = 8


def category_label(ctx, slug: str) -> str:
    for category in ctx.settings["categories"]:
        if category["slug"] == slug:
            return category["label"]
    raise KeyError(f"unknown category {slug!r}")


def paragraphs(text: str) -> str:
    return "".join(f"<p>{esc(p)}</p>" for p in text.split("\n\n") if p.strip())


def related(ctx, slug: str) -> list:
    """The next books after this one in its category, wrapping round the list."""
    same = ctx.books_in("category", ctx.books[slug]["category"])
    index = [s for s, _ in same].index(slug)
    rotated = same[index + 1:] + same[:index]
    return rotated[:RAIL_SIZE]


def _hero(ctx, r: str, book: dict) -> str:
    ratio = aspect(ctx, book)
    if book["cover"]:
        art = (
            f'<div class="relative overflow-hidden bg-paper-3 h-full w-full" style="aspect-ratio:{ratio}">'
            + cover_img(ctx, r, book, hero=True)
            + "</div>"
        )
    else:
        art = (
            '<div class="flex items-center justify-center bg-paper-3 text-ink-3 h-full w-full"><span class="px-4 '
            f'text-center font-display text-base leading-tight text-ink-3">{esc(book["title"])}</span></div>'
        )
    return f'<div class="cover" style="aspect-ratio:{ratio}">{art}</div>'


def _set_slides(ctx, r: str, book: dict, english: list) -> list:
    """(src, srcset, full-size src, label) for each cover on a set page.

    The page's main cover comes first, then the cover of each title with an English
    sample, then any added in "set_covers".
    """
    def uploaded(item):
        src, variants = covers.resolve(ctx, item["image"])
        srcset = ", ".join(f"{r}{path} {w}w" for path, w in variants)
        return (f"{r}{src}", srcset, "", item.get("title", ""))

    slides = [uploaded({"image": book["cover"]})] if book["cover"] else []
    for _, label, sample_id, info in english:
        folder = f'{r}{samples.PAGES_DIR}/{sample_id}-{info["revision"]}/'
        slides.append((f"{folder}cover.webp", "", f"{folder}001.webp", label))
    return slides + [uploaded(c) for c in book.get("set_covers") or [] if c.get("image")]


def _set_hero(ctx, book: dict, slides: list) -> str:
    """The cover area of a set page: every title's cover, side by side, one in view."""
    items = ""
    for n, (src, srcset, full, label) in enumerate(slides):
        loading = 'loading="eager" fetchpriority="high"' if n == 0 else 'loading="lazy"'
        extra = f' srcset="{srcset}" sizes="{HERO_SIZES}"' if srcset else ""
        extra += f' data-full="{full}"' if full else ""
        items += (
            f'<div class="cover-set-slide" data-label="{esc(label)}"><img alt="{esc(label or book["title"])} — cover" '
            f'decoding="async" src="{src}"{extra} {loading}/></div>'
        )
    return (
        f'<div class="cover" style="aspect-ratio:{aspect(ctx, book)}" data-cover-set role="group" aria-roledescription='
        f'"carousel" aria-label="Covers in this set"><div class="cover-set-track" tabindex="0">{items}</div><button '
        'type="button" class="cover-set-nav cover-set-prev" aria-label="Previous cover" disabled>‹</button><button '
        'type="button" class="cover-set-nav cover-set-next" aria-label="Next cover">›</button></div><p '
        f'class="cover-set-caption" aria-live="polite"><span data-cover-set-count>1 / {len(slides)}</span><span '
        f'data-cover-set-label>{esc(slides[0][3])}</span></p>'
    )


def _author(ctx, r: str, book: dict) -> str:
    if book["author_slug"] in ctx.authors:
        return f'<span><a class="link" href="{r}authors/{book["author_slug"]}/">{esc(book["author"])}</a></span>'
    return f'<span>{esc(book["author"])}</span>'


def render(ctx, slug: str) -> tuple:
    book = ctx.books[slug]
    path = f"books/{slug}/"
    r = prefix_for(path)
    email = ctx.shared.get("contact", {}).get("rights_email") or ctx.settings["email"]
    subject = quote("Rights enquiry: " + book["title"])
    rows = "".join(
        f'<div class="grid grid-cols-[minmax(7rem,9rem)_1fr] gap-4 py-3"><dt class="text-ink-3">{label}</dt>'
        f'<dd class="text-ink">{esc(book[key])}</dd></div>'
        for key, label in DETAIL_ROWS
        if book.get(key)
    )
    # The original pages give hero loading hints to the first cover image on a
    # book page; with no cover of its own, that image sits in the rail.
    hero_pending = not book["cover"]
    rail = ""
    for s, b in related(ctx, slug):
        hero = hero_pending and bool(b["cover"])
        hero_pending = hero_pending and not hero
        rail += f'<div class="w-36 sm:w-40 lg:w-44">{book_card(ctx, r, s, b, hero_image=hero)}</div>'
    enquire = f"mailto:{email}?subject={subject}"
    english = samples.for_book(ctx, slug)
    slides = _set_slides(ctx, r, book, english) if book.get("is_set") else []
    title_size = "text-display-sm" if book.get("is_set") else "text-display-lg"
    main = (
        '<main id="main" class="flex-1">'
        + breadcrumb(r, [("", "Home"), ("books/", "Books")], book["title"])
        + '<section class="py-14 md:py-20 pt-8 md:pt-10"><div><div class="shell"><div class="grid gap-10 '
        'lg:grid-cols-[minmax(0,19rem)_minmax(0,1fr)] lg:gap-16"><div class="lg:sticky lg:top-24 lg:self-start">'
        '<div class="mx-auto max-w-[19rem]">'
        + (_set_hero(ctx, book, slides) if len(slides) > 1 else _hero(ctx, r, book))
        + '<section aria-label="Rights" class="mt-6"><p class="eyebrow">Rights</p><p class="mt-3 text-sm '
        f'leading-relaxed text-ink-2">{esc(book["rights"])}</p><div class="mt-4 flex flex-col gap-2"><a '
        f'href="{enquire}" class="btn btn-accent w-full">Enquire about rights</a>'
        + (samples.buttons(english) if english else "")
        + f'<a href="{r}catalogues/{book["catalogue"]}/#catalogue-reader" class="btn btn-outline w-full">Read '
        'catalogue</a></div></section></div></div><div class="min-w-0"><ul class="mb-5 flex flex-wrap gap-2"><li>'
        f'<a href="{r}books/?category={book["category"]}"><span class="chip">{esc(category_label(ctx, book["category"]))}'
        f'</span></a></li>{genres.chips(r, book)}</ul><h1 class="{title_size}">{esc(book["title"])}</h1><p class="mt-5 '
        f'text-[0.9375rem] text-ink-2">{_author(ctx, r, book)}</p><div class="measure mt-8"><div '
        f'class="prose-editorial">{paragraphs(book["description"])}</div></div><dl class="divide-y divide-rule '
        f'border-y border-rule text-sm mt-10">{rows}</dl></div></div></div></div></section>'
        + (samples.readers(r, book["title"], enquire, english) if english else "")
        + '<section class="py-14 md:py-20 ground-paper"><div><div class="shell">'
        + section_heading("More in this category")
        + '<div class="relative"><div class="rail" role="group" aria-label="More in this category" tabindex="0">'
        f"{rail}</div></div></div></div></section><!--$--><!--/$--></main>"
    )
    extra = {"head_extra": samples.head_extra(ctx), "tail_extra": samples.tail_extra(ctx)} if english else {}
    return path, shell.page(r, path, ctx.settings, seo.title_html(ctx, book, book["title"], book.get("author", "")), main,
                            seo_html=seo.head_tags(ctx, book_seo(ctx, slug, path)), **extra)


SHORT_DESCRIPTION = 70   # characters; shorter book texts get a fuller meta description


def _rich_description(ctx, book: dict, category: str) -> str:
    """"Title (English title) by Author — Category · Imprint. Rights…" plus the book's own short text."""
    english = book.get("english_title") or ""
    head = book["title"] + (f" ({english})" if english and english.strip().lower() != book["title"].strip().lower() else "")
    imprint = f' · {book["imprint"]}' if book.get("imprint") else ""
    text = f'{head} by {book["author"]} — {category}{imprint}. {book.get("rights") or "Translation rights available"}.'
    own = (book.get("description") or "").strip()
    if own and own.rstrip(".").lower() not in text.lower():
        text += " " + own
    return seo.clip(text)


def _shared_descriptions(ctx) -> set:
    """Meta descriptions that more than one book would get from its text (so search
    engines would see duplicates); worked out once per build."""
    if not hasattr(ctx, "_shared_book_descriptions"):
        seen, shared = set(), set()
        for book in ctx.books.values():
            if book.get("seo_description"):
                continue
            text = seo.describe(book, book.get("description"), "")
            if text:
                (shared if text in seen else seen).add(text)
        ctx._shared_book_descriptions = shared
    return ctx._shared_book_descriptions


def book_seo(ctx, slug: str, path: str):
    from .covers import resolve
    book = ctx.books[slug]
    category = category_label(ctx, book["category"])
    fallback = f'{book["title"]} by {book["author"]} — {category}. {book.get("rights") or "Translation rights available"}.'
    description = seo.describe(book, book.get("description"), fallback)
    if not book.get("seo_description") and len(description) < SHORT_DESCRIPTION:
        # A text of a few words (often just the English title) says little in search results.
        description = _rich_description(ctx, book, category)
    elif not book.get("seo_description") and description in _shared_descriptions(ctx):
        # Series and short bibliographic texts repeat across books: lead with the book itself.
        description = seo.clip(f'{book["title"]} by {book["author"]}: {book.get("description") or fallback}')
    if not book.get("seo_description") and len(description) < seo.DESCRIPTION_MIN:
        named = f'{book["title"]} by {book["author"]}: {description}'
        if book["title"].lower() not in description.lower() and len(named) <= seo.DESCRIPTION_LIMIT:
            description = named
        rights = re.sub(r"(?i)^rights sold to ", "Rights sold: ", " ".join((book.get("rights") or "").split()))
        kind = f'{category}{" from " + book["imprint"] if book.get("imprint") else ""}'
        description = seo.fuller(
            book, description,
            f"{rights}." if rights.lower().startswith("rights") else "Translation rights available.",
            f"{kind}, represented by {ctx.settings['site_name']}." if (book.get("imprint") or " ") not in description else "",
            f"Represented by {ctx.settings['site_name']}.", f"{category}.", "See the cover and book details.")
    image = "/" + resolve(ctx, book["cover"])[0] if book["cover"] else ""
    data = {
        "@type": "Book",
        "@id": seo.url(ctx, path) + "#book",
        "name": book["title"],
        "url": seo.url(ctx, path),
        "author": {"@type": "Person", "name": book["author"]},
        "genre": [category] + genres.of(book) if genres.of(book) else category,
        "publisher": {"@type": "Organization", "name": book.get("imprint") or ctx.settings["site_name"]},
    }
    for pub_slug, pub in ctx.publishers.items():
        if book.get("imprint") and pub.get("imprint") == book["imprint"]:
            data["publisher"] = {"@type": "Organization", "name": pub["name"], "url": seo.url(ctx, f"publishers/{pub_slug}/")}
    if book["author_slug"] in ctx.authors:
        data["author"]["url"] = seo.url(ctx, f'authors/{book["author_slug"]}/')
    if book.get("description"):
        data["description"] = seo.clip(book["description"], 500)
    if image:
        data["image"] = seo.url(ctx, image)
    if book.get("english_title") and book["english_title"] != book["title"]:
        data["alternateName"] = book["english_title"]
    language = seo.LANGUAGES.get((book.get("original_language") or "").strip().lower())
    if language:
        data["inLanguage"] = language
    if str(book.get("pages", "")).strip().isdigit():
        data["numberOfPages"] = int(book["pages"])
    year = re.match(r"\s*(\d{4})", book.get("publication_year") or "")
    if year:
        data["datePublished"] = year.group(1)
    if book.get("illustrator"):
        data["illustrator"] = {"@type": "Person", "name": book["illustrator"]}
    isbns = re.findall(r"97[89][0-9-]{10,14}", book.get("isbn") or "")
    isbns = [re.sub(r"\D", "", x) for x in isbns]
    if len(isbns) == 1:
        data["isbn"] = isbns[0]
    elif isbns:   # a set page: one Book per volume
        data["hasPart"] = [{"@type": "Book", "isbn": x} for x in isbns]
    ages = seo.age_range(book.get("age_group"))
    if ages:
        data["typicalAgeRange"] = ages
    crumbs = seo.breadcrumbs(ctx, [("Home", ""), ("Books", "books/"), (book["title"], path)])
    return seo.Seo(path=path, title=seo.share_title(book, seo.byline_title(ctx, book["title"], book.get("author", ""))), description=description, image=image, type="book",
                   jsonld=[data, crumbs])
