# Site source (`_src/`)

The site's pages are generated from the content in this folder. GitHub Pages
does not publish folders whose names start with `_`, so nothing here is served.

```
_src/
  build.py              build the site; --check compares with the files on disk
  sitegen/              page renderers (Python standard library only)
  content/
    settings/site.json  footer details, e-mail, social links, book categories
    books/<slug>.json   one file per book  -> /books/<slug>/
    authors/<slug>.json one file per author -> /authors/<slug>/
    pages/<path>/       every other page: index.json + index.html (<main> fragment)
  tools/                one-off migrations that created content/ from the export;
                        urun_b2b.py / urun_onix.py / urun_kapaklari.py / urun_logolari.py feed the /international-catalogue/ page
```

## Building

```bash
python3 _src/build.py --check   # writes nothing; exit code 1 if any page would change
python3 _src/build.py           # writes changed pages, removes pages of deleted books/authors
```

`--check --show <path>` prints where one file differs.

## What the build generates

| Output | From |
| --- | --- |
| `books/<slug>/index.html` (268) | `content/books/<slug>.json` |
| `authors/<slug>/index.html` (59) | `content/authors/<slug>.json` + the books whose author has that slug |
| `news/<slug>/index.html` | `content/news/<slug>.json` (body in Markdown, see `sitegen/markdown.py`) |
| `fairs-events/<slug>/index.html` | `content/events/<slug>.json`; upcoming until the end date has passed |
| `publishers/<slug>/index.html` | `content/publishers/<slug>.json` + the books whose `imprint` matches |
| `services/<slug>/index.html` | `content/services/<slug>.json` |
| `blog/<slug>/index.html`, `blog/feed.xml` | `content/blog/<slug>.json` (`sitegen/blog.py`); `/blog/` and the menu links appear once there is a post |
| `catalogues/<slug>/index.html` | `content/catalogues/<slug>.json` + its PDF; reader images per `assets/catalogues/readers.json` (`sitegen/catalogues.py`) |
| English sample readers on book pages | a book's `english_samples` → preview PDFs in `samples/` (not published); page images per `assets/images/samples/readers.json` (`sitegen/samples.py`, previews made with `tools/make_sample_preview.py`) |
| every other page | `content/pages/<path>/index.{json,html}`; editable texts in `texts.json` next to it |
| redirect pages for moved addresses | `content/redirects.json`, `{old path: new path}`; not in the sitemap |
| `international-catalogue/index.html` + `texts/0-9.json` + `epsilon-publishing-group-catalogue.xlsx` (English catalogue of every book of the group's imprints, a cap on each cover saying Active or Inactive, a moving strip of the imprints' logos (`assets/images/imprints/`, made by `tools/urun_logolari.py <logo folder>`, in the order of `LOGO_ORDER`, which the tabs follow too; a logo opens its imprint; the strip can be pulled sideways with the mouse or a finger), the "Catalogue" heading bringing back every imprint with nothing picked, an arrow back to the top, imprint tabs, Category and Status pickers, a "Download the full list" Excel made by the build with `sitegen/xlsx.py`, newest first like the page: covers, a pop-up card with the classic details and, the description in English ("English description coming soon" until the ONIX feed has one, or `content/urunler/translations.json` has one translated from the Turkish: `tools/urun_ceviri.py <replies to the translation batches>`; the feed's English comes first) and in Turkish, and a small search box; the logo at the top links to the home page, nothing else does; books new to the catalogue first, the last added on top (`added` in b2b.json: the day `tools/urun_b2b.py` first found them in the XML), then newest first by the B2B printing date (BasimTarihi; the feed's date when the list has none, undated books last), All as one list of every imprint; only the first 200 books are cards in the page, the script makes the rest from the rows in `#c-books`, 200 at a time on a phone and 400 on a wider screen, as the reader scrolls; every page's footer links to it while `content/urunler/b2b.json` is there) | `content/urunler/b2b.json`: the books of the group's list, their status and their details (author, imprint, category, binding, pages, size, date, language, original title, translators, illustrators, editors, cover, Turkish description), written by `tools/urun_b2b.py <B2B XML> --list <exported list.xlsx>` from the group's B2B product XML (its address is not kept here: the XML also has prices and stock) and the list's Durum/Status column (Aktif/Pasif); every morning at 05:00 Istanbul `.github/workflows/update-catalogue.yml` runs it on the XML alone (address in the `B2B_XML_URL` secret; a book is Active with 10 or more copies in the XML's stock, Inactive with fewer, and the stock itself is not kept; a cut-short XML changes nothing), makes the new covers, rebuilds and publishes; display stands left out; the Turkish values are put into English in `sitegen/urunler.py` (`CATEGORIES`, `BINDINGS`, `LANGUAGE_NAMES`, a warning for a new one). For the books in the group's ONIX feed, copied into `content/urunler/onix.json` by `tools/urun_onix.py <feed.xml>`, the feed's format, size, weight and date and both descriptions (the feed writes Turkish without Turkish letters, so the tool takes the same Turkish text from the book's page on epsilonyayingrubu.com). Titles cut at 50 letters by the group's system are finished from the store's or the feed's title (`_full_title`), titles typed in capitals are written normally, and a title in `content/urunler/titles.json` (`{"isbn": "title"}`) replaces the list's; the English title from `content/books/` when the same ISBN is on this site; the descriptions are in `texts/<the ISBN's last digit>.json`, fetched when a card opens (Turkish from the feed, else from the B2B XML; the künye many B2B texts end with, and its translation, is left out: `_without_kunye`, labels in `KUNYE_TR` / `KUNYE_EN`); small covers in `assets/images/urunler/` made by `tools/urun_kapaklari.py [--from <folder of isbn.jpg>]`, the original cover until then |
| subcategory chips on book pages, the nested Category filter on /books/ | a book's `genres` (`sitegen/genres.py`) |
| the Backlist filter on /books/ (`?backlist=all\|<category>`), the Backlist chip | a book's `backlist` (`sitegen/genres.py`) |
| `assets/meta.json` | all books (used by the /books search and filters) |
| `sitemap.xml`, `robots.txt`, `llms.txt`, `404.html` | all pages / settings (`sitegen/seo.py`) |

Every page gets a meta description, canonical URL, Open Graph/Twitter tags and
schema.org JSON-LD (Book, ProfilePage, NewsArticle, Event, Organization, Service,
DigitalDocument, BreadcrumbList…). Any item's `seo_title` / `seo_description`
override the defaults, which are derived from its content.
A derived description shorter than 120 characters is filled up with the item's own
facts (`seo.fuller`), since Bing reports short ones; one written in the panel is
never changed.

`sitemap.xml` gives each page the date its title, description or main content last
changed (`seo.last_modified`). The dates are kept in `sitemap.xml` itself, so don't
delete it; a change to menus, footer or styles alone doesn't touch them.

After each publish `.github/workflows/indexnow.yml` sends the pages that changed to
IndexNow (Bing and others) with `tools/indexnow.py`. The `<key>.txt` file at the
site's root is its public key: don't delete it.

Book order everywhere follows each book's `order` field. A book links to its
author's page when the author name's slug matches an author file.

Page fragments contain slots that the build fills from content, so a book
changed in one file updates every page that shows it:

- `<!--@cards select="RULE" wrap=li|none [article="…"]-->` a run of book cards
- `<!--@count select="RULE"-->` the number of books selected
- `<!--@news-cards [limit=N]-->`, `<!--@news-count-->` news cards / count
- `<!--@event-sections-->`, `<!--@event-aside-->` fairs lists / home hero card (a fair or the latest news)
- publisher and author cards, counts and filters: see the list in `sitegen/pages.py`

Before the slots, a fragment is rendered as a small template (`sitegen/template.py`):
`{{key}}` comes from the page's `texts.json`, `{{stats.items}}` / `{{contact.…}}` from
`content/settings/`, with `{{#each}}`, `{{#if}}` and filters such as `|md` and `|path`.

`RULE` is `all`, `catalogue:<slug>`, `imprint:<name>`, `category:<slug>` or
`list:<name>` (a hand-picked list in the page's `index.json`, e.g. the home
page highlights).

"More in this category" on a book page shows the next 8 books in the same
category, wrapping round to the start of the list.

Covers: a book stores the path of its largest WebP variant; the `srcset` is
built from every `<stem>-<width>.webp` found in `assets/images/covers/`.

Every page links `assets/styles.css` and `assets/site.js` with `?v=<hash of the file>`
(`sitegen/shell.py`), so after a deploy a browser never shows a new page with a cached old
stylesheet; editing either file changes every page.

Set `SITE_TODAY=YYYY-MM-DD` to build as of another date (fair status depends on it).

## Phase 1 guarantee

The migration was verified by `python3 _src/build.py --check`: all 358 pages
and `assets/meta.json` are regenerated byte for byte identical to the export.
Quirks of the export were therefore reproduced on purpose, not fixed.

## Known issues kept as-is (to fix in phase 2)

- Fixed in the publishers step: `/authors/` listed 24 of 59 authors behind a
  "Load more" button that did nothing, and `/authors/`, `/publishers/` and
  `/representations/` showed stale title counts (e.g. Epsilon 22 instead of 101).
- The search, sort and filter controls on `/authors/` and `/publishers/` are not
  wired up (site.js only implements them on `/books/`).
- Fixed in the Backlist step: one author appeared under three spellings (Sağbaş / Şağbaş / Şabaş);
  every book now says Sağbaş, and the empty Şabaş author page redirects to the Sağbaş one.
- The "Okuyan Koala" imprint (3 books) has no publisher page.
- Fixed in the SEO step: footer category links used slugs that don't exist; "worlwide"
  (94 books) and other rights typos; rights-sold languages mixed Turkish and English.
- Fixed in the SEO step: footer links to `/privacy-policy/` and `/terms/` returned 404. They now show only
  once those pages exist; draft texts wait in `_src/drafts/legal/` (see its README).
- Fixed in the page-texts step: the contact page "View on map" pointed to
  `https://maps.example.com`; it now searches the office address on Google Maps.
- Services pages and cards use the template's abstract placeholder images (scene-0x.jpg).
- Fixed in the news/events step: the fair page linked to `https://example.org` and
  showed template placeholder images as its gallery; Frankfurt (7–11 Oct) still said
  "Upcoming"; the Publishers Weekly article used a one-off layout.
- Book pages without a cover give hero loading hints to the first card in the rail.
- Three news pages don't lazy-load the logos; `<title>` escaping is inconsistent.

## Superseded workflows

`scripts/optimize_site.py` (cover WebP variants) and `scripts/build_catalogue_readers.py`
(catalogue reader images) are now done by the build (`sitegen/covers.py`,
`sitegen/catalogues.py`, same sizes and quality); `scripts/import_catalogue.py` was a
one-off import. Their workflows patched generated HTML and have been removed; the
scripts are kept for reference.

- Fixed in the catalogues step: the two full catalogues used a plainer one-off page
  layout, and "More in Books & Publications" showed template placeholder covers.
