#!/usr/bin/env python3
"""Render a page-flip preview video from the ebook PDF.

Renders the chosen pages to images, joins them with a slide transition that
reads like turning pages, adds a soft synthesized page-turn sound, and ends
with a call-to-action card. Needs pypdfium2, pillow and ffmpeg.

    python make_preview_video.py
    python make_preview_video.py --pages 2,3,4,5,7 --out preview.mp4
"""
import argparse
import math
import random
import subprocess
import sys
import wave
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PDF = HERE / "ASUSU IGBO BOOK INTERIOR for ebook.pdf"
FRAMES = HERE / "_preview_frames"

# A parent-facing sampler: welcome, alphabet, QR page, a few letters,
# common words, a family page, the closing page.
DEFAULT_PAGES = "2,3,4,5,7,28,43,49,59,60"
W, H = 1080, 1350  # 4:5 portrait, the page aspect ratio
FORMATS = {"4:5": (1080, 1350), "9:16": (1080, 1920), "1:1": (1080, 1080)}
SEG, TRANS, FPS = 2.0, 0.5, 30
END_SEG = 4.0
END_CARD = ("Get the ebook now on Selar and the Paperback on Amazon",)
SELAR_URL = "selar.com/lf122561x8"
CREAM, INK, ACCENT, SOFT = "#FFF7EF", "#4A2C1A", "#9A6538", "#8A6A55"

FONTS = [
    "C:/Windows/Fonts/georgiab.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def ffmpeg_exe():
    import shutil
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _font(size):
    for f in FONTS:
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def make_end_card(path, w=W, h=H):
    img = Image.new("RGB", (w, h), CREAM)
    d = ImageDraw.Draw(img)
    margin = min(40, w // 20)
    d.rounded_rectangle([margin, margin, w - margin, h - margin], radius=28, outline=ACCENT, width=3)

    lines = [
        ("Get the ebook now on", 56, SOFT, _font(56)),
        ("Selar", 130, ACCENT, _font(130)),
        ("and the Paperback on", 56, SOFT, _font(56)),
        ("Amazon", 130, ACCENT, _font(130)),
        (SELAR_URL, 40, SOFT, _font(40)),
    ]
    heights = []
    for text, size, _color, font in lines:
        box = d.textbbox((0, 0), text, font=font)
        heights.append(box[3] - box[1])
    gap = 26
    total = sum(heights) + gap * (len(lines) - 1)
    y = (h - total) // 2
    for (text, _size, color, font), hh in zip(lines, heights):
        box = d.textbbox((0, 0), text, font=font)
        x = (w - (box[2] - box[0])) // 2 - box[0]
        d.text((x, y - box[1]), text, font=font, fill=color)
        y += hh + gap
    img.save(path)


def render_pages(pages, w=W, h=H):
    FRAMES.mkdir(exist_ok=True)
    doc = pdfium.PdfDocument(str(PDF))
    out = []
    for n in pages:
        if not 1 <= n <= len(doc):
            sys.exit("page %d does not exist (PDF has %d pages)" % (n, len(doc)))
        path = FRAMES / ("p%02d.png" % n)
        if not path.exists():
            doc[n - 1].render(scale=2.0).to_pil().save(path)
        out.append(path)
        print("rendered page %d -> %s" % (n, path.name))
    end_card = FRAMES / ("end-card-%dx%d.png" % (w, h))
    make_end_card(end_card, w, h)
    out.append(end_card)
    return out


def _whoosh(rate, rng):
    """One soft page turn: band-limited noise with a quick swell and decay."""
    n = int(rate * 0.55)
    out = []
    lp_fast = lp_slow = 0.0
    for i in range(n):
        t = i / rate
        x = rng.uniform(-1, 1)
        lp_fast += 0.45 * (x - lp_fast)
        lp_slow += 0.02 * (x - lp_slow)
        y = lp_fast - lp_slow
        attack = min(1.0, t / 0.06)
        envelope = attack * math.exp(-max(0.0, t - 0.06) * 9.0)
        out.append(y * envelope)
    peak = max(abs(v) for v in out) or 1.0
    return [v / peak for v in out]


def make_soundtrack(path, offsets, duration):
    """Lay a soft whoosh at every page transition, with slight variation."""
    rate = 44100
    total = int(duration * rate)
    mix = [0.0] * total
    for k, when in enumerate(offsets, 1):
        rng = random.Random(k)
        clip = _whoosh(rate, rng)
        start = int(max(0.0, when - 0.05) * rate)  # sound leads the flip a touch
        gain = 0.22 * rng.uniform(0.85, 1.0)
        for i, v in enumerate(clip):
            j = start + i
            if 0 <= j < total:
                mix[j] += v * gain
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(
            int(max(-1.0, min(1.0, v)) * 32767).to_bytes(2, "little", signed=True)
            for v in mix))


def build(frames, out_path, sound=True, w=W, h=H, seg=SEG, trans=TRANS, end_seg=END_SEG):
    durations = [seg] * (len(frames) - 1) + [end_seg]
    offsets = []
    elapsed = 0.0
    for i in range(1, len(frames)):
        elapsed += durations[i - 1]
        offsets.append(elapsed - trans)
        elapsed -= trans
    duration = sum(durations) - (len(frames) - 1) * trans

    soundtrack = FRAMES / "page-turns.wav"
    if sound:
        make_soundtrack(soundtrack, offsets, duration)

    cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y"]
    for f, dur in zip(frames, durations):
        cmd += ["-loop", "1", "-t", str(dur), "-i", str(f)]
    if sound:
        cmd += ["-i", str(soundtrack)]

    filters = []
    for i in range(len(frames)):
        filters.append(
            "[%d:v]split=2[bg%d][fg%d];"
            "[bg%d]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,"
            "boxblur=30:2,eq=brightness=-0.08[bgf%d];"
            "[fg%d]scale=%d:%d:force_original_aspect_ratio=decrease[fgg%d];"
            "[bgf%d][fgg%d]overlay=(%d-w)/2:(%d-h)/2,fps=%d,format=yuv420p,"
            "settb=AVTB[v%d]"
            % (i, i, i, i, w, h, w, h, i, i, w, h, i, i, i, w, h, FPS, i)
        )
    last = "v0"
    for i in range(1, len(frames)):
        label = "x%d" % i
        filters.append(
            "[%s][v%d]xfade=transition=slideleft:duration=%s:offset=%s[%s]"
            % (last, i, trans, offsets[i - 1], label)
        )
        last = label

    cmd += ["-filter_complex", ";".join(filters), "-map", "[%s]" % last]
    if sound:
        cmd += ["-map", "%d:a" % len(frames), "-c:a", "aac", "-b:a", "128k", "-shortest"]
    cmd += ["-r", str(FPS), "-c:v", "libx264", "-preset", "medium",
            "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(out_path)]
    print("encoding %d pages -> %s" % (len(frames), out_path.name))
    subprocess.run(cmd, check=True)
    print("done: %s (%.1f s)" % (out_path, duration))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pages", default=DEFAULT_PAGES, help="comma-separated page numbers")
    ap.add_argument("--out", type=Path, default=HERE / "preview.mp4")
    ap.add_argument("--format", choices=sorted(FORMATS), default="4:5")
    ap.add_argument("--seg", type=float, default=SEG, help="seconds each page is shown")
    ap.add_argument("--trans", type=float, default=TRANS, help="page-turn transition seconds")
    ap.add_argument("--end-seg", type=float, default=END_SEG, help="seconds the end card is shown")
    ap.add_argument("--no-sound", action="store_true", help="skip the page-turn whooshes")
    args = ap.parse_args()
    pages = [int(p) for p in args.pages.split(",") if p.strip()]
    w, h = FORMATS[args.format]
    frames = render_pages(pages, w, h)
    build(frames, args.out, sound=not args.no_sound, w=w, h=h,
          seg=args.seg, trans=args.trans, end_seg=args.end_seg)


if __name__ == "__main__":
    main()
