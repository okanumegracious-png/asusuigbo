#!/usr/bin/env python3
"""Build the icon sprite for the book landing page.

Sources live in site/book/assets/icons/src/ as icon-[category]-[name]-[variant].svg
(Phosphor 2.1.1, Fill weight - the set the Nigerian Design System uses).
The sprite exposes them under NDS names (nds-icon-NAME) so markup matches the
design system's `<svg><use href="#nds-icon-NAME">` convention.

    python build_icons.py
"""
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
SRC = HERE / "site" / "book" / "assets" / "icons" / "src"
OUT = HERE / "site" / "book" / "assets" / "icons" / "sprite.svg"

# canonical source name -> sprite id
MAP = {
    "icon-navigation-menu-fill": "nds-icon-menu",
    "icon-navigation-close-fill": "nds-icon-close",
    "icon-navigation-caret-down-fill": "nds-icon-caret",
    "icon-action-arrow-right-fill": "nds-icon-arrow-right",
    "icon-action-external-link-fill": "nds-icon-external-link",
    "icon-action-play-fill": "nds-icon-play",
    "icon-action-plus-fill": "nds-icon-plus-small",
    "icon-action-minus-fill": "nds-icon-minus-small",
    "icon-action-check-fill": "nds-icon-check",
    "icon-status-success-fill": "nds-icon-success",
    "icon-status-info-fill": "nds-icon-info",
    "icon-content-book-open-text-fill": "nds-icon-book",
    "icon-communication-chat-teardrop-text-fill": "nds-icon-chat",
    "icon-social-users-three-fill": "nds-icon-users",
    "icon-communication-mail-fill": "nds-icon-mail",
    "icon-communication-map-pin-fill": "nds-icon-map-pin",
    "icon-social-facebook-fill": "nds-icon-social-facebook",
    "icon-social-instagram-fill": "nds-icon-social-instagram",
    "icon-social-x-fill": "nds-icon-social-x",
    "icon-social-youtube-fill": "nds-icon-social-youtube",
    "icon-social-linkedin-fill": "nds-icon-social-linkedin",
}


def main():
    symbols = []
    for path in sorted(SRC.glob("*.svg")):
        if path.stem not in MAP:
            sys.exit("no sprite id for %s - add it to MAP" % path.name)
        svg = path.read_text(encoding="utf-8")
        vb = re.search(r'viewBox="([^"]+)"', svg)
        d = re.search(r'<path[^>]*\bd="([^"]+)"', svg, re.S)
        if not vb or not d:
            sys.exit("cannot parse %s" % path.name)
        symbols.append(
            '<symbol id="%s" viewBox="%s"><path d="%s"/></symbol>'
            % (MAP[path.stem], vb.group(1), d.group(1))
        )
    OUT.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" style="display:none">%s</svg>\n'
        % "".join(symbols),
        encoding="utf-8",
    )
    print("sprite: %d icons -> %s" % (len(symbols), OUT))


if __name__ == "__main__":
    main()
