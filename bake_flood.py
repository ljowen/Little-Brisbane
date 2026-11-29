#!/usr/bin/env python3
"""Bake real flood outlines and ground heights for Tiny Brisbane's Flood button.

Usage:  python3 bake_flood.py
Needs:  pip install shapely numpy pillow
Writes  data/tiny_flood.json

Two real datasets on one 20 m grid over the map box (row 0 is the southern edge):
  mask  one byte per cell; bit n is set where flood n's mapped outline covers the cell
  elev  one byte per cell; ground height in half-metres (0 to 127 m)

The outlines are Brisbane City Council's mapped extents of the 1974, 2011 and 2022
floods. The heights come from open terrain tiles and are coarse (about 30 m data),
so the app only uses them to decide the ORDER in which the outlined area fills.

Flood outlines (c) Brisbane City Council, CC BY 4.0.
Terrain: Mapzen / AWS Terrain Tiles (includes SRTM and Geoscience Australia data).
Peak heights: Bureau of Meteorology, Brisbane City gauge.
"""
import base64, gzip, io, json, math, os, sys, urllib.parse, urllib.request

import numpy as np
import shapely
from PIL import Image
from shapely.geometry import box, shape
from shapely.ops import unary_union

import config

S, W, N, E = config.BBOX
R_EARTH = 6371008.8
COS_MID = math.cos(math.radians((S + N) / 2))
WIDTH = math.radians(E - W) * R_EARTH * COS_MID
HEIGHT = math.radians(N - S) * R_EARTH
CELL = 20.0 if max(WIDTH, HEIGHT) < 9000 else 40.0          # a wider map gets a coarser grid
COLS, ROWS = int(math.ceil(WIDTH / CELL)), int(math.ceil(HEIGHT / CELL))
OUT_FILE = "data/tiny_flood.json"
ODS = "https://data.brisbane.qld.gov.au/api/explore/v2.1/catalog/datasets"
EVENTS = [   # newest first; peaks from the Bureau of Meteorology's Brisbane City gauge record
    {"id": "2022", "name": "February 2022", "date": "28 February 2022", "peak": 3.85,
     "slugs": ["flood-awareness-historic-brisbane-river-and-creek-floods-feb-2022"]},
    {"id": "2011", "name": "January 2011", "date": "13 January 2011", "peak": 4.46,
     "slugs": ["flood-awareness-historic-brisbane-river-floods-jan-2011"]},
    {"id": "1974", "name": "January 1974", "date": "29 January 1974", "peak": 5.45,
     "slugs": ["flood-awareness-historic-brisbane-river-floods-jan-1974"]},
]
UA = {"User-Agent": "tiny-brisbane-bake/0.1 (hobby project; github.com/ljowen)"}


def get(url, timeout=180):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def find_slug(year):
    """Ask the portal for historic flood datasets when the expected name is wrong."""
    try:
        q = urllib.parse.quote(f'search("flood historic {year}")')
        doc = json.loads(get(f"{ODS}?limit=50&where={q}", 60))
        ids = [d["dataset_id"] for d in doc.get("results", [])]
        print(f"  portal search for {year}: {ids[:8]}")
        return [i for i in ids if "historic" in i and year in i]
    except Exception as e:                                     # noqa: BLE001
        print(f"  portal search failed: {e!r}")
        return []


def outline(event):
    """The flood outline inside the box, as one shapely geometry in lon/lat (or None)."""
    frame = box(W, S, E, N)
    for slug in event["slugs"] + find_slug(event["id"]):
        for where in (f"in_bbox(geo_shape,{S},{W},{N},{E})", None):
            url = f"{ODS}/{slug}/exports/geojson" + (f"?where={urllib.parse.quote(where)}" if where else "")
            try:
                raw = get(url)
                feats = json.loads(raw).get("features", [])
                print(f"  {slug} ({'box filter' if where else 'whole city'}): {len(raw)/1e6:.1f} MB, {len(feats)} shapes")
            except Exception as e:                             # noqa: BLE001
                print(f"  {slug} ({'box filter' if where else 'whole city'}): {e!r}")
                continue
            parts = []
            for f in feats:
                if not f.get("geometry"):
                    continue
                g = shape(f["geometry"])
                if not g.is_valid:
                    g = shapely.make_valid(g)
                g = g.intersection(frame)
                if not g.is_empty:
                    parts.append(g)
            if parts:
                return unary_union(parts), slug
            if feats or where is None:
                break                                          # the dataset is real but empty here
    return None, None


def terrain():
    """Ground height in metres at every cell centre, from Terrarium tiles."""
    z = 13 if CELL <= 20 else 12
    n = 2 ** z
    tx = lambda lon: (lon + 180) / 360 * n
    ty = lambda lat: (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    x0, x1, y0, y1 = int(tx(W)), int(tx(E)), int(ty(N)), int(ty(S))
    mosaic = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256), dtype=np.float32)
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            png = get(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png", 60)
            a = np.asarray(Image.open(io.BytesIO(png)).convert("RGB"), dtype=np.float32)
            mosaic[(y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = \
                a[:, :, 0] * 256 + a[:, :, 1] + a[:, :, 2] / 256 - 32768
    print(f"  terrain tiles: {(x1-x0+1)*(y1-y0+1)} at zoom {z}")
    lons = W + (np.arange(COLS) + 0.5) * CELL / WIDTH * (E - W)
    lats = S + (np.arange(ROWS) + 0.5) * CELL / HEIGHT * (N - S)
    px = (lons + 180) / 360 * n * 256 - x0 * 256 - 0.5
    py = (1 - np.arcsinh(np.tan(np.radians(lats))) / math.pi) / 2 * n * 256 - y0 * 256 - 0.5
    PX, PY = np.meshgrid(px, py)
    ix, iy = np.clip(np.floor(PX).astype(int), 0, mosaic.shape[1] - 2), np.clip(np.floor(PY).astype(int), 0, mosaic.shape[0] - 2)
    fx, fy = np.clip(PX - ix, 0, 1), np.clip(PY - iy, 0, 1)
    return (mosaic[iy, ix] * (1 - fx) * (1 - fy) + mosaic[iy, ix + 1] * fx * (1 - fy) +
            mosaic[iy + 1, ix] * (1 - fx) * fy + mosaic[iy + 1, ix + 1] * fx * fy)


def main():
    print(f"Grid {COLS} x {ROWS} cells of {CELL:.0f} m")
    lons = W + (np.arange(COLS) + 0.5) * CELL / WIDTH * (E - W)
    lats = S + (np.arange(ROWS) + 0.5) * CELL / HEIGHT * (N - S)
    LON, LAT = np.meshgrid(lons, lats)
    mask = np.zeros((ROWS, COLS), dtype=np.uint8)
    events = []
    for ev in EVENTS:
        print(f"{ev['name']}:")
        geom, slug = outline(ev)
        if geom is None:
            print("  no outline found; this flood is left out")
            continue
        shapely.prepare(geom)
        inside = shapely.contains_xy(geom, LON, LAT)
        share = float(inside.mean())
        if share < 0.002:
            print("  outline does not reach this map; left out")
            continue
        bit = 1 << len(events)
        mask[inside] |= bit
        events.append({"id": ev["id"], "name": ev["name"], "date": ev["date"], "peak": ev["peak"], "bit": bit,
                       "share": round(share, 4), "dataset": slug})
        print(f"  covers {share*100:.1f}% of the map")
    if not events:
        print("WARNING: no flood outlines were baked.")
        return 1
    print("Terrain:")
    h = terrain()
    print(f"  heights {h.min():.1f} to {h.max():.1f} m, median {np.median(h):.1f} m")
    for ev in events:
        inside = (mask & ev["bit"]) > 0
        ev["ground_p95"] = round(float(np.percentile(h[inside], 95)), 1)
        print(f"  {ev['id']}: ground inside the outline is {np.median(h[inside]):.1f} m at the median, {ev['ground_p95']} m at the 95th percentile")
    elev = np.clip(np.round(h * 2), 0, 254).astype(np.uint8)
    doc = {
        "meta": {"schema": 1, "cell": CELL, "cols": COLS, "rows": ROWS, "events": events,
                 "attribution": "Flood outlines (c) Brisbane City Council, CC BY 4.0. Terrain: Mapzen / AWS Terrain Tiles. "
                                "Peak heights: Bureau of Meteorology."},
        "mask": base64.b64encode(mask.tobytes()).decode(), "elev": base64.b64encode(elev.tobytes()).decode(),
    }
    text = json.dumps(doc, separators=(",", ":"))
    os.makedirs(os.path.dirname(OUT_FILE), exist_ok=True)
    open(OUT_FILE, "w").write(text)
    print(f"Wrote {OUT_FILE}: {len(text)/1e6:.2f} MB, {len(gzip.compress(text.encode(), 9))/1e6:.2f} MB gzipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
