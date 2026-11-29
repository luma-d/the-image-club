#!/usr/bin/env python3
"""Build docs/ from the plain-markdown files in content/.

Pure Python 3 standard library, no pip dependencies.

Each content file has two blocks, `## en` and `## ar`. This script
wraps every line/paragraph in the site's span structure
(<span class="en"> / <span class="ar" lang="ar" dir="rtl">),
escapes the text for HTML, and regenerates one page per section in
docs/ (index.html, about.html, workshops.html, journal.html,
membership.html, contact.html) from a shared base template. It also
copies css/, js/, favicon.svg and assets/ into docs/.
Idempotent: every run rebuilds docs/ from scratch.
"""

import html
import re
import shutil
import sys
from itertools import zip_longest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
DOCS = ROOT / "docs"

NAV_LINKS = ["about.html", "workshops.html", "journal.html", "membership.html", "contact.html"]

BASE = '''<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="description" content="The Image Club — a new home for photography coming to Damascus. Film developing, cyanotype and hands-on workshops; founded by Luma Darwish." />
<title>{TITLE}</title>
<meta name="theme-color" content="#141413" />
<link rel="icon" type="image/svg+xml" href="favicon.svg" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=Cormorant+Garamond:wght@500;600;700&display=swap" rel="stylesheet" />
<link rel="stylesheet" href="css/style.css" />
</head>
<body>
<a class="skip-link" href="#main"><span class="en">Skip to content</span><span class="ar" lang="ar" dir="rtl">تخطَّ إلى المحتوى</span></a>
<div id="grain" aria-hidden="true"></div>

<header class="site-nav">
  <div class="nav-inner">
    <a class="brand" href="index.html" aria-label="The Image Club — نادي الصورة">
      <svg class="logo-mark" viewBox="0 0 240 160" role="img" aria-label="The Image Club logo mark">
        <path d="M8 36 C 60 46, 180 46, 232 30" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round"/>
        <rect x="50" y="46" width="62" height="106" fill="none" stroke="currentColor" stroke-width="4"/>
        <rect x="124" y="46" width="64" height="102" fill="currentColor"/>
        <rect x="73" y="16" width="16" height="44" rx="2" class="pin"/>
        <rect x="148" y="16" width="16" height="44" rx="2" class="pin"/>
      </svg>
      <span class="brand-text">
        <span class="wordmark">The Image Club</span>
        <span class="wordmark-ar arabic" lang="ar" dir="rtl">نادي الصورة</span>
      </span>
    </a>
    <button class="hamburger" aria-label="Menu" aria-expanded="false"><span></span><span></span><span></span></button>
    <nav class="nav-links">
{NAV_LINKS}      <button class="lang-btn" id="langBtn" aria-label="Switch language — تبديل اللغة"><span class="en">العربية</span><span class="ar" lang="ar" dir="rtl">English</span></button>
      <a class="ig-link" href="https://www.instagram.com/the.image.club" aria-label="Instagram" target="_blank" rel="noopener">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="2" y="2" width="20" height="20" rx="5"/><circle cx="12" cy="12" r="4.2"/><circle cx="17.5" cy="6.5" r="1.1" fill="currentColor"/></svg>
      </a>
    </nav>
  </div>
</header>

<main id="main">
{MAIN}
</main>


<footer class="site-footer invert">
  <svg class="logo-badge" viewBox="-30 -66 300 300" role="img" aria-label="The Image Club logo badge">
    <circle cx="120" cy="84" r="145" fill="none" stroke="currentColor" stroke-width="2"/>
    <path d="M8 36 C 60 46, 180 46, 232 30" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round"/>
    <rect x="50" y="46" width="62" height="106" fill="none" stroke="currentColor" stroke-width="4"/>
    <rect x="124" y="46" width="64" height="102" fill="currentColor"/>
    <rect x="73" y="16" width="16" height="44" rx="2" class="pin"/>
    <rect x="148" y="16" width="16" height="44" rx="2" class="pin"/>
  </svg>
  <div class="footer-copy">
    <span class="en">{FOOTER_EN}</span>
    <span class="ar" lang="ar" dir="rtl">{FOOTER_AR}</span>
  </div>
</footer>

<script src="js/main.js"></script>
</body>
</html>
'''

INDEX_MAIN = '''  <section class="hero" id="top">
    <svg class="logo-mark hero-mark" viewBox="0 0 240 160" role="img" aria-label="The Image Club logo mark">
      <path d="M8 36 C 60 46, 180 46, 232 30" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round"/>
      <rect x="50" y="46" width="62" height="106" fill="none" stroke="currentColor" stroke-width="4"/>
      <rect x="124" y="46" width="64" height="102" fill="currentColor"/>
      <rect x="73" y="16" width="16" height="44" rx="2" class="pin"/>
      <rect x="148" y="16" width="16" height="44" rx="2" class="pin"/>
    </svg>
    <h1>The Image Club</h1>
    <p class="arabic arabic-lg" lang="ar" dir="rtl">نادي الصورة</p>
    <p class="tagline">{TAGLINE}</p>
    <a class="soon-pill" href="membership.html">{PILL}</a>
  </section>
'''

ABOUT_MAIN = '''  <section class="block invert" data-reveal id="about">
    <p class="section-label">{SEC1}</p>
{ABOUT_PARAS}  </section>
'''

WORKSHOPS_MAIN = '''  <section class="block" data-reveal id="workshops">
    <p class="section-label">{SEC2}</p>
    <p class="prose muted-prose">{WORKSHOPS_INTRO}</p>
    <div class="cards">
{CARDS}    </div>
    <div class="carousel" aria-label="Photos from our first workshops">
      <div class="car-track">
{CAROUSEL}      </div>
      <div class="car-controls">
        <button class="car-btn car-prev" aria-label="Previous photos">←</button>
        <button class="car-btn car-next" aria-label="Next photos">→</button>
      </div>
    </div>
  </section>
'''

JOURNAL_MAIN = '''  <section class="block invert" id="journal">
    <div class="journal-wrap">
      <div class="journal-banner">
        <div class="j-banner-text">
          <h1 class="j-title">{TITLE}</h1>
          <div class="j-rule" aria-hidden="true"></div>
          <p class="j-sub">{SUB}</p>
          <p class="j-tag">{TAG}</p>
        </div>
        <figure class="j-art">
          <img src="assets/journal/diaries-art.jpg" alt="Illustration of a man thinking in an armchair under a hanging lamp" loading="lazy" />
        </figure>
      </div>
      <p class="j-editions-label">{EDITIONS}</p>
      <article class="edition-card">
        <figure class="edition-photo">
          <img src="assets/journal/taxi.jpg" alt="A taxi seen from the street" loading="lazy" />
        </figure>
        <div class="edition-panel">
          <p class="edition-label">{EDITION_LABEL}</p>
          <h2 class="edition-title">{THEME_TITLE}</h2>
          <p class="edition-pill"><span class="pill-dot" aria-hidden="true"></span>{DEADLINE}</p>
          <p class="edition-desc">{DESC}</p>
          <button class="curator-chip" data-curator type="button" aria-haspopup="dialog">
            <img class="curator-avatar" src="assets/journal/baraa.jpg" alt="" />
            <span class="curator-chip-text">
              <span class="curator-chip-label">{CURATOR_LABEL}</span>
              <span class="curator-chip-name">{CURATOR_NAME}</span>
            </span>
          </button>
          <a class="edition-btn" href="edition-01.html">{BUTTON_LABEL}<span class="btn-arrow" aria-hidden="true">→</span></a>
        </div>
      </article>
      <div class="j-intro">
{INTRO}      </div>
      <div class="info-cards">
{CARDS}      </div>
      <div class="band">
        <p class="band-text">{BAND}</p>
        <a class="band-btn" href="https://www.instagram.com/the.image.club" target="_blank" rel="noopener">@THE.IMAGE.CLUB</a>
      </div>
    </div>
  </section>
{POPUP}'''

EDITION_MAIN = '''  <div class="subnav-wrap">
    <nav class="subnav" aria-label="Breadcrumb and sections">
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="journal.html">{BC_HOME}</a><span class="bc-sep" aria-hidden="true">/</span><span class="bc-current">{BC_CURRENT}</span>
      </nav>
      <nav class="anchor-links" aria-label="Page sections">
        <a href="#about">{A_THEME}</a>
        <a href="#curator">{A_CURATOR}</a>
        <a href="#open-call">{A_OPEN}</a>
        <a class="submit-link" href="{TALLY}" target="_blank" rel="noopener">{A_SUBMIT}</a>
      </nav>
    </nav>
  </div>

  <section class="ed-hero">
    <p class="ed-kicker">{HERO_KICKER}</p>
    <h1 class="ed-title">{HERO_TITLE}</h1>
    <div class="ed-mosaic">
      <figure class="ed-m-protest"><img src="assets/journal/protest.jpg" alt="Protest" loading="lazy" /></figure>
    </div>
    <p class="ed-caption">{HERO_CAPTION}</p>
  </section>

  <section class="ed-section" id="about">
    <p class="ed-label"><span class="ed-label-num">{ABOUT_NUM}</span>{ABOUT_LABEL}</p>
    <p class="ed-para">{ABOUT_P1}</p>
    <p class="ed-para">{ABOUT_P2}</p>
    <p class="ed-para">{ABOUT_P3}</p>
    <div class="ed-photo-row">
      <figure><img src="assets/journal/taxi.jpg" alt="A taxi seen from the street" loading="lazy" /></figure>
      <figure><img src="assets/journal/mosaic.jpg" alt="A dark street mosaic" loading="lazy" /></figure>
      <figure><img src="assets/journal/hate.jpg" alt="Protest poster" loading="lazy" /></figure>
      <figure><img src="assets/journal/crosswalk.jpg" alt="Crosswalk" loading="lazy" /></figure>
    </div>
  </section>

  <section class="ed-section" id="curator">
    <p class="ed-label"><span class="ed-label-num">{CURATOR_NUM}</span>{CURATOR_SECTION_LABEL}</p>
    <div class="ed-curator-card">
      <figure class="ed-portrait"><img src="assets/journal/baraa.jpg" alt="Portrait of Baraa Salih" loading="lazy" /></figure>
      <div class="ed-curator-text">
        <h2 class="ed-curator-name">{CURATOR_NAME}</h2>
        <p class="ed-curator-role">{CURATOR_ROLE}</p>
        <p class="ed-curator-bio">{CURATOR_BIO}</p>
        <div class="ed-gallery">
          <figure><img src="assets/journal/woman.jpg" alt="Woman waving" loading="lazy" /></figure>
          <figure><img src="assets/journal/swimmer.jpg" alt="Swimmer with arms outstretched" loading="lazy" /></figure>
          <figure><img src="assets/journal/kids.jpg" alt="Children in a street" loading="lazy" /></figure>
          <figure><img src="assets/journal/rubble.jpg" alt="Rubble and a motorcycle" loading="lazy" /></figure>
        </div>
        <p class="ed-caption">{GALLERY_CAPTION}</p>
        <button class="ed-outline-btn" data-curator type="button" aria-haspopup="dialog">{MORE_BTN}</button>
      </div>
    </div>
  </section>

  <section class="ed-section" id="open-call">
    <p class="ed-label"><span class="ed-label-num">{OPEN_NUM}</span>{OPEN_LABEL}</p>
    <div class="ed-opencall-grid">
      <div class="ed-details">
        <h3 class="ed-sub-title">{DETAILS_HEADING}</h3>
        <ol class="ed-detail-list">
{DETAILS_ITEMS}
        </ol>
        <div class="ed-howto">
          <h4 class="ed-howto-title">{HOWTO_HEAD}</h4>
          <p class="ed-howto-body">{HOWTO_BODY}</p>
        </div>
      </div>
      <aside class="ed-keydates">
        <h3 class="ed-kd-title">{KD_TITLE}</h3>
{KD_ROWS}
        <a class="ed-submit" href="{TALLY}" target="_blank" rel="noopener">{SUBMIT_LABEL}</a>
      </aside>
    </div>
  </section>

  <section class="ed-section">
    <p class="ed-label">{GUIDES_LABEL}</p>
{GUIDES_ROWS}
  </section>

  <section class="ed-cta">
    <div class="ed-cta-text">
      <h2 class="ed-cta-title">{CTA_TITLE}</h2>
      <p class="ed-cta-sub">{CTA_SUB}</p>
    </div>
    <a class="ed-submit" href="{TALLY}" target="_blank" rel="noopener">{CTA_BTN}</a>
  </section>
{POPUP}'''

MEMBERSHIP_MAIN = '''  <section class="block invert" id="membership">
    <p class="section-label">{SEC4}</p>
{MEMBERSHIP_BODY}    <a class="btn btn-outline" href="https://www.instagram.com/the.image.club" target="_blank" rel="noopener">{MEMBERSHIP_BTN}</a>
  </section>
'''

CONTACT_MAIN = '''  <section class="block" data-reveal id="contact">
    <p class="section-label">{SEC5}</p>
{CONTACT_BODY}    <p class="prose"><strong>{LOCATION}</strong></p>
    <p class="prose"><span class="ig-handle">@the.image.club</span> &nbsp;·&nbsp; <a class="mail" href="mailto:hi@theimageclub.org">hi@theimageclub.org</a></p>
  </section>
'''


LANG_HEADINGS = {
    "en": {"en", "english", "english (en)", "english(en)"},
    "ar": {"ar", "arabic", "عربي", "عربية", "العربية", "عربى"},
}


def parse_md(path: Path):
    """Return (en_lines, ar_lines): raw lines of the two language blocks.

    Tolerant of non-technical edits: a missing file, headings renamed to
    "## English" / "## Arabic" / "## عربي", a BOM, or text left outside
    any heading — all still publish, with a warning naming what to fix.
    """
    if not path.exists():
        print("warning: content/%s is missing; publishing without it" % path.name)
        return [], []
    text = path.read_text(encoding="utf-8-sig")
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    en, ar = [], []
    blocks = {"en": en, "ar": ar}
    mode, seen_heading, pre = None, False, []
    for line in text.splitlines():
        s = line.strip().rstrip(":：").strip().lower()
        if s.startswith("## "):
            name = s[3:].strip()
            seen_heading = True
            mode = next((lang for lang, names in LANG_HEADINGS.items()
                         if name in names), None)
            if mode is None:
                print("warning: content/%s has an unknown heading %r — text "
                      "under it is skipped (use ## en and ## ar)"
                      % (path.name, line.strip()))
            continue
        if mode:
            blocks[mode].append(line)
        elif not seen_heading:
            if line.strip():
                pre.append(line)
    if pre and not en:
        print("warning: content/%s has text before the first heading — "
              "treating it as English" % path.name)
        en[:0] = pre
    return en, ar


def paragraphs(lines):
    """Blank-line-separated paragraphs, each a single string.

    A `### ` heading line is always its own paragraph even without a blank
    line around it, and a `> ` line always starts a new paragraph — the
    GitHub web editor makes it easy to delete those blank lines by accident.
    """
    paras, cur = [], []
    for line in lines:
        s = line.strip()
        if s.startswith("### "):
            if cur:
                paras.append("\n".join(cur))
                cur = []
            paras.append(s)
        elif s.startswith("> ") and cur:
            paras.append("\n".join(cur))
            cur = [line]
        elif s == "":
            if cur:
                paras.append("\n".join(cur))
                cur = []
        else:
            cur.append(line)
    if cur:
        paras.append("\n".join(cur))
    return paras


def pair(en, ar):
    """The site's bilingual span structure; text escaped for HTML."""
    return ('<span class="en">%s</span>'
            '<span class="ar" lang="ar" dir="rtl">%s</span>'
            % (html.escape(en), html.escape(ar)))


def sub(template, **values):
    """Replace {KEY} placeholders without a format pass (content may contain braces)."""
    for key, value in values.items():
        template = template.replace("{" + key + "}", value)
    return template


def popup_markup(popup_en, popup_ar):
    """Shared Baraa Salih popup modal, included in both journal pages.

    popup_* are the parsed "popup" sections from content/edition-01.md:
    kicker, name, lead, bio paragraphs, Instagram button label, gallery
    caption. Missing strings become empty.
    """
    p_en = popup_en.get("paras", [])
    p_ar = popup_ar.get("paras", [])

    def at(lst, i):
        if i < 0:
            i += len(lst)
        if 0 <= i < len(lst):
            return lst[i]
        return ""

    kicker_en, kicker_ar = at(p_en, 0), at(p_ar, 0)
    name_en, name_ar = at(p_en, 1), at(p_ar, 1)
    lead_en, lead_ar = at(p_en, 2), at(p_ar, 2)
    ig_en, ig_ar = at(p_en, -2), at(p_ar, -2)
    caption_en, caption_ar = at(p_en, -1), at(p_ar, -1)
    bio_en = p_en[3:-2] if len(p_en) > 3 else []
    bio_ar = p_ar[3:-2] if len(p_ar) > 3 else []

    popup_text = [
        '        <p class="popup-kicker">%s</p>\n' % pair(kicker_en, kicker_ar),
        '        <h2 class="popup-name" id="popupName">%s</h2>\n' % pair(name_en, name_ar),
        '        <p class="popup-lead">%s</p>\n' % pair(lead_en, lead_ar),
    ]
    for en, ar in zip_longest(bio_en, bio_ar, fillvalue=""):
        popup_text.append('        <p class="popup-bio">%s</p>\n' % pair(en, ar))
    popup_text.append('        <a class="popup-ig" href="https://www.instagram.com/braa_salih1/" target="_blank" rel="noopener">%s</a>\n' % pair(ig_en, ig_ar))

    return (
        '  <div class="popup-overlay" id="curatorPopup" role="dialog" aria-modal="true" '
        'aria-labelledby="popupName" hidden>\n'
        '    <button class="popup-close" type="button" aria-label="Close">×</button>\n'
        '    <div class="popup-panel">\n'
        '      <figure class="popup-portrait"><img src="assets/journal/baraa.jpg" alt="Portrait of Baraa Salih" loading="lazy" /></figure>\n'
        '      <div class="popup-text">\n'
        + "".join(popup_text) +
        '      </div>\n'
        '      <div class="popup-gallery">\n'
        '        <figure><img src="assets/journal/woman.jpg" alt="Woman waving" loading="lazy" /></figure>\n'
        '        <figure><img src="assets/journal/swimmer.jpg" alt="Swimmer with arms outstretched" loading="lazy" /></figure>\n'
        '        <figure><img src="assets/journal/kids.jpg" alt="Children in a street" loading="lazy" /></figure>\n'
        '        <figure><img src="assets/journal/rubble.jpg" alt="Rubble and a motorcycle" loading="lazy" /></figure>\n'
        '      </div>\n'
        '      <p class="popup-caption">%s</p>\n' % pair(caption_en, caption_ar) +
        '    </div>\n'
        '  </div>\n'
    )


def ar_num(n):
    """Arabic-Indic digits, no punctuation: 1 -> ٠١."""
    return "".join("٠١٢٣٤٥٦٧٨٩"[int(d)] for d in str(n))


EDITION_SECTIONS = ["nav", "hero", "theme", "curator", "open-call",
                     "key-dates", "guidelines", "cta", "popup"]

# Sections whose paragraph count is fixed; extra paragraphs are ignored
# (with a warning) so a stray paragraph never silently reshuffles the page.
EXPECTED_PARAS = {"nav": 1, "hero": 3, "theme": 4, "open-call": 4,
                  "cta": 3, "popup": 7, "guidelines": 1}


def edition_split(lines):
    """Parse one language block of content/edition-01.md into named sections.

    Lenient (like journal_split): unknown ### headings warn, text outside any
    section is ignored, missing sections stay empty. Never crashes.

    Returns dict: section name -> {"paras": [...], "bullets": [...],
    "subblocks": [{"title": str, "bullets": [...]}]}.
    """
    sections = {}
    cur = None
    cur_sub = None
    pending = []
    pre = []

    def flush():
        nonlocal pending, cur, cur_sub
        if not pending:
            return
        text_lines = [l.strip() for l in pending]
        pending = []
        if cur is None:
            pre.extend(text_lines)
            return
        bullets = [l[2:].strip() for l in text_lines if l.startswith("- ")]
        others = [l for l in text_lines if not l.startswith("- ")]
        if cur_sub is not None:
            cur_sub["bullets"].extend(bullets)
            if others:
                cur_sub["bullets"].extend(others)
            return
        if bullets and not others:
            sections[cur]["bullets"].extend(bullets)
        elif bullets and others:
            sections[cur]["paras"].append(" ".join(others))
            sections[cur]["bullets"].extend(bullets)
        else:
            sections[cur]["paras"].append(" ".join(others))

    for line in lines:
        s = line.strip()
        if s.startswith("### "):
            flush()
            cur_sub = None
            name = s[4:].strip().lower()
            if name in EDITION_SECTIONS:
                cur = name
                sections.setdefault(name, {"paras": [], "bullets": [], "subblocks": []})
            else:
                print("warning: content/edition-01.md has unknown section %r — text under it is ignored (use %s)"
                      % (s[4:].strip(), ", ".join(EDITION_SECTIONS)), file=sys.stderr)
                cur = None
            continue
        if s.startswith("#### "):
            flush()
            if cur is not None:
                cur_sub = {"title": s[5:].strip(), "bullets": []}
                sections[cur]["subblocks"].append(cur_sub)
            else:
                print("warning: content/edition-01.md has a #### block outside a known section — ignored",
                      file=sys.stderr)
                cur_sub = None
            continue
        if s == "":
            flush()
            continue
        pending.append(line)
    flush()
    if pre:
        print("warning: content/edition-01.md has text outside known sections — ignoring it",
              file=sys.stderr)
    return sections


def _section_content(sec):
    return (sec or {}).get("paras") or (sec or {}).get("bullets") or (sec or {}).get("subblocks")


def _para(sec, i):
    paras = (sec or {}).get("paras", [])
    if i < 0:
        i += len(paras)
    if 0 <= i < len(paras):
        return paras[i]
    return ""


def _kv_rows(sec_en, sec_ar):
    """Key-dates rows: each paragraph with a colon is a "Label: Value" line."""
    def split(lines):
        out = []
        for line in lines:
            if ":" in line:
                label, value = line.split(":", 1)
                out.append((label.strip(), value.strip()))
        return out
    p_en = (sec_en or {}).get("paras", [])
    p_ar = (sec_ar or {}).get("paras", [])
    rows = []
    for en, ar in zip_longest(split(p_en[1:]), split(p_ar[1:]), fillvalue=None):
        le = en[0] if en else ""
        ve = en[1] if en else ""
        la = ar[0] if ar else ""
        va = ar[1] if ar else ""
        rows.append('        <div class="ed-kd-row"><span class="ed-kd-label">%s</span><span class="ed-kd-value">%s</span></div>'
                    % (pair(le, la), pair(ve, va)))
    submit_en = next((p for p in reversed(p_en[1:]) if ":" not in p), "")
    submit_ar = next((p for p in reversed(p_ar[1:]) if ":" not in p), "")
    return "\n".join(rows), submit_en, submit_ar


def _details_items(sec_en, sec_ar):
    bullets_en = (sec_en or {}).get("bullets", [])
    bullets_ar = (sec_ar or {}).get("bullets", [])
    items = []
    for i, (en, ar) in enumerate(zip_longest(bullets_en, bullets_ar, fillvalue="")):
        items.append('          <li><span class="ed-detail-num">%s</span><span class="ed-detail-text">%s</span></li>'
                     % (pair("%02d" % (i + 1), ar_num("%02d" % (i + 1))), pair(en, ar)))
    return "\n".join(items)


def _guidelines_rows(sec_en, sec_ar):
    """Guidelines sub-blocks, chunked into rows of up to 3."""
    sub_en = (sec_en or {}).get("subblocks", [])
    sub_ar = (sec_ar or {}).get("subblocks", [])
    if len(sub_en) != len(sub_ar):
        print("warning: content/edition-01.md guidelines has %d en blocks but %d ar blocks — pairing what matches"
              % (len(sub_en), len(sub_ar)), file=sys.stderr)
    pairs = list(zip_longest(sub_en, sub_ar, fillvalue=None))
    parts = []
    for i in range(0, len(pairs), 3):
        blocks = []
        for en_b, ar_b in pairs[i:i + 3]:
            en_t = en_b["title"] if en_b else ""
            ar_t = ar_b["title"] if ar_b else ""
            en_bullets = en_b["bullets"] if en_b else []
            ar_bullets = ar_b["bullets"] if ar_b else []
            if len(en_bullets) != len(ar_bullets):
                print("warning: content/edition-01.md guidelines block %r has %d en bullets but %d ar bullets"
                      % (en_t or ar_t, len(en_bullets), len(ar_bullets)), file=sys.stderr)
            items = "".join('          <li>%s</li>\n' % pair(e, a)
                            for e, a in zip_longest(en_bullets, ar_bullets, fillvalue=""))
            blocks.append(
                '      <article class="ed-guide">\n'
                '        <h3>%s</h3>\n'
                '        <ul>\n'
                '%s'
                '        </ul>\n'
                '      </article>' % (pair(en_t, ar_t), items))
        parts.append(
            '    <div class="ed-guide-row ed-guide-row-%d">\n' % len(blocks) +
            "\n".join(blocks) + "\n    </div>")
    return "\n".join(parts)


def edition_values(ed_en, ed_ar, popup_html):
    """Build the EDITION_MAIN values dict from parsed edition-01.md sections."""
    TALLY = "https://tally.so/r/4ar4Ao"

    for label, sec in (("en", ed_en), ("ar", ed_ar)):
        missing = [name for name in EDITION_SECTIONS
                   if not _section_content(sec.get(name))]
        if missing:
            print("warning: content/edition-01.md (%s) missing sections: %s — publishing with empty strings"
                  % (label, ", ".join(missing)), file=sys.stderr)
        for name, expected in EXPECTED_PARAS.items():
            sec_paras = (sec.get(name) or {}).get("paras", [])
            if len(sec_paras) > expected:
                print("warning: content/edition-01.md (%s) section %r has %d paragraphs; expected %d — extras ignored"
                      % (label, name, len(sec_paras), expected), file=sys.stderr)

    # nav
    nav_en, nav_ar = ed_en.get("nav") or {}, ed_ar.get("nav") or {}
    bc_current = (_para(nav_en, 0), _para(nav_ar, 0))
    anchors_en = nav_en.get("bullets", [])
    anchors_ar = nav_ar.get("bullets", [])
    def anchor(i):
        return (anchors_en[i] if i < len(anchors_en) else "",
                anchors_ar[i] if i < len(anchors_ar) else "")

    # hero / theme / curator / open-call / key-dates / cta
    hero_en, hero_ar = ed_en.get("hero") or {}, ed_ar.get("hero") or {}
    theme_en, theme_ar = ed_en.get("theme") or {}, ed_ar.get("theme") or {}
    curator_en, curator_ar = ed_en.get("curator") or {}, ed_ar.get("curator") or {}
    open_en, open_ar = ed_en.get("open-call") or {}, ed_ar.get("open-call") or {}
    kd_en, kd_ar = ed_en.get("key-dates") or {}, ed_ar.get("key-dates") or {}
    cta_en, cta_ar = ed_en.get("cta") or {}, ed_ar.get("cta") or {}
    guides_en, guides_ar = ed_en.get("guidelines") or {}, ed_ar.get("guidelines") or {}

    def para(sec, i):
        paras = sec.get("paras", [])
        if i < 0:
            i += len(paras)
        if 0 <= i < len(paras):
            return paras[i]
        return ""

    def bio_paras(sec):
        paras = sec.get("paras", [])
        return paras[3:-2] if len(paras) > 3 else []

    kd_rows, submit_en, submit_ar = _kv_rows(kd_en, kd_ar)

    curator_bio_en = bio_paras(curator_en)
    curator_bio_ar = bio_paras(curator_ar)

    return {
        "TALLY": TALLY,
        "POPUP": popup_html,
        "BC_HOME": pair("Diaries", "يوميات"),
        "BC_CURRENT": pair(*bc_current),
        "A_THEME": pair(*anchor(0)),
        "A_CURATOR": pair(*anchor(1)),
        "A_OPEN": pair(*anchor(2)),
        "A_SUBMIT": pair(*anchor(3)),
        "HERO_KICKER": pair(para(hero_en, 0), para(hero_ar, 0)),
        "HERO_TITLE": pair(para(hero_en, 1), para(hero_ar, 1)),
        "HERO_CAPTION": pair(para(hero_en, 2), para(hero_ar, 2)),
        "ABOUT_NUM": pair("01", "٠١"),
        "ABOUT_LABEL": pair(para(theme_en, 0), para(theme_ar, 0)),
        "ABOUT_P1": pair(para(theme_en, 1), para(theme_ar, 1)),
        "ABOUT_P2": pair(para(theme_en, 2), para(theme_ar, 2)),
        "ABOUT_P3": pair(para(theme_en, 3), para(theme_ar, 3)),
        "CURATOR_NUM": pair("02", "٠٢"),
        "CURATOR_SECTION_LABEL": pair(para(curator_en, 0), para(curator_ar, 0)),
        "CURATOR_NAME": pair(para(curator_en, 1), para(curator_ar, 1)),
        "CURATOR_ROLE": pair(para(curator_en, 2), para(curator_ar, 2)),
        "CURATOR_BIO": pair(" ".join(curator_bio_en), " ".join(curator_bio_ar)),
        "GALLERY_CAPTION": pair(para(curator_en, -2), para(curator_ar, -2)),
        "MORE_BTN": pair(para(curator_en, -1), para(curator_ar, -1)),
        "OPEN_NUM": pair("03", "٠٣"),
        "OPEN_LABEL": pair(para(open_en, 0), para(open_ar, 0)),
        "DETAILS_HEADING": pair(para(open_en, 1), para(open_ar, 1)),
        "DETAILS_ITEMS": _details_items(open_en, open_ar),
        "HOWTO_HEAD": pair(para(open_en, 2), para(open_ar, 2)),
        "HOWTO_BODY": pair(para(open_en, 3), para(open_ar, 3)),
        "KD_TITLE": pair(para(kd_en, 0), para(kd_ar, 0)),
        "KD_ROWS": kd_rows,
        "SUBMIT_LABEL": pair(submit_en, submit_ar),
        "GUIDES_LABEL": pair(para(guides_en, 0), para(guides_ar, 0)),
        "GUIDES_ROWS": _guidelines_rows(guides_en, guides_ar),
        "CTA_TITLE": pair(para(cta_en, 0), para(cta_ar, 0)),
        "CTA_SUB": pair(para(cta_en, 1), para(cta_ar, 1)),
        "CTA_BTN": pair(para(cta_en, 2), para(cta_ar, 2)),
    }


def main():
    nav = parse_md(CONTENT / "nav.md")
    hero = parse_md(CONTENT / "hero.md")
    about = parse_md(CONTENT / "about.md")
    workshops = parse_md(CONTENT / "workshops.md")
    journal = parse_md(CONTENT / "journal.md")
    edition_en_lines, edition_ar_lines = parse_md(CONTENT / "edition-01.md")
    membership = parse_md(CONTENT / "membership.md")
    contact = parse_md(CONTENT / "contact.md")
    footer = parse_md(CONTENT / "footer.md")

    # Edition 01 page text (and the shared Baraa Salih popup) from
    # content/edition-01.md.
    ed_en = edition_split(edition_en_lines)
    ed_ar = edition_split(edition_ar_lines)
    popup_html = popup_markup(ed_en.get("popup", {}), ed_ar.get("popup", {}))

    # Nav: one label per line, fixed page hrefs in order. Blank lines ignored.
    nav = [[l for l in block if l.strip()] for block in nav]
    if len(nav[0]) != len(nav[1]) or len(nav[0]) != len(NAV_LINKS):
        print("warning: nav.md should have %d labels per language; publishing with what is there"
              % len(NAV_LINKS))
    nav_links = "".join(
        '      <a href="%s">%s</a>\n' % (href, pair(en, ar))
        for href, en, ar in zip_longest(NAV_LINKS, nav[0], nav[1], fillvalue="")
    )

    # Section labels reuse the nav.md labels, so editing a
    # label in nav.md updates both the top bar and the section heading.
    sec_labels = {
        i: ('<span class="en">%s</span>'
            '<span class="ar" lang="ar" dir="rtl">%s</span>'
            % (html.escape(en), html.escape(ar)))
        for i, (en, ar) in enumerate(zip_longest(nav[0], nav[1], fillvalue=""), 1)
    }

    # Hero: paragraph 1 = tagline, paragraph 2 = pill.
    hero_en, hero_ar = paragraphs(hero[0]), paragraphs(hero[1])
    if len(hero_en) < 2 or len(hero_ar) < 2:
        print("warning: hero.md should have a tagline and a pill line per language")
    hero_en += [""] * (2 - len(hero_en)) if len(hero_en) < 2 else []
    hero_ar += [""] * (2 - len(hero_ar)) if len(hero_ar) < 2 else []

    # About: `### ` headings split the text into sections; `> ` is the italic
    # closer. Sections pair by order (heading with heading) and paragraphs
    # pair within their section — merging or deleting paragraphs in one
    # language never shifts text in the other.
    def about_sections(paras):
        sections, head, body, closer = [], "", [], ""
        for p in paras:
            if p.startswith("### "):
                sections.append((head, body))
                head, body = p[4:], []
            elif p.startswith("> "):
                closer = p[2:]
            else:
                body.append(p)
        sections.append((head, body))
        return sections, closer

    a_sec_en, a_close_en = about_sections(paragraphs(about[0]))
    a_sec_ar, a_close_ar = about_sections(paragraphs(about[1]))
    if len(a_sec_en) != len(a_sec_ar):
        print("warning: about.md has %d en sections but %d ar sections — "
              "pairing what matches; extras show in one language only"
              % (len(a_sec_en), len(a_sec_ar)))

    def side(en, ar):
        """Class that hides a paragraph in the language it has no text for."""
        if en and not ar:
            return " en-only"
        if ar and not en:
            return " ar-only"
        return ""

    about_paras = []
    for (h_en, b_en), (h_ar, b_ar) in zip_longest(a_sec_en, a_sec_ar, fillvalue=("", [])):
        if h_en or h_ar:
            about_paras.append('    <h3 class="about-heading%s">%s</h3>\n'
                               % (side(h_en, h_ar), pair(h_en, h_ar)))
        for en, ar in zip_longest(b_en, b_ar, fillvalue=""):
            about_paras.append('    <p class="prose%s">%s</p>\n'
                               % (side(en, ar), pair(en, ar)))
    if a_close_en or a_close_ar:
        about_paras.append('    <p class="prose about-close%s">%s</p>\n'
                           % (side(a_close_en, a_close_ar), pair(a_close_en, a_close_ar)))

    # Founder photo right after the first About prose paragraph (if any).
    figure = ('    <figure class="about-figure">\n'
              '      <img src="assets/about/founder.png" alt="Luma Darwish, founder of The Image Club" loading="lazy" />\n'
              '    </figure>\n')
    for i, para in enumerate(about_paras):
        if para.startswith('    <p class="prose'):
            about_paras.insert(i + 1, figure)
            break

    # Workshops: intro paragraph, then `### Title` cards. A card body is
    # optional; titles and bodies are matched by position in the file, so
    # deleting a description never shifts text onto the wrong card.
    w_en, w_ar = paragraphs(workshops[0]), paragraphs(workshops[1])
    def cards_of(block):
        out, cur = [], None
        for p in block:
            if p.startswith("### "):
                cur = {"title": p[4:], "body": ""}
                out.append(cur)
            elif cur is not None and not cur["body"]:
                cur["body"] = p
        return out
    w_cards_en, w_cards_ar = cards_of(w_en), cards_of(w_ar)
    if len(w_cards_en) != len(w_cards_ar):
        print("warning: workshops.md has %d en cards but %d ar cards — pairing what matches"
              % (len(w_cards_en), len(w_cards_ar)))
    cards = []
    blank = {"title": "", "body": ""}
    for i, (c_en, c_ar) in enumerate(
            zip_longest(w_cards_en, w_cards_ar, fillvalue=blank), start=1):
        body = ('        <p>%s</p>\n' % pair(c_en["body"], c_ar["body"])
                if (c_en["body"] or c_ar["body"]) else "")
        cards.append(
            '      <article class="card" data-reveal>\n'
            '        <span class="card-num">%02d</span>\n'
            '        <h3>%s</h3>\n%s'
            '      </article>\n' % (i, pair(c_en["title"], c_ar["title"]), body))

    # Journal: paragraphs 1-3 are the banner (title, subtitle, tagline);
    # paragraph 4 is the editions label; paragraphs 5-9 are the edition card
    # (theme title, description, curator label, curator name, button label);
    # remaining paragraphs before the first ### heading are the intro; each
    # ### section is an info card (title + body); the > lines become the
    # Instagram band (button label hardcoded). Pairing is by position
    # (like about_sections); missing/extra sections warn, never crash.
    def journal_split(paras):
        banner = list(paras[:3])
        if len(banner) < 3:
            banner += [""] * (3 - len(banner))
        editions_label = paras[3] if len(paras) > 3 else ""
        card = list(paras[4:9])
        if len(card) < 5:
            card += [""] * (5 - len(card))
        rest = paras[9:]
        intro, sections, closers = [], [], []
        head, body, seen = None, [], False
        for para in rest:
            if para.startswith("### "):
                if seen:
                    sections.append((head, body))
                head, body = para[4:], []
                seen = True
            elif para.startswith("> "):
                closers.append(para[2:])
            elif not seen:
                intro.append(para)
            else:
                body.append(para)
        if seen:
            sections.append((head, body))
        return banner, editions_label, card, intro, sections, closers

    j_banner_en, j_label_en, j_card_en, j_intro_en, j_sec_en, j_close_en = journal_split(paragraphs(journal[0]))
    j_banner_ar, j_label_ar, j_card_ar, j_intro_ar, j_sec_ar, j_close_ar = journal_split(paragraphs(journal[1]))
    if len(j_sec_en) != len(j_sec_ar):
        print("warning: journal.md has %d en sections but %d ar sections — "
              "pairing what matches; extras show in one language only"
              % (len(j_sec_en), len(j_sec_ar)))

    def body_of(block_en, block_ar, name):
        if not block_en and not block_ar:
            print("warning: %s.md has no text" % name)
        return "".join(
            '    <p class="prose">%s</p>\n' % pair(en, ar)
            for en, ar in zip_longest(block_en, block_ar, fillvalue=""))

    intro_paras = "".join(
        '      <p class="prose j-intro-para">%s</p>\n' % pair(en, ar)
        for en, ar in zip_longest(j_intro_en, j_intro_ar, fillvalue=""))

    section_parts = []
    for i, ((h_en, b_en), (h_ar, b_ar)) in enumerate(
            zip_longest(j_sec_en, j_sec_ar, fillvalue=("", [])), start=1):
        body_en = " ".join(b for b in b_en if b)
        body_ar = " ".join(b for b in b_ar if b)
        section_parts.append('      <article class="info-card">\n'
                             '        <span class="info-num">%s</span>\n'
                             '        <h3 class="info-title">%s</h3>\n'
                             '        <p class="info-body">%s</p>\n'
                             '      </article>\n'
                             % (pair("%02d" % i, ar_num(i)),
                                pair(h_en, h_ar),
                                pair(body_en, body_ar)))
    journal_sections = "".join(section_parts)

    band_text_en = " ".join(c for c in j_close_en if c)
    band_text_ar = " ".join(c for c in j_close_ar if c)
    if not band_text_en and not band_text_ar:
        print("warning: journal.md has no Instagram band line (>)")

    m_en, m_ar = paragraphs(membership[0]), paragraphs(membership[1])
    membership_body = body_of(m_en, m_ar, "membership")

    c_en, c_ar = paragraphs(contact[0]), paragraphs(contact[1])
    contact_body = body_of(c_en, c_ar, "contact")

    # Carousel: one slide per image in assets/gallery/, sorted by filename.
    # Optional content/gallery.md: one alt-text line per image, same order.
    gallery_dir = ROOT / "assets" / "gallery"
    imgs = sorted(p.name for p in gallery_dir.iterdir()
                  if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"))
    alts = []
    gpath = CONTENT / "gallery.md"
    if gpath.exists():
        alts = [l.strip() for l in gpath.read_text(encoding="utf-8").splitlines()
                if l.strip() and not l.startswith("#")]
    carousel = "".join(
        '        <figure><img src="assets/gallery/%s" alt="%s" loading="lazy" decoding="async" /></figure>\n'
        % (name, html.escape(alts[i] if i < len(alts)
             else "From the club's workshops in Damascus, September 2026"))
        for i, name in enumerate(imgs))

    # Footer: one line per item, joined with <br>.
    footer_en = "<br />".join(html.escape(l) for l in footer[0] if l.strip())
    footer_ar = "<br />".join(html.escape(l) for l in footer[1] if l.strip())

    pages = {
        "index.html": (
            "The Image Club — نادي الصورة",
            INDEX_MAIN,
            {"TAGLINE": pair(hero_en[0], hero_ar[0]),
             "PILL": pair(hero_en[1], hero_ar[1])},
        ),
        "about.html": (
            "About — The Image Club",
            ABOUT_MAIN,
            {"SEC1": sec_labels.get(1, ""),
             "ABOUT_PARAS": "".join(about_paras)},
        ),
        "workshops.html": (
            "Workshops — The Image Club",
            WORKSHOPS_MAIN,
            {"SEC2": sec_labels.get(2, ""),
             "WORKSHOPS_INTRO": pair(w_en[0] if w_en else "", w_ar[0] if w_ar else ""),
             "CARDS": "".join(cards),
             "CAROUSEL": carousel},
        ),
        "journal.html": (
            "Journal — The Image Club",
            JOURNAL_MAIN,
            {"TITLE": pair(j_banner_en[0], j_banner_ar[0]),
             "SUB": pair(j_banner_en[1], j_banner_ar[1]),
             "TAG": pair(j_banner_en[2], j_banner_ar[2]),
             "EDITIONS": pair(j_label_en, j_label_ar),
             "EDITION_LABEL": pair("Edition 01", "العدد الأول"),
             "THEME_TITLE": pair(j_card_en[0], j_card_ar[0]),
             "DEADLINE": pair("Open call — Deadline December 10, 2026",
                              "دعوة مفتوحة — آخر موعد ١٠ ديسمبر ٢٠٢٦"),
             "DESC": pair(j_card_en[1], j_card_ar[1]),
             "CURATOR_LABEL": pair(j_card_en[2], j_card_ar[2]),
             "CURATOR_NAME": pair(j_card_en[3], j_card_ar[3]),
             "BUTTON_LABEL": pair(j_card_en[4], j_card_ar[4]),
             "INTRO": intro_paras,
             "CARDS": journal_sections,
             "BAND": pair(band_text_en, band_text_ar),
             "POPUP": popup_html},
        ),
        "edition-01.html": (
            "From the Streets — Diaries Edition 01 — The Image Club",
            EDITION_MAIN,
            edition_values(ed_en, ed_ar, popup_html),
        ),
        "membership.html": (
            "Membership — The Image Club",
            MEMBERSHIP_MAIN,
            {"SEC4": sec_labels.get(4, ""),
             "MEMBERSHIP_BODY": membership_body,
             "MEMBERSHIP_BTN": pair("Follow us on Instagram", "تابعونا على إنستغرام")},
        ),
        "contact.html": (
            "Contact — The Image Club",
            CONTACT_MAIN,
            {"SEC5": sec_labels.get(5, ""),
             "CONTACT_BODY": contact_body,
             "LOCATION": pair("Damascus, Syria", "دمشق، سوريا")},
        ),
    }

    # Rebuild docs/ from scratch (idempotent).
    if DOCS.exists():
        shutil.rmtree(DOCS)
    DOCS.mkdir(parents=True)

    written = []
    for name, (title, fragment, values) in pages.items():
        doc = sub(BASE, TITLE=title, NAV_LINKS=nav_links,
                  MAIN=sub(fragment, **values),
                  FOOTER_EN=footer_en, FOOTER_AR=footer_ar)
        (DOCS / name).write_text(doc, encoding="utf-8")
        written.append(DOCS / name)

    def copy_tree(src: Path, dst: Path):
        for p in sorted(src.rglob("*")):
            if not p.is_file():
                continue
            if "originals" in p.parts:
                continue  # keep optimizer originals out of the site output
            d = dst / p.relative_to(src)
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, d)
            written.append(d)

    copy_tree(ROOT / "css", DOCS / "css")
    copy_tree(ROOT / "js", DOCS / "js")
    shutil.copy2(ROOT / "favicon.svg", DOCS / "favicon.svg")
    written.append(DOCS / "favicon.svg")
    copy_tree(ROOT / "assets", DOCS / "assets")
    (DOCS / "CNAME").write_text("theimageclub.org\n", encoding="utf-8")
    written.append(DOCS / "CNAME")

    for d in sorted(written):
        print("wrote", d.relative_to(ROOT))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # never take the live site down over a build bug
        print("build failed: %s — the previous site stays published" % exc)
        raise SystemExit(1)
