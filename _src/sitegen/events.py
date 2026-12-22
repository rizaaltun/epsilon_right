"""Fairs & events: /fairs-events/<slug>/, the lists on /fairs-events/ and the
card in the home page's hero, which shows a fair or the latest news.

An event is upcoming until its end date has passed, so the site needs a
rebuild each day (the Build site workflow runs daily) to move events to "Past".
"""

from . import covers, dates, markdown, news, seo, shell
from .components import FILL
from .html import esc, prefix_for

ARROW = (
    '<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 8h11M9.5 4l4 4-4 4"></path></svg>'
)


def _span(item):
    start = dates.parse(item["start_date"])
    end = dates.parse(item.get("end_date") or item["start_date"])
    return start, end


def is_upcoming(item) -> bool:
    return _span(item)[1] >= dates.today()


def upcoming(ctx) -> list:
    """Soonest first."""
    return sorted(((s, e) for s, e in ctx.events.items() if is_upcoming(e)), key=lambda kv: (str(kv[1]["start_date"]), kv[0]))


def past(ctx) -> list:
    """Most recent first."""
    return sorted(((s, e) for s, e in ctx.events.items() if not is_upcoming(e)),
                  key=lambda kv: (str(kv[1]["start_date"]), kv[0]), reverse=True)


def _chips(item) -> str:
    status = '<span class="chip chip-accent">Upcoming</span>' if is_upcoming(item) else '<span class="chip chip-quiet">Past</span>'
    stand = f'<span class="chip chip-quiet">Stand <!-- -->{esc(item["stand"])}</span>' if item.get("stand") else ""
    return status + stand


def _place(item, sep) -> str:
    return sep.join(esc(item[k]) for k in ("venue", "city", "country") if item.get(k))


def _calendar(item) -> tuple:
    start, end = _span(item)
    month = dates.MONTHS[start.month - 1][:3].upper()
    if end.month != start.month:
        month += "–" + dates.MONTHS[end.month - 1][:3].upper()
    days = str(start.day) if end == start else f"{start.day}–{end.day}"
    return month, days


def row(r: str, slug: str, item: dict) -> str:
    month, days = _calendar(item)
    title = esc(item["title"])
    href = f"{r}fairs-events/{slug}/"
    return (
        '<article class="group grid grid-cols-[4.5rem_1fr] items-start gap-4 border-b border-rule py-6 '
        'md:grid-cols-[6rem_1fr_auto] md:gap-8"><div class="text-center">'
        f'<div class="eyebrow text-accent">{month}</div><div class="font-display text-2xl leading-none">{days}</div></div>'
        '<div class="min-w-0"><h3 class="font-display text-xl leading-snug text-balance"><a class="transition-colors '
        f'group-hover:text-accent" href="{href}">{title}</a></h3><p class="mt-1.5 text-sm text-ink-3">{_place(item, " · ")}</p>'
        f'<p class="clamp-2 mt-2 max-w-2xl text-sm leading-relaxed text-ink-2">{esc(item.get("summary", ""))}</p>'
        f'<div class="mt-3 flex flex-wrap items-center gap-2">{_chips(item)}</div></div><div class="col-span-2 '
        f'md:col-span-1 md:self-center"><a class="link-arrow text-sm" aria-label="Read about {title}" href="{href}">'
        f"Details{ARROW}</a></div></article>"
    )


OTHERS = 4   # other fairs listed under a fair's page: the nearest in time


def _others(ctx, r: str, slug: str, item: dict) -> str:
    start = _span(item)[0]
    near = sorted(((s, x) for s, x in ctx.events.items() if s != slug),
                  key=lambda kv: (abs((_span(kv[1])[0] - start).days), kv[0]))[:OTHERS]
    if not near:
        return ""
    near.sort(key=lambda kv: (str(kv[1]["start_date"]), kv[0]), reverse=True)
    return (
        '<section class="py-14 md:py-20 ground-paper" aria-labelledby="other-fairs"><div><div class="shell"><div '
        'class="mb-8 flex flex-col gap-4 md:mb-11 md:flex-row md:items-end md:justify-between"><div class="max-w-2xl">'
        '<h2 id="other-fairs" class="text-display-md">Other fairs &amp; events</h2></div><div class="shrink-0"><a '
        f'class="link-arrow text-sm" href="{r}fairs-events/">All fairs &amp; events{ARROW}</a></div></div>'
        f'<div class="border-t border-rule">{"".join(row(r, s, x) for s, x in near)}</div></div></div></section>'
    )


def _section(r, anchor, heading, items, empty_text):
    count = f'{len(items)} event' + ("" if len(items) == 1 else "s")
    body = "".join(row(r, s, e) for s, e in items) if items else (
        f'<p class="py-6 text-sm text-ink-2">{esc(empty_text)}</p>'
    )
    return (
        f'<section id="{anchor}" class="py-14 md:py-20 scroll-mt-24"><div><div class="shell"><div class="mb-8 flex '
        'flex-col gap-4 md:mb-11 md:flex-row md:items-end md:justify-between"><div class="max-w-2xl"><h2 '
        f'class="text-display-md">{heading}</h2><p class="mt-3 text-[0.9375rem] leading-relaxed text-ink-2">{count}</p>'
        f'</div></div><div class="border-t border-rule">{body}</div></div></div></section>'
    )


def sections(ctx, r: str) -> str:
    """The Upcoming and Past lists on /fairs-events/ (Past only once there is one)."""
    out = _section(r, "upcoming", "Upcoming", upcoming(ctx), "New dates will be announced soon.")
    if past(ctx):
        out += _section(r, "past", "Past", past(ctx), "")
    return out


def _news_aside(ctx, r: str, slug: str, item: dict) -> str:
    image = ""
    if item.get("image"):
        src, variants = covers.resolve(ctx, item["image"])
        small = variants[0][0] if variants else src
        image = (f'<img class="hb-news-image" alt="{esc(item.get("image_alt") or item["title"])}" loading="lazy" '
                 f'decoding="async" src="{r}{esc(small)}"/>')
    d = dates.parse(item["date"])
    return (
        f'<p class="eyebrow mb-3">Latest news</p><a class="hb-news" href="{r}news/{slug}/">{image}<span><span '
        f'class="hb-news-title clamp-3">{esc(item["title"])}</span><time class="mt-1.5 block text-xs text-ink-3" '
        f'dateTime="{d.isoformat()}">{dates.long(d)}</time></span></a><a class="link-arrow mt-4 text-sm" '
        f'href="{r}news/">View all news{ARROW}</a>'
    )


def _fair_aside(r: str, slug: str, item: dict) -> str:
    label = "Upcoming fair" if is_upcoming(item) else "Latest fair"
    return (
        f'<p class="eyebrow mb-3">{label}</p><p class="font-display text-display-sm leading-tight text-balance">'
        f'<a class="transition-colors hover:text-accent" href="{r}fairs-events/{slug}/">{esc(item["title"])}</a></p>'
        f'<p class="mt-2 text-sm text-ink-2">{dates.span(*_span(item))}</p>'
        f'<a class="link-arrow mt-4 text-sm" href="{r}fairs-events/">View all fairs{ARROW}</a>'
    )


def _slides(parts: list) -> str:
    """Several items take turns in the hero card (assets/site.js), in the order given."""
    n = len(parts)
    slides = "".join(
        f'<div class="hb-slide{" is-active" if i == 0 else ""}" role="group" aria-roledescription="slide" '
        f'aria-label="{i + 1} of {n}">{part}</div>'
        for i, part in enumerate(parts)
    )
    return (
        '<div class="hb-slides" data-hb-slides><div class="hb-slides-nav"><button type="button" class="hb-slides-prev" '
        f'aria-label="Previous">‹</button><span class="hb-slides-count">1 / {n}</span><button type="button" '
        f'class="hb-slides-next" aria-label="Next">›</button></div><div class="hb-slides-track">{slides}</div></div>'
    )


SLIDES = 4   # items taking turns in the hero card (more only if more are pinned)


def aside(ctx, r: str) -> str:
    """Contents of the hero card on the home page: what is pinned (news or fairs,
    newest first), then the latest other news, taking turns in the card (at most
    SLIDES, unless more are pinned). With no news and nothing pinned: the next
    fair, else the last one."""
    pinned_fairs = [kv for kv in upcoming(ctx) + past(ctx) if kv[1].get("pinned")]
    pinned_news = [kv for kv in news.ordered(ctx) if kv[1].get("pinned")]
    items = [(dates.parse(n["date"]), _news_aside(ctx, r, s, n)) for s, n in pinned_news]
    items += [(_span(e)[0], _fair_aside(r, s, e)) for s, e in pinned_fairs]
    parts = [html for _, html in sorted(items, key=lambda kv: kv[0], reverse=True)]
    others = [(s, n) for s, n in news.ordered(ctx) if not n.get("pinned")]
    parts += [_news_aside(ctx, r, s, n) for s, n in others[:max(0, SLIDES - len(parts))]]
    if len(parts) > 1:
        return _slides(parts)
    if parts:
        return parts[0]
    fairs = upcoming(ctx) or past(ctx)
    if not fairs:
        return (
            '<p class="eyebrow mb-3">Fairs</p><p class="font-display text-display-sm leading-tight text-balance">'
            f'Where to meet us</p><a class="link-arrow mt-4 text-sm" href="{r}fairs-events/">View all fairs{ARROW}</a>'
        )
    return _fair_aside(r, *fairs[0])


def render(ctx, slug: str) -> tuple:
    item = ctx.events[slug]
    path = f"fairs-events/{slug}/"
    r = prefix_for(path)
    start, end = _span(item)
    title = esc(item["title"])
    anchor = "upcoming" if is_upcoming(item) else "past"
    website = (
        f'<p class="mt-8"><a href="{esc(item["website"])}" class="link-arrow text-sm" target="_blank" '
        f'rel="noopener noreferrer">Visit the official event site{ARROW}</a></p>' if item.get("website") else ""
    )
    image = (
        '<div class="relative overflow-hidden bg-paper-3 rounded-md lg:sticky lg:top-28" style="aspect-ratio:4/5">'
        f'<img alt="{esc(item.get("image_alt") or item["title"])}" decoding="async" class="object-cover" style="{FILL}" '
        f'src="{r}{esc(item["image"].lstrip("/"))}"/></div>' if item.get("image") else "<div></div>"
    )
    tiles = "".join(
        f'<li><div class="relative overflow-hidden bg-paper-3 rounded-md" style="aspect-ratio:4/5"><img '
        f'alt="{esc(g.get("alt", ""))}" loading="lazy" decoding="async" class="object-cover" style="{FILL}" '
        f'src="{r}{esc(g["image"].lstrip("/"))}"/></div></li>'
        for g in item.get("gallery", []) if g.get("image")
    )
    gallery = (
        '<div class="mt-16"><h2 class="mb-4 font-display text-xl">Gallery</h2><ul class="mt-3 grid grid-cols-2 gap-3 '
        f'sm:grid-cols-4" aria-label="{title} gallery">{tiles}</ul></div>' if tiles else ""
    )
    main = (
        '<main id="main" class="flex-1"><section class="py-14 md:py-20"><div><div class="shell"><nav '
        'aria-label="Breadcrumb" class="text-xs text-ink-3 mb-10"><ol class="flex flex-wrap items-center gap-x-2 gap-y-1">'
        f'<li class="flex items-center gap-2"><a class="hover:text-ink" href="{r}">Home</a><span aria-hidden="true">/'
        f'</span></li><li class="flex items-center gap-2"><a class="hover:text-ink" href="{r}fairs-events/">Fairs &amp; '
        f'Events</a><span aria-hidden="true">/</span></li><li class="flex items-center gap-2"><a class="hover:text-ink" '
        f'href="{r}fairs-events/#{anchor}">{start.year}</a><span aria-hidden="true">/</span></li><li class="flex '
        f'items-center gap-2"><span aria-current="page" class="text-ink-2">{title}</span></li></ol></nav><div '
        'class="grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,24rem)] lg:gap-16"><div><p class="eyebrow '
        f'text-accent">{dates.span(start, end)}</p><h1 class="mt-3 text-display-lg">{title}</h1><p class="mt-4 text-lg '
        f'text-ink-2">{_place(item, ", ")}</p><div class="mt-6 flex flex-wrap gap-2">{_chips(item)}</div><div '
        f'class="prose-editorial mt-8 measure">{markdown.to_html(item.get("body", ""))}</div>{website}</div>{image}'
        f"</div>{gallery}</div></div></section>{_others(ctx, r, slug, item)}<!--$--><!--/$--></main>"
    )
    event = {
        "@type": "Event",
        "name": item["title"],
        "url": seo.url(ctx, path),
        "startDate": start.isoformat(),
        "endDate": end.isoformat(),
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "location": {"@type": "Place", "name": item.get("venue") or item.get("city") or item["title"],
                     "address": {"@type": "PostalAddress", **({"addressLocality": item["city"]} if item.get("city") else {}),
                                 **({"addressCountry": item["country"]} if item.get("country") else {})}},
    }
    if item.get("summary") or item.get("body"):
        event["description"] = seo.clip(item.get("summary") or item.get("body"), 500)
    if item.get("image"):
        event["image"] = [seo.url(ctx, item["image"])]
    if item.get("website"):
        event["sameAs"] = item["website"]
    place = ", ".join(v for v in (item.get("venue"), item.get("city"), item.get("country")) if v)
    stand = f' Stand {item["stand"]}.' if item.get("stand") else ""
    fallback = f'{item["title"]}, {dates.span(start, end)}{", " + place if place else ""}.{stand} Meet the {ctx.settings["site_name"]} rights team.'
    description = seo.fuller(item, seo.describe(item, item.get("summary"), fallback),
                             f'{item["title"]}, {dates.span(start, end)}{", " + place if place else ""}.',
                             f'{item["title"]}, {dates.span(start, end)}.', f"{place}." if place else "",
                             f'{", ".join(v for v in (item.get("city"), item.get("country")) if v)}.', stand)
    meta = seo.Seo(path=path, title=seo.share_title(item, item["title"]), description=description,
                   image=item.get("image") or "",
                   jsonld=[event, seo.breadcrumbs(ctx, [("Home", ""), ("Fairs & Events", "fairs-events/"), (item["title"], path)])])
    return path, shell.page(r, path, ctx.settings, seo.title_html(ctx, item, item["title"]), main,
                            seo_html=seo.head_tags(ctx, meta))
