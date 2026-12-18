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
:root{color-scheme:light}
*{box-sizing:border-box}
body{margin:0;background:#FFF7EF;color:#4A2C1A;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;-webkit-text-size-adjust:100%}
a{color:inherit;text-decoration:none}
.wrap{max-width:720px;margin:0 auto;padding:20px 16px 48px}
.back{display:inline-block;font-size:14px;color:#8A6A55;padding:8px 0}
h1{font-size:24px;margin:0 0 4px}
.sub{margin:0 0 18px;color:#8A6A55;font-size:14px}
.buy{margin:0 0 18px}
.buy-link{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:0 22px;border-radius:999px;background:#9A6538;color:#FFF7EF;font-size:15px;font-weight:700;box-shadow:0 3px 0 #6B4129}
.buy-link:active{transform:translateY(2px);box-shadow:0 1px 0 #6B4129}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(118px,1fr));gap:12px}
.card{display:flex;flex-direction:column;align-items:center;gap:4px;background:#FFFDFA;border:2px solid #F1DFCC;border-radius:16px;padding:10px 6px 12px}
.card:active{transform:scale(.98)}
.thumb{width:100%;aspect-ratio:1/1;display:flex;align-items:center;justify-content:center;overflow:hidden;border-radius:12px}
.thumb img{width:100%;height:100%;object-fit:contain;display:block}
.tile{width:100%;aspect-ratio:1/1;display:flex;align-items:center;justify-content:center;border-radius:12px;background:#F6EADF;font-size:40px;font-weight:700;color:#9A6538}
.ltr{font-size:18px;font-weight:700;letter-spacing:.5px}
.ipa{font-size:12px;color:#8A6A55}
.letter .wrap{min-height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}
.letter .back{align-self:flex-start;margin-bottom:auto}
.glyph{font-size:58px;line-height:1;margin:4px 0 6px;font-weight:800}
.sound{font-size:16px;color:#8A6A55;margin:0}
.art{width:min(78vw,280px);margin:8px 0 16px}
.art img{width:100%;height:auto;display:block;border-radius:20px}
.art.missing{aspect-ratio:1/1;display:flex;align-items:center;justify-content:center;background:#F6EADF;border-radius:20px;font-size:64px;font-weight:800;color:#9A6538}
.play{display:inline-flex;align-items:center;justify-content:center;gap:10px;min-height:64px;min-width:230px;padding:0 28px;border:0;border-radius:999px;background:#9A6538;color:#FFF7EF;font-size:19px;font-weight:700;cursor:pointer;box-shadow:0 4px 0 #6B4129}
.play:active{transform:translateY(3px);box-shadow:0 1px 0 #6B4129}
.play[disabled]{background:#C9B7A6;box-shadow:0 4px 0 #B9A695;cursor:default}
.status{min-height:20px;font-size:14px;color:#8A6A55;margin:12px 0 0}
@media (prefers-reduced-motion: reduce){.card:active,.play:active{transform:none}}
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
<link rel="stylesheet" href="../assets/style.css">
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
<link rel="stylesheet" href="assets/style.css">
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
        '<?xml version="1.0" encoding="UTF-8"?>\\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\\n'
        + "".join("  <url><loc>%s</loc></url>\\n" % url for url in sitemap_urls)
        + "</urlset>\\n"
    )
    (SITE / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    (SITE / "robots.txt").write_text(
        "User-agent: *\\nAllow: /\\n\\nSitemap: %s/sitemap.xml\\n" % BASE,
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
