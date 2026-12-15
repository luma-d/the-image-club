# The Image Club — editing & build

The website is generated from plain-markdown files in `content/`. Edit those
files, then run `python3 build.py` — it rewrites `docs/` (one flat page per
section: `index.html`, `about.html`, `workshops.html`, `journal.html`,
`membership.html`, `contact.html`) and refreshes the copied `css/`, `js/`,
`favicon.svg`, `assets/` and `CNAME` inside `docs/`. **`docs/` is what GitHub
Pages serves** (from the `main` branch).

## Pages

The site is multi-page. The nav (and each page's section label) comes from
`content/nav.md`, one label per line, in order — it drives both the top bar
and the heading on each page:

| Page | Content file(s) |
|---|---|
| `index.html` | `hero.md` (tagline + pill) + footer |
| `about.html` | `about.md` (+ founder figure) |
| `workshops.html` | `workshops.md` (intro, cards, carousel) |
| `journal.html` | `journal.md` |
| `membership.html` | `membership.md` (+ Instagram button) |
| `contact.html` | `contact.md` (+ location/email lines) |

`nav.md` still drives the nav and the section labels; each page's heading is
the matching nav label. The hero pill links to `membership.html`; the brand
links to `index.html`.

## Content files

| File | What it holds |
|---|---|
| `content/hero.md` | paragraph 1 = hero tagline, paragraph 2 = pill text |
| `content/about.md` | about paragraphs; a line starting `> ` becomes the italic closer |
| `content/workshops.md` | paragraph 1 = intro; then one `### Card title` per workshop card, optionally followed by a description paragraph (cards numbered 01–03 automatically) |
| `content/journal.md` | body paragraphs (the section title comes from `nav.md`) |
| `content/membership.md` | body paragraphs (the section title comes from `nav.md`; the Instagram button label is fixed in `build.py`) |
| `content/contact.md` | body paragraphs (the section title comes from `nav.md`; the location line, email and Instagram handle are fixed in `build.py`) |
| `content/footer.md` | footer lines, one per line; joined with `<br>` in the output |
| `content/nav.md` | nav link labels, one per line, in order: About, Workshops, Community Journal, Membership, Contact |
| `content/edition-01.md` | every word of the Edition 01 page and the shared Baraa Salih pop-up |
| `content/diaries-photographers.md` | the fifteen photographers' bios: one `### Name` line per person, then `location:`, `title:`, `place:`, `blurb:`, `desc:`, `alt:` lines (optional: `quote:`, `medium:`, `note:`) |
| `content/diaries-curator.md` | the guest curator: `### name`, `### bio` (one paragraph per blank-line block), `### photographs` (one description per blank-line block) |
| `content/diaries-labels.md` | every other word of the Selected Works pages and the journal: cover, contents, notes, gallery heading and buttons, one `name: text` line each |

## Markdown format

Every content file has exactly two blocks:

```
## en
(English text)

## ar
(Arabic text)
```

Rules:

- Paragraphs are separated by a blank line.
- `build.py` escapes everything for HTML and wraps each line/paragraph in
  `<span class="en">…</span><span class="ar" lang="ar" dir="rtl">…</span>` —
  you never need to write HTML or `<span>` tags yourself.
- The language toggle, section labels (`01 — About` …), logo SVGs, film
  strips, photo carousel and the Instagram link are fixed in `build.py`;
  they are not part of the content files.
- In `footer.md` and `nav.md` each line is one item — no blank lines inside
  the block.

## Build & preview

```
python3 build.py     # rebuild docs/ from content/ (prints every file written)
./start.sh           # rebuild, then serve docs/ on http://127.0.0.1:8000 + cloudflared demo URL
```

`build.py` is pure Python 3 stdlib, idempotent, and takes no arguments.

## ملاحظة بالعربية

تحرير النصوص يتم داخل ملفات `content/` كنصٍّ عادي، ثم يُشغَّل
`python3 build.py` لإعادة بناء الصفحات النهائية داخل مجلد `docs/` — وهو
المجلّد الذي ينشره GitHub Pages من فرع `main`.

## Editing the text (no technical skills needed)

1. Open https://github.com/luma-d/the-image-club/tree/master/content
2. Click a file (e.g. `about.md`), then the **pencil icon** to edit.
3. Change the text between `## en` (English) and `## ar` (Arabic), then **Commit changes**.
4. The site rebuilds and publishes by itself within about a minute — no commands, no uploads.

Rules to keep in the files:
- Keep the `## en` and `## ar` headings. (If they ever get renamed to
  `## English` / `## Arabic` / `## عربي`, the build still understands them.)
- Separate paragraphs with a blank line.
- In `workshops.md`, each workshop is a `### Title` line; the description
  under it is optional — delete it freely.
- In `about.md`, a line starting with `> ` is the italic closing line.
- In `diaries-photographers.md`, each person starts with `### Name` and the
  text under it is written as `field: text`; leave a field out to hide it.
- In `diaries-labels.md`, change only the text after the colon — the names on
  the left stay as they are.
- Don't rename or delete the files.

Everything else is free-form: change any text, add or remove paragraphs,
add new sections — the site republishes regardless. If something in a file
is unclear, the build still publishes the site and leaves a note in the
Actions log saying what to look at.

## Photos (add / replace / remove)

Photos live in the `assets/gallery/` folder and the carousel shows every image in it, sorted by filename. To manage them from the browser:

- **Replace a photo:** open `assets/gallery/`, click the file (e.g. `05.jpg`) → **Edit (pencil)** is not for images — instead: delete the old file (trash icon) and use **Add file → Upload files** to upload the new one **with the same name**.
- **Add a photo:** **Add file → Upload files** into `assets/gallery/`. Name it with the next number (`13.jpg`, `14.jpg`, …) to control its position in the carousel.
- **Remove a photo:** open the file in `assets/gallery/` and click the trash icon.
- Upload big phone/WhatsApp photos as-is — they are resized and compressed automatically when the site publishes.
- Optionally describe each photo (one line per image, in order) in `content/gallery.md` — this helps screen readers and Google.

## Deploying from your computer (optional)

Edit the files in `content/`, then run:

```
./deploy.sh "what changed"
```

That rebuilds `docs/`, pushes the source, and publishes to https://luma-d.github.io/the-image-club/
