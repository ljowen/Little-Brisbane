#!/usr/bin/env python3
"""Pack preview.html and the baked map into one self-contained HTML file.

Usage:  python3 build_preview.py [map.json]
Writes  dist/tiny-brisbane-preview.html, which opens straight from a phone's
files app or any browser with no server.
"""
import os, sys
import config

SLOT = '<script id="inline-data" type="application/json"></script>'


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else config.OUT_FILE
    if not os.path.exists(src):
        raise SystemExit(f"{src} not found. Run bake.py first.")
    data = open(src, encoding="utf-8").read().replace("</", "<\\/")
    page = open("preview.html", encoding="utf-8").read()
    if SLOT not in page:
        raise SystemExit("preview.html has no inline-data slot")
    os.makedirs("dist", exist_ok=True)
    out = "dist/tiny-brisbane-preview.html"
    with open(out, "w", encoding="utf-8") as f:
        f.write(page.replace(SLOT, SLOT[:-9] + data + "</script>"))
    print(f"Wrote {out}: {os.path.getsize(out)/1e6:.2f} MB")


if __name__ == "__main__":
    main()
