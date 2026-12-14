#!/usr/bin/env python3
"""Split one long Igbo-alphabet recording into per-letter MP3s.

Uses ffmpeg's silencedetect to find the pauses between pronunciations, then
exports one clip per letter into site/assets/audio/<slug>.mp3, in the order
the letters appear in config.json.

Run (ffmpeg must be on PATH):

    python split_audio.py "IGBO ALPHABET AND WORDS (Pronunciation and Examples)_94_187.mp3"

Optional tuning (dB threshold and minimum silence length in seconds):

    python split_audio.py recording.mp3 --noise -35dB --min-silence 0.25

Nothing is written until the number of detected speech chunks matches the
number of letters, so a bad threshold can never silently produce wrong clips.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
LETTERS = CFG["letters"]
OUT_DIR = HERE / "site" / "assets" / "audio"
PAD = 0.08  # seconds of breathing room kept around each clip


def ffmpeg_exe():
    """Prefer an ffmpeg on PATH, else the one bundled with imageio-ffmpeg."""
    env = os.environ.get("FFMPEG")
    if env:
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("ffmpeg not found - install it or set the FFMPEG env var")


def probe_duration(path):
    err = subprocess.run(
        [ffmpeg_exe(), "-hide_banner", "-i", str(path)],
        capture_output=True, text=True,
    ).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    if not m:
        sys.exit("could not read the duration of %s" % path)
    h, mnt, s = m.groups()
    return int(h) * 3600 + int(mnt) * 60 + float(s)


def find_speech_chunks(path, noise, min_silence, duration):
    cmd = [ffmpeg_exe(), "-hide_banner", "-i", str(path), "-af",
           "silencedetect=noise=%s:d=%s" % (noise, min_silence),
           "-f", "null", "-"]
    err = subprocess.run(cmd, capture_output=True, text=True).stderr

    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]

    # Silence intervals; a trailing silence may have no recorded end.
    silences = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else duration
        silences.append((s, e))

    chunks = []
    pos = 0.0
    for s, e in silences:
        if s - pos > 0.05:
            chunks.append((pos, s))
        pos = max(pos, e)
    if duration - pos > 0.05:
        chunks.append((pos, duration))
    return chunks


def export(path, start, end, dest):
    cmd = [
        ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
        "-ss", "%.3f" % start, "-to", "%.3f" % end, "-i", str(path),
        "-ac", "1", "-ar", "44100", "-b:a", "64k", str(dest),
    ]
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("recording", type=Path)
    ap.add_argument("--noise", default="-35dB", help="silence threshold (default -35dB)")
    ap.add_argument("--min-silence", default="0.25", help="minimum pause in seconds (default 0.25)")
    ap.add_argument("--preview", type=Path, metavar="DIR",
                    help="export every detected chunk numbered, with an index.html to listen to them")
    ap.add_argument("--skip", default="",
                    help="comma-separated 1-based chunk numbers to drop (clicks, outro), e.g. 16,38,39,40")
    args = ap.parse_args()

    if not args.recording.is_file():
        sys.exit("recording not found: %s" % args.recording)

    duration = probe_duration(args.recording)
    chunks = find_speech_chunks(args.recording, args.noise, args.min_silence, duration)

    skip = {int(x) for x in args.skip.split(",") if x.strip()}
    if skip:
        chunks = [c for i, c in enumerate(chunks, 1) if i not in skip]
        print("skipped chunks: %s" % ", ".join(str(x) for x in sorted(skip)))

    print("recording: %s (%.1f s)" % (args.recording.name, duration))
    print("speech chunks found: %d (need %d)" % (len(chunks), len(LETTERS)))
    for i, (s, e) in enumerate(chunks, 1):
        print("  %2d  %7.2f - %7.2f  (%.2f s)" % (i, s, e, e - s))

    if args.preview:
        args.preview.mkdir(parents=True, exist_ok=True)
        figures = []
        for i, (s, e) in enumerate(chunks, 1):
            name = "%02d.mp3" % i
            export(args.recording, s, e, args.preview / name)
            figures.append(
                '<figure><figcaption>%02d &middot; %.2f-%.2f s</figcaption>'
                '<audio controls preload="none" src="%s"></audio></figure>' % (i, s, e, name)
            )
        (args.preview / "index.html").write_text(
            "<!doctype html><meta charset=\"utf-8\"><title>Chunk preview</title>"
            "<style>body{font-family:system-ui;max-width:900px;margin:20px auto}"
            "figure{display:flex;align-items:center;gap:12px;margin:8px 0}"
            "figcaption{width:150px;font-variant-numeric:tabular-nums}</style>"
            "<h1>Detected chunks (%d)</h1><p>Listen and note which ones are the "
            "alphabet letters, which are noise, and which are an outro.</p>%s"
            % (len(chunks), "".join(figures)),
            encoding="utf-8",
        )
        print("\npreview: %d clips + index.html in %s" % (len(chunks), args.preview))
        return

    if len(chunks) != len(LETTERS):
        sys.exit("\nCount mismatch - nothing written. Adjust --noise / --min-silence "
                 "or fix the recording, then run again.")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for L, (s, e) in zip(LETTERS, chunks):
        start = max(0.0, s - PAD)
        end = min(duration, e + PAD)
        dest = OUT_DIR / L["audio"]
        export(args.recording, start, end, dest)
        print("%-6s %-8s -> %s (%.2f s)" % (L["letter"], L["sound"], dest.name, end - start))

    print("\ndone: %d clips in %s" % (len(LETTERS), OUT_DIR))


if __name__ == "__main__":
    main()
