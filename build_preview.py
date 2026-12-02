#!/usr/bin/env python3
"""Pack the app and the baked map into one self-contained HTML file.

Usage:  python3 build_preview.py [map.json [transit.json [flood.json]]]
Writes  dist/index.html, the 3D diorama (app.html), with the map inlined, and copies the picture and icon
        that show when the address is shared (share.jpg, icon.png) beside it.
It also needs three.js, which it loads from a CDN, so it needs a connection the first time.
"""
import os, shutil, sys
import config

SLOT = '<script id="inline-data" type="application/json"></script>'
TRANSIT_SLOT = '<script id="inline-transit" type="application/json"></script>'
PAGES = {"app.html": "index.html"}


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else config.OUT_FILE
    if not os.path.exists(src):
        raise SystemExit(f"{src} not found. Run bake.py first.")
    data = open(src, encoding="utf-8").read().replace("</", "<\\/")
    extras = {}                                                # slot id -> JSON text, for optional data
    for slot, default, arg in (("inline-transit", "data/tiny_transit.json", 2), ("inline-flood", "data/tiny_flood.json", 3)):
        path = sys.argv[arg] if len(sys.argv) > arg else default
        if os.path.exists(path):
            extras[slot] = open(path, encoding="utf-8").read().replace("</", "<\\/")
        else:
            print(f"note: {path} not found, so that part of the diorama is left out")
    os.makedirs("dist", exist_ok=True)
    for page_name, out_name in PAGES.items():
        page = open(page_name, encoding="utf-8").read()
        if SLOT not in page:
            raise SystemExit(f"{page_name} has no inline-data slot")
        page = page.replace(SLOT, SLOT[:-9] + data + "</script>")
        for slot, text in extras.items():
            tag = f'<script id="{slot}" type="application/json"></script>'
            if tag in page:
                page = page.replace(tag, tag[:-9] + text + "</script>")
        out = os.path.join("dist", out_name)
        with open(out, "w", encoding="utf-8") as f:
            f.write(page)
        print(f"Wrote {out}: {os.path.getsize(out)/1e6:.2f} MB")
    for extra in ("share.jpg", "icon.png"):                    # named in the page's head
        if os.path.exists(extra):
            shutil.copy(extra, "dist")


if __name__ == "__main__":
    main()
