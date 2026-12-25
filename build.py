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
import json
import re
import shutil
import sys
from itertools import zip_longest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
DOCS = ROOT / "docs"
COMPONENTS = ROOT / "components"


def component(name):
    """A finished block from components/, pasted verbatim.

    The blocks carry their own scoped CSS, markup and JS, so they are
    inserted after the template placeholders are filled (no escaping).
    """
    path = COMPONENTS / name
    if not path.exists():
        print("warning: %s is missing — the Selected Works page will be incomplete" % path)
        return ""
    return path.read_text(encoding="utf-8")


# Fields of one photographer in content/diaries-photographers.md: every one
# is optional except the `### Name` heading, and a missing line means the
# field is left out of the page (the JSON's own copy is never re-used).
PHOTO_FIELDS = ("location", "title", "place", "blurb", "desc", "alt", "quote", "medium", "note")

# Same fields in the order they are written back into the JSON: the text
# comes from the markdown files, everything else stays as the component has it.
PHOTO_ORDER = ("name", "gender", "location", "title", "place", "blurb", "desc", "alt",
               "quote", "medium", "note", "photo", "portrait", "socials", "focus", "more")

# Journal words that are not in the JSON yet (they are fixed in the markup today).
NEW_LABEL_KEYS = ("prevPage", "nextPage", "tapHint")

DIARIES_JSON = re.compile(
    r'(<script type="application/json" id="ic-diaries-data">\s*\n)(.*?)(\n</script>)',
    re.DOTALL)

FIELD_LINE = re.compile(r"^([A-Za-z][A-Za-z0-9]*)\s*:\s*(.*)$")
LABEL_LINE = re.compile(r"^([A-Za-z][A-Za-z0-9]*(?:\.[A-Za-z][A-Za-z0-9]*)?)\s*:\s*(.*)$")


def people_lines(lines, filename):
    """`### Name` blocks, each followed by `field: text` lines.

    Lenient like the other parsers: text under no heading is ignored, an
    unknown field name is reported and skipped, and a line that is not a
    `field: text` pair continues the field above it (so long bios wrap).
    """
    blocks, cur, key = [], None, None
    for raw in lines:
        s = raw.strip()
        if s == "###" or s.startswith("### "):
            cur = {"name": s[3:].strip(), "fields": {}}
            blocks.append(cur)
            key = None
            continue
        if not s:
            continue
        if cur is None:
            print("warning: content/%s has text before the first ### name — ignored" % filename)
            continue
        m = FIELD_LINE.match(s)
        if m:
            name = m.group(1).lower()
            if name in PHOTO_FIELDS:
                key = name
                cur["fields"][key] = m.group(2).strip()
            else:
                print("warning: content/%s has an unknown field %r — line ignored (use: %s)"
                      % (filename, m.group(1), ", ".join(PHOTO_FIELDS)))
                key = None
            continue
        if key:
            cur["fields"][key] = (cur["fields"][key] + " " + s).strip()
    return blocks


def curator_lines(lines, filename):
    """`### name`, `### bio` (one paragraph per blank-line block) and
    `### photographs` (one alt text per blank-line block) for the curator."""
    out = {"name": [], "bio": [], "photographs": []}
    cur, buf = None, []

    def flush():
        if cur and buf:
            out[cur].append(" ".join(buf))
            buf.clear()

    for raw in lines:
        s = raw.strip()
        if s == "###" or s.startswith("### "):
            flush()
            heading = s[3:].strip().lower()
            if heading in out:
                cur = heading
            else:
                print("warning: content/%s has an unknown section %r — ignored "
                      "(use: name, bio, photographs)" % (filename, s[3:].strip()))
                cur = None
            continue
        if not s:
            flush()
            continue
        if cur:
            buf.append(s)
    flush()
    return out


def label_lines(lines, known, filename):
    """Flat `key: text` lines; nested keys are written `notes.back: …`."""
    out, key = {}, None
    for raw in lines:
        s = raw.strip()
        if not s:
            continue
        m = LABEL_LINE.match(s)
        if m:
            if m.group(1) in known:
                key = m.group(1)
                out[key] = m.group(2).strip()
            else:
                print("warning: content/%s has an unknown label %r — line ignored"
                      % (filename, m.group(1)))
                key = None
            continue
        if key:
            out[key] = (out[key] + " " + s).strip()
    return out


def diaries_component(name, lang):
    """A carousel component whose #ic-diaries-data text comes from content/.

    The three diaries files hold every word the Selected Works page and the
    journal show — the fifteen bios, the curator and the journal's own words
    (cover, contents, handwritten notes, gallery heading and buttons). The
    JSON inside the component keeps the structure (photos, links, gender,
    image focus) and is the fallback if a content file disappears.
    """
    src = component(name)
    m = DIARIES_JSON.search(src)
    if not m:
        return src
    try:
        data = json.loads(m.group(2))
    except ValueError as exc:
        print("warning: components/%s has invalid JSON (%s) — publishing it unchanged"
              % (name, exc))
        return src
    i = 0 if lang == "en" else 1

    # The fifteen photographers, paired with the page by order.
    people = data.get("photographers", [])
    blocks = people_lines(parse_md(CONTENT / "diaries-photographers.md")[i],
                          "diaries-photographers.md")
    if not blocks:
        print("warning: content/diaries-photographers.md (%s) has no ### name blocks — "
              "the bios are not updated" % lang)
    elif len(blocks) != len(people):
        print("warning: content/diaries-photographers.md (%s) has %d names but the page "
              "has %d photographers — pairing what matches"
              % (lang, len(blocks), len(people)))
    for person, block in zip(people, blocks):
        merged = {}
        for key in PHOTO_ORDER:
            if key == "name":
                merged[key] = block["name"] or person.get("name", "")
            elif key in PHOTO_FIELDS:
                if block["fields"].get(key):
                    merged[key] = block["fields"][key]
            elif key in person:
                merged[key] = person[key]
        for key, value in person.items():  # anything structural we don't know about
            if key not in merged and key not in PHOTO_FIELDS and key != "name":
                merged[key] = value
        person.clear()
        person.update(merged)

    # Baraa Salih's pages in the journal.
    sections = curator_lines(parse_md(CONTENT / "diaries-curator.md")[i],
                             "diaries-curator.md")
    curator = data.get("curator") or {}
    if curator:
        name_text = " ".join(sections["name"]).strip()
        if name_text:
            curator["name"] = name_text
        if sections["bio"]:
            curator["bio"] = sections["bio"]
        else:
            print("warning: content/diaries-curator.md (%s) has no text under ### bio — "
                  "keeping the existing bio" % lang)
        alts = sections["photographs"]
        works = curator.get("works", [])
        if alts:
            if len(alts) != len(works):
                print("warning: content/diaries-curator.md (%s) has %d photographs but the "
                      "page has %d — pairing what matches" % (lang, len(alts), len(works)))
            for work, alt in zip(works, alts):
                work["alt"] = alt
        data["curator"] = curator

    # Cover, contents, notes and gallery words: `key: text` lines.
    labels = data.get("labels") or {}
    known = set(NEW_LABEL_KEYS)
    for key, value in labels.items():
        if isinstance(value, dict):
            known.update(key + "." + inner for inner in value)
        else:
            known.add(key)
    values = label_lines(parse_md(CONTENT / "diaries-labels.md")[i],
                         known, "diaries-labels.md")
    if not values:
        print("warning: content/diaries-labels.md (%s) has no `key: text` lines — "
              "the journal keeps the words it already has" % lang)
    for key, value in values.items():
        parts = key.split(".")
        target = labels
        for part in parts[:-1]:
            if not isinstance(target.get(part), dict):
                target[part] = {}
            target = target[part]
        text = html.escape(value, quote=False)
        if key == "gallery.title":  # *a word* in asterisks = the red italic words
            text = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", text)
        target[parts[-1]] = text

    body = json.dumps(data, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return src[:m.start(2)] + body + src[m.end(2):]


def selected_page(carousel_name, journal_name, lang):
    """Carousel + flip-book journal, ordered heading → journal → carousel.

    Embedded at the foot of the edition-01 page. The carousel script builds
    the track inside `#icg`, so the journal markup stays nested in that
    section; the journal's own CSS and script move to the end of the block
    so `window.ICDiaries` (defined by the carousel) already exists when the
    journal boots.
    """
    carousel = diaries_component(carousel_name, lang)
    journal = component(journal_name)
    if not carousel or not journal:
        return carousel + journal
    journal_css, journal_rest = journal.split('<section class="icb"', 1)
    journal_markup, journal_js = journal_rest.split('</section>', 1)
    head, rest = carousel.split('<!--IC-JOURNAL-->', 1)
    body, tail = rest.split('</section>', 1)
    return (journal_css + head
            + '<section class="icb"' + journal_markup + '</section>'
            + body + '</section>' + tail + journal_js)

NAV_LINKS = ["about.html", "workshops.html", "journal.html", "membership.html", "contact.html"]

BASE = '''<!DOCTYPE html>
<html {HTML_ATTRS}>
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="description" content="The Image Club — a new home for photography coming to Damascus. Film developing, cyanotype and hands-on workshops; founded by Luma Darwish." />
<title>{TITLE}</title>
<meta name="theme-color" content="#141413" />
<link rel="icon" type="image/svg+xml" href="favicon.svg" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=Cormorant+Garamond:wght@500;600;700&family=Inter:wght@400;500;600&family=IBM+Plex+Sans+Arabic:wght@400;500;600&display=swap" rel="stylesheet" />
<link rel="stylesheet" href="css/style.css?v=2" />
{EXTRA_CSS}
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
      <a class="ig-link" href="mailto:hi@theimageclub.org" aria-label="Email — البريد الإلكتروني">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>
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
  </section>

{HAPPENING}'''

ABOUT_MAIN = '''  <section class="block invert" data-reveal id="about">
    <p class="section-label">{SEC1}</p>
{ABOUT_PARAS}  </section>
'''

WORKSHOPS_MAIN = '''  <section class="block workshops-page" data-reveal id="workshops">
    <h1 class="ws-title">{SEC2}</h1>
    <div class="ws-panel">
      <p class="ws-intro">{WORKSHOPS_INTRO}</p>
      <div class="cards ws-cards">
{CARDS}      </div>
      <div class="carousel" aria-label="Photos from our first workshops">
        <div class="car-track">
{CAROUSEL}      </div>
        <div class="car-controls">
          <button class="car-btn car-prev" aria-label="Previous photo">←</button>
          <button class="car-btn car-next" aria-label="Next photo">→</button>
        </div>
      </div>
    </div>
    <p class="ws-next">{WORKSHOPS_NEXT}</p>
  </section>
'''

JOURNAL_MAIN = '''  <section class="block invert" id="journal">
    <div class="journal-wrap">
      <div class="journal-banner">
        <figure class="j-art">
          <img src="assets/journal/diaries-banner.jpg" alt="Illustration of a man thinking in an armchair under a hanging lamp" loading="lazy" />
        </figure>
        <div class="j-banner-text">
          <h1 class="j-title">{TITLE}</h1>
          <div class="j-rule" aria-hidden="true"></div>
          <p class="j-sub">{SUB}</p>
          <p class="j-tag">{TAG}</p>
        </div>
      </div>

      <article class="journal-feature">
        <div class="jf-grid">
          <figure><img src="assets/journal/edition-01/selected/01-photo.jpg" alt="Selected photograph I from Diaries Edition 01" loading="lazy" /></figure>
          <figure><img src="assets/journal/edition-01/selected/02-photo.jpg" alt="Selected photograph II from Diaries Edition 01" loading="lazy" /></figure>
          <figure><img src="assets/journal/edition-01/selected/03-photo.jpg" alt="Selected photograph III from Diaries Edition 01" loading="lazy" /></figure>
          <figure><img src="assets/journal/edition-01/selected/04-photo.jpg" alt="Selected photograph IV from Diaries Edition 01" loading="lazy" /></figure>
          <figure><img src="assets/journal/edition-01/selected/05-photo.jpg" alt="Selected photograph V from Diaries Edition 01" loading="lazy" /></figure>
          <figure><img src="assets/journal/edition-01/selected/06-photo.jpg" alt="Selected photograph VI from Diaries Edition 01" loading="lazy" /></figure>
        </div>
        <div class="jf-body">
          <h2 class="jf-title">{THEME_TITLE}</h2>
          <p class="jf-line">{DESC}</p>
          <a class="edition-btn" href="edition-01.html" data-href-ar="edition-01-ar.html">{BUTTON_LABEL}<span class="btn-arrow" aria-hidden="true">→</span></a>
        </div>
      </article>

      <article class="journal-next">
        <p class="jn-label">{NEXT_LABEL}</p>
        <p class="jn-line">{NEXT_LINE}</p>
        <p class="jn-follow">{NEXT_FOLLOW}</p>
      </article>

      <div class="info-cards">
{CARDS}      </div>

      <div class="band">
        <p class="band-text">{BAND}</p>
        <a class="band-btn" href="https://www.instagram.com/the.image.club" target="_blank" rel="noopener">@THE.IMAGE.CLUB</a>
      </div>
    </div>
  </section>
'''

EDITION_MAIN = '''  <div class="subnav-wrap">
    <nav class="subnav" aria-label="Breadcrumb and sections">
      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="journal.html">{BC_HOME}</a><span class="bc-sep" aria-hidden="true">/</span><span class="bc-current">{BC_CURRENT}</span>
      </nav>
      <nav class="anchor-links" aria-label="Page sections">
        <a href="#selected-work">{A_SELECTED}</a>
        <a href="#curator">{A_CURATOR}</a>
        <a href="#theme">{A_THEME}</a>
      </nav>
    </nav>
  </div>

  <section class="ed-hero">
    <h1 class="ed-title">{HERO_TITLE}</h1>
    <p class="ed-hero-line">{HERO_LINE}</p>
  </section>

{COMPONENTS}
  <section class="ed-section" id="curator">
    <p class="ed-label">{CURATOR_SECTION_LABEL}</p>
    <div class="ed-curator-box">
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
        <div class="ed-curator-foot">
          <p class="ed-caption">{GALLERY_CAPTION}</p>
          <button class="ed-outline-btn" data-curator type="button" aria-haspopup="dialog">{MORE_BTN}</button>
        </div>
      </div>
    </div>
  </section>

  <section class="ed-section" id="theme">
    <p class="ed-label">{THEME_LABEL}</p>
    <p class="ed-para">{THEME_P1}</p>
    <p class="ed-para">{THEME_P2}</p>
  </section>

  <div class="next-band">
    <p class="next-band-text">{NEXT_TEXT}</p>
    <a class="next-band-btn" href="https://www.instagram.com/the.image.club" target="_blank" rel="noopener">{NEXT_BTN}<span class="btn-arrow" aria-hidden="true">→</span></a>
  </div>
{POPUP}'''

MEMBERSHIP_MAIN = '''  <section class="block invert" id="membership">
    <p class="section-label">{SEC4}</p>
{MEMBERSHIP_BODY}    <div class="membership-btns">
      <a class="btn btn-outline" href="https://www.instagram.com/the.image.club" target="_blank" rel="noopener">{MEMBERSHIP_BTN}</a>
      <a class="btn btn-outline" href="contact.html#contribute" data-href-ar="contact.html#contribute-ar">{JOIN_BTN}</a>
    </div>
  </section>
'''

CONTACT_MAIN = '''  <div class="ic-contact ic-contact-en" dir="ltr" lang="en">

    <section class="ic-intro">
      <div>
        <p class="ic-kicker">Contact us</p>
        <h1 class="ic-serif">Let's make something together.</h1>
      </div>
      <div>
        <p class="ic-lead">Have a question, an idea or simply want to connect? We'd love to hear from you.</p>
        <p>The Image Club welcomes partnerships and collaborations with photographers, artists, individuals, organisations and institutions who share our vision.</p>
      </div>
    </section>

    <section class="ic-cards" aria-label="Ways to reach us">
      <a class="ic-card ic-card--dark" href="mailto:hi@theimageclub.org">
        <span class="ic-card-label">Write to us</span>
        <span class="ic-card-main">hi@theimageclub.org</span>
        <span class="ic-card-note">Questions, partnerships, press</span>
      </a>
      <a class="ic-card ic-card--light" href="https://www.instagram.com/the.image.club">
        <span class="ic-card-label">Follow along</span>
        <span class="ic-card-main">@the.image.club</span>
        <span class="ic-card-note">News, open calls and new editions</span>
      </a>
      <a class="ic-card ic-card--red" href="#contribute">
        <span class="ic-card-label">Share your skills</span>
        <span class="ic-card-main">Join our community ↓</span>
        <span class="ic-card-note">Photographers, facilitators, creatives</span>
      </a>
    </section>

    <section class="ic-form-wrap" id="contribute">
      <div class="ic-form-grid">

        <aside class="ic-aside">
          <p class="ic-kicker">Contributor community</p>
          <h2 class="ic-serif">Share what you know.</h2>
          <p>We'd love to meet photographers and people with creative skills and experience who want to share their knowledge and take part in the Club's future activities.</p>
          <p>Through this form, we'd like to learn about your experience and the ideas you'd like to share with us. We're building a community of people we can reach out to as we develop workshops, programmes and activities in Syria.</p>
          <p class="ic-note">Sending this form isn't a job application and doesn't guarantee a place in future activities. It's a chance to connect and get to know people whose experience and interests meet the Club's programmes.</p>
          <ol class="ic-steps">
            <li><span>01</span>About you</li>
            <li><span>02</span>Your practice</li>
            <li><span>03</span>Taking part</li>
            <li><span>04</span>Anything else</li>
          </ol>
        </aside>

        <div class="ic-form">
{CONTACT_FORM_EN}
        </div>
      </div>
    </section>

  </div>

  <div class="ic-contact ic-contact-ar" dir="rtl" lang="ar">

    <section class="ic-intro">
      <div>
        <p class="ic-kicker">تواصل معنا</p>
        <h1 class="ic-serif">لنصنع شيئاً معاً.</h1>
      </div>
      <div>
        <p class="ic-lead">لديكم سؤال أو فكرة أو ترغبون بالتواصل معنا؟ يسعدنا أن نسمع منكم.</p>
        <p>نرحّب بفرص الشراكة والتعاون مع المصورين والفنانين والأفراد والمؤسسات والمنظمات التي تشاركنا رؤيتنا.</p>
      </div>
    </section>

    <section class="ic-cards" aria-label="طرق التواصل">
      <a class="ic-card ic-card--dark" href="mailto:hi@theimageclub.org">
        <span class="ic-card-label">راسلونا</span>
        <span class="ic-card-main" dir="ltr">hi@theimageclub.org</span>
        <span class="ic-card-note">أسئلة، شراكات، إعلام</span>
      </a>
      <a class="ic-card ic-card--light" href="https://www.instagram.com/the.image.club">
        <span class="ic-card-label">تابعونا</span>
        <span class="ic-card-main" dir="ltr">@the.image.club</span>
        <span class="ic-card-note">الأخبار والدعوات المفتوحة والأعداد الجديدة</span>
      </a>
      <a class="ic-card ic-card--red" href="#contribute-ar">
        <span class="ic-card-label">شاركنا مهاراتك</span>
        <span class="ic-card-main">انضم إلى مجتمعنا ↓</span>
        <span class="ic-card-note">مصوّرون، ميسّرون، مبدعون</span>
      </a>
    </section>

    <section class="ic-form-wrap" id="contribute-ar">
      <div class="ic-form-grid">

        <aside class="ic-aside">
          <p class="ic-kicker ic-kicker--lg">مجتمع المساهمين</p>
          <h2 class="ic-serif">شاركنا ما تعرفه.</h2>
          <p>يسعدنا التعرف على المصورين وأصحاب الخبرات والمهارات الإبداعية الراغبين في مشاركة معارفهم والمساهمة في أنشطة نادي الصورة المستقبلية.</p>
          <p>من خلال هذا النموذج، نودّ التعرف على خبراتكم والأفكار التي تودّون مشاركتها معنا. نبني مجتمعاً من الأشخاص الذين يمكننا التواصل معهم عند تطوير ورشنا وبرامجنا وأنشطتنا المستقبلية في سوريا.</p>
          <p class="ic-note">لا يُعدّ إرسال هذا النموذج طلباً لشغل وظيفة أو ضماناً للمشاركة في أنشطة مستقبلية، بل هو فرصة للتواصل والتعرّف إلى أشخاص قد تتقاطع خبراتهم واهتماماتهم مع برامج النادي.</p>
          <ol class="ic-steps">
            <li><span>٠١</span>معلومات شخصية</li>
            <li><span>٠٢</span>ممارستك</li>
            <li><span>٠٣</span>المشاركة</li>
            <li><span>٠٤</span>هل هناك شيء آخر؟</li>
          </ol>
        </aside>

        <div class="ic-form">
{CONTACT_FORM_AR}
        </div>
      </div>
    </section>

  </div>

<script src="https://tally.so/widgets/embed.js"></script>
<script>
  (function () {
    function load() { if (window.Tally) Tally.loadEmbeds(); }
    if (window.Tally) load();
    else { document.addEventListener("DOMContentLoaded", load); window.addEventListener("load", load); }
  })();
</script>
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
    kicker, name, lead, curator's note title, note paragraphs, Instagram
    button label, gallery caption. Missing strings become empty.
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
    note_en, note_ar = at(p_en, 3), at(p_ar, 3)
    ig_en, ig_ar = at(p_en, -2), at(p_ar, -2)
    caption_en, caption_ar = at(p_en, -1), at(p_ar, -1)
    bio_en = p_en[4:-2] if len(p_en) > 4 else []
    bio_ar = p_ar[4:-2] if len(p_ar) > 4 else []

    popup_text = [
        '        <p class="popup-kicker">%s</p>\n' % pair(kicker_en, kicker_ar),
        '        <h2 class="popup-name" id="popupName">%s</h2>\n' % pair(name_en, name_ar),
        '        <p class="popup-lead">%s</p>\n' % pair(lead_en, lead_ar),
        '        <p class="popup-note-title">%s</p>\n' % pair(note_en, note_ar),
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


EDITION_SECTIONS = ["nav", "hero", "theme", "curator", "selected", "popup"]

# Sections whose paragraph count is fixed; extra paragraphs are ignored
# (with a warning) so a stray paragraph never silently reshuffles the page.
EXPECTED_PARAS = {"nav": 1, "hero": 3, "theme": 5, "selected": 4, "popup": 9}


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


def edition_values(ed_en, ed_ar, popup_html):
    """Build the EDITION_MAIN values dict from parsed edition-01.md sections."""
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

    # nav: breadcrumb current + anchors in the new page order
    # (01 Selected works · 02 Guest curator · 03 The theme).
    nav_en, nav_ar = ed_en.get("nav") or {}, ed_ar.get("nav") or {}
    bc_current = (_para(nav_en, 0), _para(nav_ar, 0))
    anchors_en = nav_en.get("bullets", [])
    anchors_ar = nav_ar.get("bullets", [])
    def anchor(i):
        return (anchors_en[i] if i < len(anchors_en) else "",
                anchors_ar[i] if i < len(anchors_ar) else "")

    # hero / theme / curator / selected works
    hero_en, hero_ar = ed_en.get("hero") or {}, ed_ar.get("hero") or {}
    theme_en, theme_ar = ed_en.get("theme") or {}, ed_ar.get("theme") or {}
    curator_en, curator_ar = ed_en.get("curator") or {}, ed_ar.get("curator") or {}
    selected_en, selected_ar = ed_en.get("selected") or {}, ed_ar.get("selected") or {}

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

    curator_bio_en = bio_paras(curator_en)
    curator_bio_ar = bio_paras(curator_ar)

    return {
        "POPUP": popup_html,
        "BC_HOME": pair("Diaries", "يوميات"),
        "BC_CURRENT": pair(*bc_current),
        "A_SELECTED": pair(*anchor(0)),
        "A_CURATOR": pair(*anchor(1)),
        "A_THEME": pair(*anchor(2)),
        "HERO_KICKER": pair(para(hero_en, 0), para(hero_ar, 0)),
        "HERO_TITLE": pair(para(hero_en, 1), para(hero_ar, 1)),
        "HERO_LINE": pair(
            "The first edition of Diaries brings together 15 photographers, chosen through an open call and curated by Baraa Salih.",
            "يجمع العدد الأول من يوميات ١٥ مصوّراً ومصوّرة، اختيروا عبر دعوة مفتوحة، بإشراف القيّم الفني براء صالح."),
        "HERO_BTN": pair("See the 15 photographers", "شاهد أعمال المصوّرين الـ١٥"),
        "CURATOR_SECTION_LABEL": pair(para(curator_en, 0), para(curator_ar, 0)),
        "CURATOR_NAME": pair(para(curator_en, 1), para(curator_ar, 1)),
        "CURATOR_ROLE": pair(para(curator_en, 2), para(curator_ar, 2)),
        "CURATOR_BIO": pair(" ".join(curator_bio_en), " ".join(curator_bio_ar)),
        "GALLERY_CAPTION": pair(para(curator_en, -2), para(curator_ar, -2)),
        "MORE_BTN": pair(para(curator_en, -1), para(curator_ar, -1)),
        "THEME_LABEL": pair(para(theme_en, 0), para(theme_ar, 0)),
        "THEME_P1": pair(para(theme_en, 1), para(theme_ar, 1)),
        "THEME_P2": pair(para(theme_en, 2), para(theme_ar, 2)),
        "NEXT_TEXT": pair(
            "Next · Edition 02 — Coming soon: a new theme and open call",
            "التالي · العدد الثاني — قريباً: موضوع جديد ودعوة مفتوحة"),
        "NEXT_BTN": pair("Follow @the.image.club", "تابعونا على إنستغرام"),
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

    # Hero: paragraph 1 = tagline (the old "Coming soon" pill line was removed).
    hero_en, hero_ar = paragraphs(hero[0]), paragraphs(hero[1])
    if len(hero_en) < 1 or len(hero_ar) < 1:
        print("warning: hero.md should have a tagline line per language")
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
            '        <h3>%s</h3>\n%s'
            '      </article>\n' % (pair(c_en["title"], c_ar["title"]), body))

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
        card = list(paras[3:7])
        if len(card) < 4:
            card += [""] * (4 - len(card))
        next_card = list(paras[7:10])
        if len(next_card) < 3:
            next_card += [""] * (3 - len(next_card))
        rest = paras[10:]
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
        return banner, card, next_card, intro, sections, closers

    j_banner_en, j_card_en, j_next_en, j_intro_en, j_sec_en, j_close_en = journal_split(paragraphs(journal[0]))
    j_banner_ar, j_card_ar, j_next_ar, j_intro_ar, j_sec_ar, j_close_ar = journal_split(paragraphs(journal[1]))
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
                             '        <h3 class="info-title">%s</h3>\n'
                             '        <p class="info-body">%s</p>\n'
                             '      </article>\n'
                             % (pair(h_en, h_ar),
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

    # Selected Works: the carousel + journal blocks from the design handoff,
    # embedded at the foot of each edition-01 page. Each language has its own
    # instance because the two blocks render one language per page (they share
    # element ids), so build.py splices the flip-book journal into the carousel
    # section and moves the journal's script after the carousel's.
    components_en = selected_page("selected-carousel-en.html",
                                  "diaries-journal-en.html", "en")
    components_ar = selected_page("selected-carousel-ar.html",
                                  "diaries-journal-ar.html", "ar")

    pages = {
        "index.html": (
            "The Image Club — نادي الصورة",
            INDEX_MAIN,
            {"TAGLINE": pair(hero_en[0], hero_ar[0]),
             "HAPPENING": component("happening-en.html") + component("happening-ar.html"),
             "EXTRA_CSS": '<link rel="stylesheet" href="css/happening.css" />'},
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
             "WORKSHOPS_NEXT": pair(
                 "UPCOMING WORKSHOPS 2027 · STAY TUNED",
                 "ترقّبوا ورش ٢٠٢٧ القادمة"),
             "CARDS": "".join(cards),
             "CAROUSEL": carousel},
        ),
        "journal.html": (
            "Journal — The Image Club",
            JOURNAL_MAIN,
            {"TITLE": pair(j_banner_en[0], j_banner_ar[0]),
             "SUB": pair(j_banner_en[1], j_banner_ar[1]),
             "TAG": pair(j_banner_en[2], j_banner_ar[2]),
             "EDITION_LABEL": pair(j_card_en[0], j_card_ar[0]),
             "THEME_TITLE": pair(j_card_en[1], j_card_ar[1]),
             "DESC": pair(j_card_en[2], j_card_ar[2]),
             "BUTTON_LABEL": pair(j_card_en[3], j_card_ar[3]),
             "NEXT_LABEL": pair(j_next_en[0], j_next_ar[0]),
             "NEXT_LINE": pair(j_next_en[1], j_next_ar[1]),
             "NEXT_FOLLOW": pair(j_next_en[2], j_next_ar[2]),
             "INTRO": intro_paras,
             "CARDS": journal_sections,
             "BAND": pair(band_text_en, band_text_ar)},
        ),
        # One edition page per language: the page's own text (hero, theme,
        # curator, popup) is bilingual in the DOM, and the carousel + flip-book
        # journal from components/ are single-language (they share element ids),
        # so each language page embeds its own instance and the language toggle
        # navigates between them via data-lang / data-lang-alt.
        "edition-01.html": (
            "From the Streets — Diaries Edition 01 — The Image Club",
            EDITION_MAIN,
            {**edition_values(ed_en, ed_ar, popup_html),
             "COMPONENTS": components_en,
             "HTML_ATTRS": ('lang="en" dir="ltr" data-lang="en" '
                            'data-lang-alt="edition-01-ar.html"')},
        ),
        "edition-01-ar.html": (
            "من الشارع — يوميات العدد الأول — نادي الصورة",
            EDITION_MAIN,
            {**edition_values(ed_en, ed_ar, popup_html),
             "COMPONENTS": components_ar,
             "HTML_ATTRS": ('lang="ar" dir="rtl" class="lang-ar" data-lang="ar" '
                            'data-lang-alt="edition-01.html"')},
        ),
        "membership.html": (
            "Membership — The Image Club",
            MEMBERSHIP_MAIN,
            {"SEC4": sec_labels.get(4, ""),
             "MEMBERSHIP_BODY": membership_body,
             "MEMBERSHIP_BTN": pair("Follow us on Instagram", "تابعونا على إنستغرام"),
             "JOIN_BTN": pair("Join our network", "انضموا إلى مجتمعنا")},
        ),
        "contact.html": (
            "Contact — The Image Club",
            CONTACT_MAIN,
            {"SEC5": sec_labels.get(5, ""),
             "CONTACT_BODY": contact_body,
             "LOCATION": pair("Damascus, Syria", "دمشق، سوريا"),
             "CONTACT_FORM_EN": component("contact-form-en.html"),
             "CONTACT_FORM_AR": component("contact-form-ar.html"),
             "EXTRA_CSS": '<link rel="stylesheet" href="css/contact-form.css" />'},
        ),
    }

    # Rebuild docs/ from scratch (idempotent).
    if DOCS.exists():
        shutil.rmtree(DOCS)
    DOCS.mkdir(parents=True)

    written = []
    for name, (title, fragment, values) in pages.items():
        values.setdefault("HTML_ATTRS", 'lang="en" dir="ltr"')
        values.setdefault("EXTRA_CSS", "")
        doc = sub(BASE, TITLE=title, NAV_LINKS=nav_links,
                  MAIN=sub(fragment, **values),
                  FOOTER_EN=footer_en, FOOTER_AR=footer_ar,
                  EXTRA_CSS=values["EXTRA_CSS"],
                  HTML_ATTRS=values["HTML_ATTRS"])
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
