#!/usr/bin/env python3
"""Build the sound kit for "Ndewo, Little One!".

Reads config.json and (re)generates:
  qr/<slug>.svg            print-ready QR codes (vector, 4-module quiet zone)
  site/index.html          the full alphabet index
  site/<slug>/index.html   one page per letter: artwork + play button
  site/assets/style.css    shared stylesheet
  site/assets/art/<slug>.svg  mouth artwork copied from the book batches
  verify.html              all 36 codes big on screen, for scan-testing with a phone
"""
import json
import shutil
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import qrlib

CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
SITE = HERE / "site"
QRDIR = HERE / "qr"
ART_DIR = SITE / "assets" / "art"
AUDIO_DIR = SITE / "assets" / "audio"
ART_SOURCES = [HERE.parent / "batch-1", HERE.parent / "batch-2",
               HERE.parent / "batch-3", HERE.parent / "batch-4"]

BOOK = CFG["book"]
SITE_NAME = "Abidii Anyị"
BASE = CFG["baseUrl"].rstrip("/")
SIZE_MM = CFG.get("qrSizeMm", 25)
BORDER = CFG.get("qrBorder", 4)
LETTERS = CFG["letters"]


NEW_ART = HERE.parent / "new-art"
ART_EXTS = (".svg", ".png", ".jpg", ".jpeg", ".webp")


def _art_key(stem):
    return (stem.lower()
            .replace("u-underdot", "u-dot")
            .replace("i-underdot", "i-dot")
            .replace("o-underdot", "o-dot"))


def find_art():
    found = {}
    # new-art takes precedence over the drawn batches
    if NEW_ART.is_dir():
        for p in sorted(NEW_ART.iterdir()):
            if p.suffix.lower() in ART_EXTS:
                found[_art_key(p.stem)] = p
    for d in ART_SOURCES:
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.svg")):
            key = _art_key(p.stem)
            found.setdefault(key, p)
    return found


CSS = """\
:root { color-scheme: light; }
* { box-sizing: border-box; }
html { font-family: var(--nds-typography-family-sans); }
body {
  margin: 0;
  background: var(--nds-color-surface-canvas);
  color: var(--nds-color-text-primary);
  font-family: var(--nds-typography-family-sans);
  font-size: var(--nds-typography-body-medium-size);
  line-height: var(--nds-typography-body-medium-line-height);
  -webkit-text-size-adjust: 100%;
}
a { color: inherit; text-decoration: none; text-underline-offset: .2em; }
.wrap { width: 100%; max-width: 752px; margin: 0 auto; padding: var(--nds-spacing-300) var(--nds-grid-margin) var(--nds-spacing-800); }
.back { display: inline-flex; align-items: center; min-height: 44px; padding: var(--nds-spacing-100) 0; color: var(--nds-color-text-link); font-size: var(--nds-typography-label-medium-size); }
h1 { margin: 0 0 var(--nds-spacing-050); font-size: var(--nds-typography-display-small-size); line-height: var(--nds-typography-display-small-line-height); letter-spacing: var(--nds-typography-display-small-letter-spacing); font-weight: var(--nds-typography-display-small-weight); }
.sub { margin: 0 0 var(--nds-spacing-300); color: var(--nds-color-text-secondary); font-size: var(--nds-typography-body-small-size); }
.buy { margin: 0 0 var(--nds-spacing-300); }
.buy-link { display: inline-flex; align-items: center; justify-content: center; min-height: 44px; padding: var(--nds-spacing-100) var(--nds-spacing-200); border: 1px solid var(--nds-color-action-primary-border); border-radius: var(--nds-radius-050); background: var(--nds-color-action-primary-default); color: var(--nds-color-action-primary-text); font-size: var(--nds-typography-label-medium-size); font-weight: var(--nds-typography-label-medium-weight); }
.buy-link:hover { background: var(--nds-color-action-primary-hover); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); gap: var(--nds-spacing-150); }
.card { display: flex; flex-direction: column; align-items: center; gap: var(--nds-spacing-100); min-width: 0; padding: var(--nds-spacing-150) var(--nds-spacing-100); border: 1px solid var(--nds-color-border-default); border-radius: var(--nds-radius-100); background: var(--nds-color-surface-canvas); text-align: center; }
.card:hover { border-color: var(--nds-color-border-strong); background: var(--nds-color-surface-subtle); }
.card:focus-visible, .back:focus-visible, .buy-link:focus-visible, .play:focus-visible { outline: 2px solid var(--nds-color-border-focus); outline-offset: 2px; }
.thumb { display: flex; align-items: center; justify-content: center; width: 100%; aspect-ratio: 1; overflow: hidden; border-radius: var(--nds-radius-050); background: var(--nds-color-surface-muted); }
.thumb img { display: block; width: 100%; height: 100%; object-fit: contain; }
.tile { display: flex; align-items: center; justify-content: center; width: 100%; aspect-ratio: 1; border-radius: var(--nds-radius-050); background: var(--nds-color-brand-50); color: var(--nds-color-brand-700); font-size: 40px; font-weight: 700; }
.ltr { font-size: var(--nds-typography-title-medium-size); font-weight: var(--nds-typography-title-medium-weight); }
.ipa { color: var(--nds-color-text-secondary); font-size: var(--nds-typography-body-small-size); }
.letter .wrap { min-height: 100svh; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; }
.letter .back { align-self: flex-start; margin-bottom: auto; }
.glyph { margin: var(--nds-spacing-100) 0; font-size: clamp(3.5rem, 12vw, 4.5rem); line-height: 1.1; font-weight: 700; font-family: var(--nds-typography-family-sans), "Noto Sans", sans-serif; }
.sound { margin: 0; color: var(--nds-color-text-secondary); font-size: var(--nds-typography-body-large-size); }
.art { width: min(78vw, 280px); margin: var(--nds-spacing-200) 0 var(--nds-spacing-300); }
.art img { display: block; width: 100%; height: auto; border: 1px solid var(--nds-color-border-default); border-radius: var(--nds-radius-100); }
.art.missing { display: flex; align-items: center; justify-content: center; aspect-ratio: 1; border: 1px solid var(--nds-color-border-default); border-radius: var(--nds-radius-100); background: var(--nds-color-surface-muted); color: var(--nds-color-brand-700); font-size: 64px; font-weight: 700; }
.play { display: inline-flex; align-items: center; justify-content: center; gap: var(--nds-spacing-150); min-width: 230px; min-height: 56px; padding: var(--nds-spacing-150) var(--nds-spacing-300); border: 1px solid var(--nds-color-action-primary-border); border-radius: var(--nds-radius-050); background: var(--nds-color-action-primary-default); color: var(--nds-color-action-primary-text); font: inherit; font-size: var(--nds-typography-label-large-size); font-weight: var(--nds-typography-label-large-weight); cursor: pointer; }
.play:hover { background: var(--nds-color-action-primary-hover); }
.play:active { background: var(--nds-color-action-primary-pressed); }
.play[disabled] { border-color: var(--nds-color-border-subtle); background: var(--nds-color-action-primary-disabled); color: var(--nds-color-text-disabled); cursor: not-allowed; }
.status { min-height: 24px; margin: var(--nds-spacing-150) 0 0; color: var(--nds-color-text-secondary); font-size: var(--nds-typography-body-small-size); }
@media (max-width: 480px) { .grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } .wrap { padding-inline: var(--nds-spacing-200); } }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { scroll-behavior: auto !important; transition-duration: .01ms !important; animation-duration: .01ms !important; } }
"""

PLAY_JS = """\
(function () {
  var a = document.getElementById('audio');
  var b = document.getElementById('play');
  var s = document.getElementById('status');
  var dead = false;
  function fail() {
    if (dead) return;
    dead = true;
    b.disabled = true;
    b.textContent = 'Sound coming soon';
    s.textContent = 'This letter is still being recorded.';
  }
  a.addEventListener('error', fail);
  b.addEventListener('click', function () {
    if (dead) return;
    try { a.currentTime = 0; } catch (e) {}
    var p = a.play();
    if (p && p.catch) {
      p.catch(function () {
        if (a.error) { fail(); } else { s.textContent = 'Tap play again.'; }
      });
    }
  });
  a.addEventListener('playing', function () { s.textContent = ''; });
  a.addEventListener('ended', function () { s.textContent = 'Tap to hear it again.'; });
})();
"""

LETTER_PAGE = """<!doctype html>
<html lang="ig">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Igbo letter __LETTER__ pronunciation | Abidii Anyị</title>
<meta name="description" content="Hear the Igbo letter __LETTER__ pronounced. Explore the sound and learn all 36 letters in the Abidii Anyị Igbo alphabet.">
<meta name="robots" content="index,follow">
<link rel="canonical" href="https://asusuigbo.netlify.app/__SLUG__/">
<link rel="stylesheet" href="../book/assets/nds/nds.css">\n<link rel="stylesheet" href="../assets/style.css">
</head>
<body class="letter">
<div class="wrap">
  <a class="back" href="../">&larr; all letters</a>
  <p class="sound">__SOUND__</p>
  <h1 class="glyph">__LETTER__</h1>
  __ART__
  <button class="play" id="play" type="button"><span aria-hidden="true">&#9654;</span> Play the sound</button>
  <p class="status" id="status" role="status"></p>
  <audio id="audio" preload="none" src="../assets/audio/__AUDIO__"></audio>
</div>
<script>
__JS__
</script>
</body>
</html>
"""

INDEX_PAGE = """<!doctype html>
<html lang="ig">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Abidii Anyị | Igbo Alphabet Sounds for Children</title>
<meta name="description" content="Explore the 36 letters of the Igbo alphabet. Tap each letter to learn its sound, then discover Abidii Anyị, the first Igbo-English alphabet book for young children.">
<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="canonical" href="https://asusuigbo.netlify.app/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Asụsụ Igbo">
<meta property="og:title" content="Abidii Anyị | Igbo Alphabet Sounds for Children">
<meta property="og:description" content="Explore all 36 Igbo letters and discover a playful Igbo-English alphabet book for young learners.">
<meta property="og:url" content="https://asusuigbo.netlify.app/">
<meta property="og:image" content="https://asusuigbo.netlify.app/book/assets/img/book-cover.jpg">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Abidii Anyị | Igbo Alphabet Sounds for Children">
<meta name="twitter:description" content="Explore all 36 Igbo letters and hear their sounds.">
<meta name="twitter:image" content="https://asusuigbo.netlify.app/book/assets/img/book-cover.jpg">
<link rel="stylesheet" href="book/assets/nds/nds.css">\n<link rel="stylesheet" href="assets/style.css">
</head>
<body>
<div class="wrap">
  <h1>__SITE_NAME__</h1>
  <p class="sub">Tap a letter to hear its sound. __COUNT__ letters.</p>
  <p class="buy"><a class="buy-link" href="book/">Explore the book</a></p>
  <div class="grid">
__CARDS__
  </div>
</div>
</body>
</html>
"""

VERIFY_PAGE = """<!doctype html>
<html lang="ig">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Scan test — __COUNT__ QR codes</title>
<style>
body{margin:0;background:#FFFFFF;color:#111;font-family:system-ui,sans-serif}
.wrap{max-width:1100px;margin:0 auto;padding:20px}
h1{font-size:18px;margin:0 0 6px}
p{font-size:13px;color:#555;margin:0 0 18px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:18px}
figure{margin:0;text-align:center}
figure img{width:220px;height:220px;display:block;margin:0 auto 6px}
figcaption{font-size:12px;color:#444;word-break:break-all}
</style>
</head>
<body>
<div class="wrap">
  <h1>Scan test — all __COUNT__ codes</h1>
  <p>Open this page on screen and scan each square with a phone camera. Every scan should open that letter's page. Check before anything goes to print.</p>
  <div class="grid">
__FIGS__
  </div>
</div>
</body>
</html>
"""


def build():
    art = find_art()
    SITE.mkdir(parents=True, exist_ok=True)
    QRDIR.mkdir(parents=True, exist_ok=True)
    ART_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    (SITE / "assets").mkdir(parents=True, exist_ok=True)
    (SITE / "assets" / "style.css").write_text(CSS, encoding="utf-8")

    cards = []
    figs = []
    drawn = 0

    # One standalone code for the alphabet index itself.
    _v, home_matrix = qrlib.encode(BASE)
    (QRDIR / "home.svg").write_text(
        qrlib.to_svg(home_matrix, BORDER, SIZE_MM, "QR code: " + BASE) + "\n", encoding="utf-8"
    )
    figs.append(
        "    <figure><img src=\"qr/home.svg\" alt=\"QR for the alphabet index\">"
        "<figcaption>All letters &middot; %s</figcaption></figure>" % BASE
    )

    for L in LETTERS:
        slug = L["slug"]
        letter = L["letter"]
        url = BASE + "/" + slug
        version, matrix = qrlib.encode(url)
        (QRDIR / (slug + ".svg")).write_text(
            qrlib.to_svg(matrix, BORDER, SIZE_MM, "QR code: " + url) + "\n", encoding="utf-8"
        )
        figs.append(
            "    <figure><img src=\"qr/%s.svg\" alt=\"QR for %s\"><figcaption>%s &middot; %s</figcaption></figure>"
            % (slug, letter, letter, url)
        )

        src = art.get(slug)
        if src is not None:
            ext = src.suffix.lower()
            for stale in ART_DIR.glob(slug + ".*"):
                if stale.suffix.lower() != ext:
                    stale.unlink()
            shutil.copyfile(src, ART_DIR / (slug + ext))
            drawn += 1
            thumb = '<span class="thumb"><img src="assets/art/%s%s" alt=""></span>' % (slug, ext)
            art_html = (
                '<div class="art"><img src="../assets/art/%s%s" '
                'alt="Mouth shape for the Igbo letter %s"></div>' % (slug, ext, letter)
            )
        else:
            thumb = '<span class="thumb"><span class="tile">%s</span></span>' % letter
            art_html = '<div class="art missing" aria-hidden="true">%s</div>' % letter

        cards.append(
            '    <a class="card" href="%s/">%s<span class="ltr">%s</span>'
            '<span class="ipa">%s</span></a>' % (slug, thumb, letter, L["sound"])
        )

        page = (
            LETTER_PAGE.replace("__LETTER__", letter)
            .replace("__BOOK__", BOOK)
            .replace("__SOUND__", L["sound"])
            .replace("__ART__", art_html)
            .replace("__AUDIO__", L["audio"])
            .replace("__JS__", PLAY_JS)
            .replace("__SLUG__", slug)
        )
        (SITE / slug).mkdir(parents=True, exist_ok=True)
        (SITE / slug / "index.html").write_text(page, encoding="utf-8")

    (SITE / "index.html").write_text(
        INDEX_PAGE.replace("__SITE_NAME__", SITE_NAME)
        .replace("__COUNT__", str(len(LETTERS)))
        .replace("__CARDS__", "\n".join(cards)),
        encoding="utf-8",
    )

    # Keep the sitemap in sync with every generated letter page.
    sitemap_urls = [BASE + "/", BASE + "/book/"]
    sitemap_urls.extend(BASE + "/" + L["slug"] + "/" for L in LETTERS)
    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join("  <url><loc>%s</loc></url>\n" % url for url in sitemap_urls)
        + "</urlset>\n"
    )
    (SITE / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    (SITE / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % BASE,
        encoding="utf-8",
    )

    (HERE / "verify.html").write_text(
        VERIFY_PAGE.replace("__COUNT__", str(len(LETTERS) + 1)).replace("__FIGS__", "\n".join(figs)),
        encoding="utf-8",
    )

    audio_readme = (
        "Drop the recordings here, one file per letter.\n"
        "File names follow the slugs in config.json:\n\n"
        + " ".join(L["audio"] for L in LETTERS)
        + "\n\nMono MP3, 64-96 kbps, roughly 1-1.5 s each.\n"
    )
    (AUDIO_DIR / "README.txt").write_text(audio_readme, encoding="utf-8")

    print("letters:      %d" % len(LETTERS))
    print("qr codes:     %d  -> %s" % (len(LETTERS) + 1, QRDIR))
    print("pages:        %d  -> %s" % (len(LETTERS) + 1, SITE))
    print("artwork:      %d of %d letters" % (drawn, len(LETTERS)))
    missing = [L["letter"] for L in LETTERS if L["slug"] not in art]
    if missing:
        print("missing art:  " + ", ".join(missing))
    longest = max(len(BASE + "/" + L["slug"]) for L in LETTERS)
    print("longest URL:  %d bytes" % longest)


if __name__ == "__main__":
    build()
