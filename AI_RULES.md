# AI Rules — The Image Club

A bilingual (English / Arabic) static marketing site for a photography club in Damascus.
Content lives in Markdown; a single Python script turns it into HTML published on GitHub Pages.

## Tech stack

- **Static site generator:** `build.py`, pure Python 3 standard library (no pip installs). It reads `content/*.md` and writes one HTML page per section into `docs/`.
- **Output target:** `docs/` is the published site (GitHub Pages, `gh-pages` branch). It is generated — never hand-edit files in `docs/`.
- **Content format:** plain Markdown in `content/`, one file per page, always split into two blocks: `## en` then `## ar`.
- **Markup:** HTML fragments (base template + per-page templates) are Python string constants inside `build.py`; placeholders are filled with the `.sub()` helper.
- **Styling:** one hand-written CSS file, `css/style.css` (custom properties for the palette, plain selectors, `@media` breakpoints). No CSS framework, no preprocessor.
- **Behavior:** one small vanilla JS file, `js/main.js` (nav toggle, language switch persisted in `localStorage`, carousel buttons, curator popup, smooth anchors).
- **Localisation:** both languages ship in the same DOM — every piece of text is a paired `<span class="en">…</span><span class="ar" lang="ar" dir="rtl">…</span>`, and `html.lang-ar` (set by JS) shows the Arabic side.
- **Tooling scripts:** `start.sh` (rebuild + serve `docs/` on port 8000), `deploy.sh` (rebuild, commit, push, publish), `optimize-images.sh` (resize/compress gallery photos), `server.js` (dependency-free Node static server for the preview panel, started by `npm run dev`, which rebuilds `docs/` first).
- **Assets:** static files in `assets/` (`gallery/`, `journal/`, `about/`), copied verbatim into `docs/` on every build. The workshop carousel lists `assets/gallery/*` sorted by filename.

## Library rules

Use (already wired up):

- **Python 3 stdlib only** (`html`, `re`, `shutil`, `pathlib`, `itertools`) in `build.py`. Do not add third-party imports or a `requirements.txt` for the build.
- **Pillow (PIL)** — only inside `optimize-images.sh`, for EXIF-rotating and compressing uploaded photos. Do not import it anywhere else.
- **Google Fonts** — Cormorant Garamond (Latin) and Amiri (Arabic), loaded via a `<link>` in the base template. Add or change webfonts there, not with `@font-face` downloads.
- **Browser APIs** — plain DOM, `localStorage`, `scrollBy`. No polyfills.

Do not use:

- **Any JavaScript framework or library** — no React, Vue, Svelte, jQuery, or npm packages. Behavior is ~80 lines of vanilla JS; extend `js/main.js` instead.
- **Any CSS framework or utility layer** — no Tailwind, Bootstrap, Sass, or CSS-in-JS. Write plain CSS in `css/style.css` using the existing palette variables.
- **Component / icon libraries** — no shadcn/ui, Radix, or icon packs. Icons and logos are inline `<svg>` in `build.py`; copy that pattern.
- **Bundlers or build tooling** — no Vite, Webpack, PostCSS, or TypeScript. Files ship to the browser as written.
- **Runtime or API dependencies** — no server, database, fetch calls, analytics, or third-party embeds (except the Instagram links and Google Fonts).
- **Markdown/HTML libraries** — no `markdown`, `mistune`, `jinja2`. Parsing and escaping are done by hand with `str`/`html.escape` so the build stays dependency-free.

## Working rules

- Edit text in `content/*.md`, then run `python3 build.py` (or `./start.sh`). Never edit `docs/` directly — the next build wipes it.
- Every content edit must keep both `## en` and `## ar` blocks. Arabic and English text pair by position, so deleting a paragraph moves the pairing — keep the two blocks aligned.
- All user-facing text is bilingual. If you add a label (button, heading, alt text), add both languages; hardcoded UI strings live in `build.py` and use `pair("English", "العربية")`.
- Content is escaped with `html.escape` by the build. Never write raw HTML or `<span>` tags inside `content/` files.
- Keep page templates in `build.py` and the `pages` dict as the single source of routing; a new page = content file + template constant + entry in `pages` + label in `content/nav.md`.
- Prefer HTML + CSS for effects (scroll-driven reveal, film grain) over adding JS; guard motion with `@media (prefers-reduced-motion: no-preference)` so content stays visible for print, crawlers and older browsers.
- Preserve Arabic right-to-left handling: `direction: rtl` containers, `text-align` flips and `letter-spacing: 0` under `html.lang-ar` — mirror any new Latin-only styling there too.
- Images go in `assets/` and are referenced by relative path (`assets/gallery/01.jpg`). Compress large photos with `./optimize-images.sh` rather than committing multi-MB originals.
- Publishing auth lives only in the `GITHUB_TOKEN` environment variable. `deploy.sh` passes it to git with a one-shot credential helper; never hardcode a token, never put one in the remote URL, and never ask the user to paste one into chat.
- **The edition page is the single-DOM rule's one exception:** `edition-01.html` (English) and `edition-01-ar.html` (Arabic) each paste the carousel + flip-book journal blocks from `components/` verbatim at the foot of the page (each with scoped CSS and its own JSON). Those component files are site source, so the build never depends on the design handoff bundle. The edition page's own text (theme, curator, popup) is bilingual in the DOM with the normal `.en`/`.ar` spans, but the carousel and journal are single-language — because the two blocks share element ids, one language per page: `<html data-lang>` pins the language and `data-lang-alt` sends the language toggle to the other page.
- **Selected Works text lives in `content/`, not in the components.** `content/diaries-photographers.md` holds the fifteen bios (`### Name` + `field: text` lines), `content/diaries-curator.md` holds Baraa Salih (`### name` / `### bio` / `### photographs`), `content/diaries-labels.md` holds every other word — journal cover, contents, `notes.*`, `gallery.*` heading and buttons, `prevPage` / `nextPage` / `tapHint` (`key: text` lines, nested keys like `notes.back`, and `*word*` becomes `<em>` in `gallery.title`). `diaries_component()` merges those values over the `#ic-diaries-data` JSON before the page is assembled; the component's own copy of the text is only a fallback. Keep the structural keys in that JSON: photo/portrait paths, social links, `gender`, `focus`, `anchor`.
- `build.py`'s `selected_page()` splices the journal in at the carousel's `<!--IC-JOURNAL-->` marker, so the Selected Works page reads heading → journal → carousel; the journal's own script is moved after the carousel's because it needs `window.ICDiaries`.
- Selected-work photos live in `assets/journal/edition-01/` and `assets/journal/edition-01/selected/` (paths are absolute `/assets/...` inside the component JSON).
