# Ndewo, Little One! — sound kit

Everything needed to hang a per-letter audio page off a QR code in the book.

- Live site: <https://asusuigbo.netlify.app>
- Source: <https://github.com/okanumegracious-png/asusuigbo>

Needs Python 3.8+ only; no third-party packages.

## What is here

    config.json          the single source of truth: base URL, slugs, sounds
    build.py             regenerates everything below from config.json
    qrlib.py             QR encoder (pure Python, no dependencies)
    selftest.py          round-trip check for the QR encoder
    qr/<slug>.svg        36 print-ready QR codes, vector, 4-module quiet zone
    qr/home.svg          one code for the alphabet index (the bare base URL)
    verify.html          all 37 codes big on screen — scan-test with a phone
    site/                the static website
      index.html         full alphabet index (36 cards)
      <slug>/index.html  one page per letter: artwork + big play button
      assets/style.css
      assets/art/        mouth artwork (all 36 letters)
      assets/audio/      drop the MP3s here

## Drop in the audio

Put one file per letter in `site/assets/audio/`, named after its slug:
`a.mp3`, `ch.mp3`, `i-dot.mp3`, `n-dot.mp3`, `o-dot.mp3`, `u-dot.mp3`, …

Mono MP3, 64–96 kbps, 1–1.5 s. Until a file exists the page disables the button
and says "Sound coming soon" — nothing breaks.

## Change the domain or the slugs

Edit `config.json`, then:

    python build.py

That rewrites every QR code, every page and `verify.html`. Note that changing a
slug changes the printed URL, so freeze both before the book goes to press.

## Deploy

The site lives at <https://asusuigbo.netlify.app>, deployed on Netlify from the
GitHub repository above with `site/` as the publish directory.

To deploy anywhere else, upload the contents of `site/` to any static host
(Cloudflare Pages, GitHub Pages, Netlify) and point your domain at it. Pages are
plain HTML with no third-party scripts, no cookies and no tracking.

## QR print spec

| | |
|---|---|
| Size | 25 mm × 25 mm (set in config.json via `qrSizeMm`) |
| Quiet zone | 4 modules, already baked into the SVG |
| Error correction | level M (15%) |
| Colour | pure black on white |
| Resolution | vector — place the SVG directly in the print layout |
| Caption | typeset the URL in small type under the code |

## Check before you print

Open `verify.html` on screen and scan a few codes with a phone camera. The first
code should open the alphabet index; each letter code should open that letter's
page. Then print one proof sheet at 100% on the real paper and scan again, in
dim light.

## Artwork

`assets/art/` holds the mouth shape for all 36 letters. build.py copies them
from `../new-art/` when a file exists there (one per slug, jpg or png), and
falls back to the drawn SVGs in `batch-1` … `batch-4`. To change one, replace
the file in `new-art/` and re-run build.py.
