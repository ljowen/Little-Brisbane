#!/usr/bin/env python3
"""Pack the pages and the baked map into self-contained HTML files.

Usage:  python3 build_preview.py [map.json]
Writes  dist/index.html                   the 3D tilt-shift diorama (app.html)
        dist/tiny-brisbane-preview.html   the 2D bake preview (preview.html)
Each is one file with the map inlined. The diorama also needs three.js,
which it loads from a CDN, so it needs a connection the first time.
"""
import os, sys
import config

SLOT = '<script id="inline-data" type="application/json"></script>'
PAGES = {"app.html": "index.html", "preview.html": "tiny-brisbane-preview.html"}


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else config.OUT_FILE
    if not os.path.exists(src):
        raise SystemExit(f"{src} not found. Run bake.py first.")
    data = open(src, encoding="utf-8").read().replace("</", "<\\/")
    os.makedirs("dist", exist_ok=True)
    for page_name, out_name in PAGES.items():
        page = open(page_name, encoding="utf-8").read()
        if SLOT not in page:
            raise SystemExit(f"{page_name} has no inline-data slot")
        out = os.path.join("dist", out_name)
        with open(out, "w", encoding="utf-8") as f:
            f.write(page.replace(SLOT, SLOT[:-9] + data + "</script>"))
        print(f"Wrote {out}: {os.path.getsize(out)/1e6:.2f} MB")


if __name__ == "__main__":
    main()
