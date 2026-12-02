(() => {
  const $ = (id) => document.getElementById(id);
  const dlg = $("card"), img = $("c-img"), none = $("c-none"), text = $("c-text"), descBox = $("c-desc"), more = $("c-more");
  const prev = $("c-prev"), next = $("c-next");
  // "All" is one list of every imprint, newest first; each imprint has a list of its own.
  const allSec = document.querySelector('.pub[data-slug="all"]');
  const sections = [...document.querySelectorAll('.pub:not([data-slug="all"])')];
  const pubs = [allSec, ...sections];
  const tabs = [...document.querySelectorAll(".tab")];
  let notes = {};
  try { notes = JSON.parse($("c-notes").textContent); } catch (e) { notes = {}; }
  let current = null;

  // A cover that doesn't load becomes a plain block with the title on it.
  document.addEventListener("error", (e) => {
    const cover = e.target.tagName === "IMG" && e.target.closest(".bk .cv");
    if (!cover) return;
    cover.classList.add("none");
    cover.dataset.t = cover.parentNode.querySelector("b").textContent;
    e.target.remove();
  }, true);

  // Imprint tabs show one imprint, or all of them. The category and status
  // pickers and the search box narrow that down; the search finds the books
  // whose title, author, English title or ISBN has every word typed, without
  // minding Turkish letters ("cicek" finds "Çiçek"). Every count on the tabs and
  // in the pickers says how many books there are with the other choices kept.
  const search = $("q"), empty = $("empty"), catPick = $("f-cat"), stPick = $("f-st");
  const fold = (s) => s.toLocaleLowerCase("tr").normalize("NFD").replace(/[̀-ͯ]/g, "")
    .replace(/ı/g, "i").replace(/[’‘`]/g, "'");
  // Every book is a row in #c-books; only the first ones come as cards in the
  // page. The cards for the rest are made here, a step at a time, as the
  // reader scrolls down to them: a phone does not have to lay out thousands.
  const thumbs = $("katalog").dataset.thumbs, moreMark = $("more");
  const STEP = matchMedia("(max-width:700px)").matches ? 200 : 400;
  let rows = [];
  try { rows = JSON.parse($("c-books").textContent); } catch (e) { rows = []; }
  const books = rows.map(([isbn, title, au, pub, flags, cover]) => ({
    isbn, title, au, pub: sections[pub], mock: !!(flags & 2),
    st: flags & 1 ? "inactive" : "active",
    cover: cover === 1 ? `${thumbs}${isbn}.webp` : cover || "",
    cats: ((notes[isbn] || {}).c || "").split(" · ").filter(Boolean),
    text: fold([title, au, (notes[isbn] || {}).t || "", isbn].join(" ")),
    li: null,
  }));
  const byIsbn = new Map(books.map((b) => [b.isbn, b]));
  document.querySelectorAll(".bk").forEach((btn) => { const b = byIsbn.get(btn.dataset.isbn); if (b) b.li = btn.parentNode; });
  const el = (tag, cls, parent) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    return parent ? parent.appendChild(e) : e;
  };
  function card(b) { // the same card as _card in urunler.py
    const li = el("li"), btn = el("button", "bk", li);
    btn.type = "button"; btn.dataset.isbn = b.isbn;
    const cv = el("span", b.cover ? (b.mock ? "cv mock" : "cv") : "cv none", btn);
    if (!b.cover) cv.dataset.t = b.title;
    el("span", b.st === "inactive" ? "tag off" : "tag", cv).textContent = b.st === "inactive" ? "Inactive" : "Active";
    if (b.cover) {
      const pic = el("img", "", cv);
      pic.alt = ""; pic.loading = "lazy"; pic.decoding = "async"; pic.src = b.cover;
    }
    el("b", "", btn).textContent = b.title;
    el("span", "au", btn).textContent = b.au;
    return li;
  }

  const label = (o) => o.dataset.label;
  let active = "all", matches = [], made = 0;

  // The next step of matching books, in the list of the tab that is open.
  function grow() {
    const end = Math.min(matches.length, made + STEP), list = document.createDocumentFragment();
    for (let i = made; i < end; i++) list.appendChild(matches[i].li || (matches[i].li = card(matches[i])));
    const s = pubs.find((p) => p.dataset.slug === active);
    s.querySelector(".grid").appendChild(list);
    s.hidden = !matches.length;
    made = end;
    moreMark.hidden = made >= matches.length;
  }
  const near = () => !moreMark.hidden && moreMark.getBoundingClientRect().top < innerHeight + 1500;
  function fill() { // as many steps as it takes to fill the screen and a bit below it
    if (!near()) return;
    grow();
    requestAnimationFrame(fill);
  }
  new IntersectionObserver((seen) => { if (seen.some((e) => e.isIntersecting)) fill(); },
                           { rootMargin: "0px 0px 1500px 0px" }).observe(moreMark);

  function apply() {
    const words = fold(search.value.replace(/(\d)[-\s]+(?=\d)/g, "$1")).split(/\s+/).filter(Boolean);
    const cat = catPick.value, st = stPick.value;
    const hits = new Map(sections.map((s) => [s, 0]));
    const catCount = new Map(), stCount = new Map([["", 0], ["active", 0], ["inactive", 0]]);
    let anyCat = 0;
    matches = [];
    books.forEach((b) => {
      const okQ = words.every((w) => b.text.includes(w));
      const okCat = !cat || b.cats.includes(cat), okSt = !st || b.st === st;
      const okPub = active === "all" || b.pub.dataset.slug === active;
      const hit = okQ && okCat && okSt;
      if (hit) { hits.set(b.pub, hits.get(b.pub) + 1); if (okPub) matches.push(b); }
      if (okQ && okSt && okPub) { anyCat++; b.cats.forEach((k) => catCount.set(k, (catCount.get(k) || 0) + 1)); }
      if (okQ && okCat && okPub) { stCount.set("", stCount.get("") + 1); stCount.set(b.st, stCount.get(b.st) + 1); }
    });
    let all = 0;
    hits.forEach((n) => { all += n; });
    hits.set(allSec, all);
    pubs.forEach((s) => {
      s.hidden = true;
      s.querySelector(".grid").replaceChildren();
    });
    made = 0;
    grow();
    requestAnimationFrame(fill);
    const shown = matches.length;
    tabs.forEach((t) => {
      t.querySelector("small").textContent = hits.get(pubs.find((s) => s.dataset.slug === t.dataset.pub)).toLocaleString("en");
    });
    [...catPick.options].forEach((o) => {
      const n = o.value ? catCount.get(o.value) || 0 : anyCat;
      o.textContent = `${label(o)} (${n.toLocaleString("en")})`;
    });
    [...stPick.options].forEach((o) => { o.textContent = `${label(o)} (${stCount.get(o.value).toLocaleString("en")})`; });
    [catPick, stPick].forEach((p) => { p.nextElementSibling.hidden = !p.value; p.classList.toggle("on", !!p.value); });
    empty.hidden = shown > 0;
    if (!shown) {
      const q = search.value.trim(), what = q ? ` match “${q}”` : " match these choices";
      empty.textContent = all ? `No books in this imprint${what}. All imprints: ${all.toLocaleString("en")}.`
                              : `No books${what}.`;
    }
  }

  function toTop() {
    const top = $("katalog").getBoundingClientRect().top + scrollY - document.querySelector(".tabs").offsetHeight;
    if (scrollY > top) scrollTo({ top });
  }

  function remember() {
    const url = new URL(location.href);
    [["imprint", active === "all" ? "" : active], ["category", catPick.value], ["status", stPick.value]]
      .forEach(([k, v]) => (v ? url.searchParams.set(k, v) : url.searchParams.delete(k)));
    history.replaceState(null, "", url);
  }

  function show(slug, scroll) {
    if (!pubs.some((s) => s.dataset.slug === slug)) slug = "all";
    active = slug;
    tabs.forEach((t) => t.setAttribute("aria-pressed", String(t.dataset.pub === slug)));
    apply();
    remember();
    if (scroll) toTop();
    const tab = tabs.find((t) => t.dataset.pub === slug);
    if (tab) tab.scrollIntoView({ block: "nearest", inline: "center" }); // clear of the arrows at the ends
  }
  tabs.forEach((t) => t.addEventListener("click", () => show(t.dataset.pub, true)));
  const motion = () => (matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth");
  // "Catalogue" brings the page back as it opens: every imprint, nothing picked or searched.
  document.querySelector(".home").addEventListener("click", (e) => {
    e.preventDefault();
    search.value = ""; catPick.value = ""; stPick.value = "";
    show("all", false);
    scrollTo({ top: 0, behavior: motion() });
  });
  // An arrow back to the top, once the reader is a screen and a half down.
  const up = $("up");
  const upNow = () => up.classList.toggle("on", scrollY > innerHeight * 1.5);
  addEventListener("scroll", upNow, { passive: true });
  upNow();
  up.addEventListener("click", () => { scrollTo({ top: 0, behavior: motion() }); up.blur(); });
  // A logo in the moving strip opens its imprint and goes down to its books.
  document.querySelectorAll(".mark").forEach((m) => m.addEventListener("click", () => {
    show(m.dataset.pub, false);
    requestAnimationFrame(() => { // after the tab row has moved to the imprint's tab
      const top = $("katalog").getBoundingClientRect().top + scrollY - document.querySelector(".tabs").offsetHeight;
      scrollTo({ top, behavior: motion() });
    });
  }));

  // The strip moves by itself (not for readers who asked their device for less
  // motion) and can be pulled sideways with the mouse or a finger; let go with
  // a flick and it glides on, then carries on by itself. It stops while the
  // mouse is on it. The logos are there three times, so it never runs out.
  {
    const strip = document.querySelector(".marks"), track = strip.querySelector(".track");
    const SPEED = 30, calm = matchMedia("(prefers-reduced-motion:reduce)"); // pixels a second
    let width = 0, x = 0, speed = 0, hold = null, pulled = false, over = false, focused = false, rest = 0, last = 0;
    const measure = () => { width = track.firstElementChild.getBoundingClientRect().width; };
    const slide = () => {
      if (width) x = ((x % width) + width) % width;
      track.style.transform = `translate3d(${-x}px,0,0)`;
    };
    function tick(now) {
      const dt = Math.min(64, now - (last || now)) / 1000;
      last = now;
      if (!hold) {
        if (Math.abs(speed) > 8) { x += speed * dt; speed *= Math.pow(0.04, dt); rest = now + 1200; }
        else if (!over && !focused && now > rest && !calm.matches) x += SPEED * dt;
        slide();
      }
      requestAnimationFrame(tick);
    }
    strip.addEventListener("pointerdown", (e) => {
      if (e.button) return;
      hold = { id: e.pointerId, from: e.clientX, x, at: e.clientX, t: e.timeStamp };
      pulled = false; speed = 0;
    });
    addEventListener("pointermove", (e) => {
      if (!hold || e.pointerId !== hold.id) return;
      const moved = e.clientX - hold.from;
      if (!pulled && Math.abs(moved) > 6) {
        pulled = true;
        strip.classList.add("held");
        try { strip.setPointerCapture(e.pointerId); } catch (err) { /* the pointer is already gone */ }
      }
      if (!pulled) return;
      speed = -(e.clientX - hold.at) / Math.max(1, e.timeStamp - hold.t) * 1000;
      hold.at = e.clientX; hold.t = e.timeStamp;
      x = hold.x - moved;
      slide();
    });
    const letGo = (e) => {
      if (!hold || e.pointerId !== hold.id) return;
      if (!pulled || e.timeStamp - hold.t > 90) speed = 0; // held still before letting go: no glide
      hold = null; rest = performance.now() + 1200;
      strip.classList.remove("held");
    };
    addEventListener("pointerup", letGo);
    addEventListener("pointercancel", letGo);
    strip.addEventListener("click", (e) => { // a pull is not a click on the logo under it
      if (pulled) { e.preventDefault(); e.stopImmediatePropagation(); pulled = false; }
    }, true);
    strip.addEventListener("pointerenter", (e) => { if (e.pointerType === "mouse") over = true; });
    strip.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") over = false; });
    // A logo reached with the Tab key comes into view and the strip waits. Not
    // one the mouse or a finger pressed: moving it from under the pointer
    // would lose the click.
    strip.addEventListener("focusin", (e) => {
      if (!e.target.matches(":focus-visible")) return;
      focused = true;
      strip.scrollLeft = 0;
      const b = e.target.closest(".mark");
      // Not below 0: that would wrap round to a copy, and the logo itself would be out of sight.
      if (b) { x = Math.max(0, b.offsetLeft - (strip.clientWidth - b.offsetWidth) / 2); slide(); }
    });
    strip.addEventListener("focusout", () => { focused = false; });
    addEventListener("resize", () => { measure(); slide(); });
    measure();
    requestAnimationFrame(tick);
  }
  [catPick, stPick].forEach((p) => {
    p.addEventListener("change", () => { apply(); remember(); toTop(); });
    // The × next to a picker takes its choice away.
    p.nextElementSibling.addEventListener("click", () => { p.value = ""; apply(); remember(); p.focus(); });
  });

  // The imprints that don't fit scroll sideways; arrows show there are more.
  const row = document.querySelector(".pubs"), toLeft = document.querySelector(".sc.l"), toRight = document.querySelector(".sc.r");
  const arrows = () => {
    toLeft.hidden = row.scrollLeft < 4;
    toRight.hidden = row.scrollLeft + row.clientWidth > row.scrollWidth - 4;
  };
  row.addEventListener("scroll", arrows, { passive: true });
  addEventListener("resize", arrows);
  toLeft.addEventListener("click", () => row.scrollBy({ left: -row.clientWidth * 0.7, behavior: "smooth" }));
  toRight.addEventListener("click", () => row.scrollBy({ left: row.clientWidth * 0.7, behavior: "smooth" }));
  arrows();
  search.addEventListener("input", () => { apply(); toTop(); });
  search.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && search.value) { e.preventDefault(); search.value = ""; apply(); }
  });
  search.form.addEventListener("submit", (e) => { e.preventDefault(); search.blur(); });
  const params = new URLSearchParams(location.search);
  if ([...catPick.options].some((o) => o.value && o.value === params.get("category"))) catPick.value = params.get("category");
  if (["active", "inactive"].includes(params.get("status"))) stPick.value = params.get("status");
  show(params.get("imprint") || "all", false);

  // The book card. Previous and next go through the books that match, in the
  // page's order; the next card is made if the reader has not scrolled to it yet.
  const place = (btn) => matches.indexOf(byIsbn.get(btn.dataset.isbn));

  // Descriptions, in English and Turkish, are in ten files by the ISBN's last
  // digit. A card fetches its own one, from the moment the pointer is on the
  // book, so a phone never downloads them all.
  const langs = $("c-langs");
  const shards = new Map(), loaded = new Map();
  let lang = "en";
  try { if (localStorage.getItem("catalogue-lang") === "tr") lang = "tr"; } catch (err) { /* private mode */ }
  function textsFor(isbn) {
    const d = isbn.slice(-1);
    if (!shards.has(d)) {
      shards.set(d, fetch($("katalog").dataset.texts.replace("{n}", d))
        .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then((t) => { loaded.set(d, t); return t; })
        .catch(() => { shards.delete(d); return null; }));
    }
    return shards.get(d);
  }
  $("katalog").addEventListener("pointerover", (e) => {
    const btn = e.target.closest(".bk");
    if (btn) textsFor(btn.dataset.isbn);
  }, { passive: true });

  // English first, or Turkish if the reader chose it. A book without an
  // English description says one is coming.
  function showText() {
    const shard = current && loaded.get(current.dataset.isbn.slice(-1));
    if (!shard) { descBox.hidden = true; return; }
    const entry = shard[current.dataset.isbn] || {};
    const use = lang === "tr" && entry.tr ? "tr" : "en";
    const list = entry[use];
    langs.hidden = !entry.tr;
    langs.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === use)));
    more.hidden = true;
    text.classList.remove("open", "clamped");
    descBox.hidden = false;
    text.lang = use;
    if (!list) {
      text.replaceChildren(Object.assign(document.createElement("p"), { className: "soon", textContent: "English description coming soon." }));
      return;
    }
    text.replaceChildren(...list.map((p) => Object.assign(document.createElement("p"), { textContent: p })));
    requestAnimationFrame(() => {
      const long = text.scrollHeight > text.clientHeight + 4;
      text.classList.toggle("clamped", long);
      more.hidden = !long;
    });
  }
  langs.addEventListener("click", (e) => {
    const b = e.target.closest("button[data-lang]");
    if (!b) return;
    lang = b.dataset.lang;
    try { localStorage.setItem("catalogue-lang", lang); } catch (err) { /* private mode */ }
    showText();
  });

  function fact(label, value) {
    if (Array.isArray(value)) {
      if (value.length > 1) label += "s";
      value = value.join(", ");
    }
    if (!value) return [];
    return [Object.assign(document.createElement("dt"), { textContent: label }),
            Object.assign(document.createElement("dd"), { textContent: value })];
  }

  function open(btn) {
    current = btn;
    const title = btn.querySelector("b").textContent;
    const note = notes[btn.dataset.isbn] || {};
    $("c-title").textContent = title;
    $("c-au").textContent = btn.querySelector(".au").textContent;
    const thumb = btn.querySelector(".cv img");
    if (thumb) {
      img.hidden = false; none.hidden = true;
      img.src = thumb.currentSrc || thumb.src;
      img.classList.toggle("mock", thumb.parentNode.classList.contains("mock"));
    } else {
      img.hidden = true; img.removeAttribute("src");
      none.hidden = false; none.dataset.t = title;
    }
    $("c-facts").replaceChildren(
      ...fact("English title", note.t),
      ...fact("Original title", note.ot),
      ...fact("Imprint", (byIsbn.get(btn.dataset.isbn) || {}).pub?.dataset.name),
      ...fact("Category", note.c),
      ...fact("Format", note.f),
      ...fact("Pages", note.p),
      ...fact("Size", note.s),
      ...fact("Weight", note.w),
      ...fact("Published", note.pd),
      ...fact("Language", note.l),
      ...fact("Original language", note.ol),
      ...fact("Translator", note.tr),
      ...fact("Illustrator", note.il),
      ...fact("Editor", note.ed),
      ...fact("ISBN", btn.dataset.isbn),
      ...fact("Status", (btn.querySelector(".tag") || {}).textContent),
    );
    if (loaded.has(btn.dataset.isbn.slice(-1))) showText();
    else {
      descBox.hidden = true;
      textsFor(btn.dataset.isbn).then(() => { if (current === btn && dlg.open) showText(); });
    }
    const i = place(btn);
    prev.disabled = i <= 0;
    next.disabled = i < 0 || i >= matches.length - 1;
    [matches[i - 1], matches[i + 1]].forEach((b) => b && textsFor(b.isbn)); // ready for Previous and Next
    if (!dlg.open) dlg.showModal();
    dlg.scrollTop = 0;
  }

  function step(by) {
    const i = place(current);
    if (i < 0 || !matches[i + by]) return;
    if (i + by >= made) grow();
    open(matches[i + by].li.firstChild);
  }

  img.addEventListener("error", () => {
    img.hidden = true; none.hidden = false; none.dataset.t = $("c-title").textContent;
  });
  $("katalog").addEventListener("click", (e) => {
    const btn = e.target.closest(".bk");
    if (btn) open(btn);
  });
  prev.addEventListener("click", () => step(-1));
  next.addEventListener("click", () => step(1));
  more.addEventListener("click", () => {
    text.classList.add("open"); text.classList.remove("clamped"); more.hidden = true;
    dlg.querySelector(".x").focus({ preventScroll: true });
  });
  dlg.querySelector(".x").addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
  document.addEventListener("keydown", (e) => {
    if (!dlg.open || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === "ArrowLeft") step(-1);
    if (e.key === "ArrowRight") step(1);
  });
  dlg.addEventListener("close", () => {
    if (current) { current.focus({ preventScroll: true }); current.scrollIntoView({ block: "nearest" }); }
  });
})();
