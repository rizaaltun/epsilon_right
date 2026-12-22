"""Author pages: /authors/<slug>/."""

from . import seo, shell
from .books import paragraphs
from .components import FILL, book_card, breadcrumb, section_heading
from .html import esc, prefix_for


def initials(name: str) -> str:
    words = name.split()
    return "".join(w[0] for w in words[:2]).upper()


def portrait(r: str, author: dict, size_class: str, lazy: bool = False) -> str:
    """The author's photo in a 4:5 frame, or their initials when there is none."""
    if author.get("photo"):
        loading = ' loading="lazy"' if lazy else ""
        return (
            '<div class="relative overflow-hidden bg-paper-3 rounded-md" style="aspect-ratio:4/5"><img '
            f'alt="{esc(author["name"])}"{loading} decoding="async" class="object-cover" style="{FILL}" '
            f'src="{r}{esc(author["photo"].lstrip("/"))}"/></div>'
        )
    return (
        '<div class="flex items-center justify-center bg-paper-3 text-ink-3 rounded-md" style="aspect-ratio:4/5" '
        f'aria-hidden="false"><span class="font-display {size_class} text-ink-3">{esc(initials(author["name"]))}</span></div>'
    )


def render(ctx, slug: str) -> tuple:
    author = ctx.authors[slug]
    path = f"authors/{slug}/"
    r = prefix_for(path)
    bio = f'<div class="prose-editorial">{paragraphs(author["bio"])}</div>' if author.get("bio") else ""
    titles = ctx.books_by_author(slug)
    titles_section = ""
    if titles:
        cards = "".join(f"<li>{book_card(ctx, r, s, b)}</li>" for s, b in titles)
        titles_section = (
            '<section class="py-14 md:py-20 ground-paper"><div><div class="shell">'
            + section_heading("Titles")
            + '<ul class="grid grid-cols-2 gap-x-5 gap-y-9 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">'
            f"{cards}</ul></div></div></section>"
        )
    main = (
        '<main id="main" class="flex-1">'
        + breadcrumb(r, [("", "Home"), ("authors/", "Authors")], author["name"])
        + '<section class="py-14 md:py-20 pt-8 md:pt-10"><div><div class="shell"><div class="grid gap-8 '
        'md:grid-cols-[minmax(0,16rem)_minmax(0,1fr)] md:gap-12 lg:gap-16">'
        + portrait(r, author, "text-4xl")
        + '<div class="min-w-0">'
        f'<h1 class="text-display-lg">{esc(author["name"])}</h1></div></div><div class="mt-14 max-w-3xl">{bio}</div>'
        "</div></div></section>"
        + titles_section
        + "<!--$--><!--/$--></main>"
    )
    names = [b["title"] for _, b in titles]
    listed = ", ".join(names[:3]) + ("…" if len(names) > 3 else "")
    fallback = (f'{author["name"]} — author represented by {ctx.settings["site_name"]}'
                + (f'. Titles: {listed}.' if names else "."))
    description = seo.fuller(
        author, seo.describe(author, author.get("bio"), fallback),
        f'See the {"covers" if len(names) > 1 else "cover"}, book details and translation rights information.',
        "Translation rights information and book details.", "Translation rights available.", "Rights available.")
    person = {"@type": "Person", "name": author["name"], "url": seo.url(ctx, path)}
    if author.get("photo"):
        person["image"] = seo.url(ctx, author["photo"])
    if author.get("bio"):
        person["description"] = seo.clip(author["bio"], 500)
    profile = {"@type": "ProfilePage", "url": seo.url(ctx, path), "mainEntity": person}
    meta = seo.Seo(path=path, title=seo.share_title(author, author["name"]), description=description,
                   image=author.get("photo") or "", type="profile", jsonld=[profile, seo.breadcrumbs(ctx, [("Home", ""), ("Authors", "authors/"),
                                                                            (author["name"], path)])])
    return path, shell.page(r, path, ctx.settings, seo.title_html(ctx, author, author["name"]), main,
                            seo_html=seo.head_tags(ctx, meta))
