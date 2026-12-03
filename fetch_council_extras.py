#!/usr/bin/env python3
"""Fetch small Brisbane City Council datasets used for local colour.

Usage:  python3 fetch_council_extras.py
Writes  data/raw/dog_parks.json    dog off-leash areas, as points with a radius
        data/raw/bin_days.json     which weekday the bins go out, on a coarse grid (when the data allows)
        data/raw/character.json    City Plan character overlays: pre-1911 sites, commercial character buildings,
                                   and the traditional building character areas (houses from before 1947)

(c) Brisbane City Council, CC BY 4.0.
"""
import collections, json, math, os, urllib.parse, urllib.request

import config

ODS = "https://data.brisbane.qld.gov.au/api/explore/v2.1/catalog/datasets"
UA = {"User-Agent": "little-brisbane-bake/0.1 (hobby project; github.com/ljowen)"}
S, W, N, E = config.BBOX


def get(url, timeout=180):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def search(text):
    try:
        q = urllib.parse.quote(f'search("{text}")')
        doc = json.loads(get(f"{ODS}?limit=100&where={q}", 60))
        return [d["dataset_id"] for d in doc.get("results", [])]
    except Exception as e:                                     # noqa: BLE001
        print(f"  search {text!r} failed: {e!r}")
        return []


def describe(slug):
    try:
        doc = json.loads(get(f"{ODS}/{slug}/records?limit=2", 60))
        first = (doc.get("results") or [{}])[0]
        print(f"  {slug}: {doc.get('total_count')} records. Fields: " +
              "; ".join(f"{k}={str(v)[:40]!r}" for k, v in list(first.items())[:18]))
        return doc.get("total_count") or 0, first
    except Exception as e:                                     # noqa: BLE001
        print(f"  {slug}: {e!r}")
        return 0, {}


def ring_area_centre(ring):
    lat0 = sum(p[1] for p in ring) / len(ring)
    kx, ky = 111195 * math.cos(math.radians(lat0)), 111195
    a = 0
    for p, q in zip(ring, ring[1:]):
        a += p[0] * kx * q[1] * ky - q[0] * kx * p[1] * ky
    return abs(a) / 2, sum(p[0] for p in ring) / len(ring), lat0


def dog_parks(slugs):
    out = []
    for slug in slugs:
        try:
            feats = json.loads(get(f"{ODS}/{slug}/exports/geojson")).get("features", [])
        except Exception as e:                                 # noqa: BLE001
            print(f"  {slug}: {e!r}")
            continue
        kept = 0
        for f in feats:
            g, p = f.get("geometry") or {}, f.get("properties") or {}
            if g.get("type") == "Point":
                lon, lat, radius = g["coordinates"][0], g["coordinates"][1], 35
            elif g.get("type") in ("Polygon", "MultiPolygon"):
                ring = g["coordinates"][0] if g["type"] == "Polygon" else g["coordinates"][0][0]
                area, lon, lat = ring_area_centre(ring)
                radius = max(12, min(90, math.sqrt(area / math.pi)))
            else:
                continue
            if S <= lat <= N and W <= lon <= E:
                name = next((str(v) for k, v in p.items() if v and "name" in k.lower()), "")
                out.append({"type": "node", "lat": lat, "lon": lon, "tags": {"name": name[:60], "radius": round(radius)}})
                kept += 1
        print(f"  {slug}: {len(feats)} features, {kept} in the box")
    return out


def grouped(slug, field):
    """suburb -> the most common value of field, from the portal's own counts."""
    votes, offset = collections.defaultdict(collections.Counter), 0
    while offset < 5000:
        q = urllib.parse.urlencode({"select": f"suburb,{field},count(*) as n", "group_by": f"suburb,{field}", "limit": 100, "offset": offset})
        rows = json.loads(get(f"{ODS}/{slug}/records?{q}", 90)).get("results", [])
        for r in rows:
            if r.get("suburb") and r.get(field):
                votes[r["suburb"].strip().upper()][str(r[field])] += r.get("n") or 0
        if len(rows) < 100:
            break
        offset += 100
    return {k: v.most_common(1)[0][0] for k, v in votes.items()}


def bin_days():
    """Each suburb's outline, bin day, and the next recycling and garden-waste dates."""
    days = grouped("bin-collection-calendar", "collection_day")
    yellow = grouped("bin-collection-calendar", "next_yellow_bin")
    green = grouped("bin-collection-calendar", "next_green_bin")
    print(f"  bin days for {len(days)} suburbs, e.g. {list(days.items())[:4]}")
    feats = json.loads(get(f"{ODS}/kerbside-large-item-collection-schedule/exports/geojson")).get("features", [])
    out = []
    for f in feats:
        g, p = f.get("geometry") or {}, f.get("properties") or {}
        name = (p.get("suburb") or "").strip().upper()
        if name not in days or g.get("type") not in ("Polygon", "MultiPolygon"):
            continue
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        rings = [[[round(c[0], 5), round(c[1], 5)] for c in poly[0][::3]] for poly in polys if len(poly[0]) >= 12]
        if rings:
            out.append({"name": name.title(), "day": days[name], "yellow": yellow.get(name, ""), "green": green.get(name, ""), "rings": rings})
    with open(os.path.join(config.RAW_DIR, "bin_days.json"), "w", encoding="utf-8") as f:
        json.dump({"suburbs": out}, f)
    print(f"Wrote bin days for {len(out)} suburbs with outlines (of {len(feats)} outlines)")


# City Plan 2014 character overlays, and the code each gets: 1 a character-house area, 2 a pre-1911 site,
# 3 a commercial character building. (The dwelling house character overlay is left out: it covers house lots of
# any age, not old houses.)
CHARACTER = [("cp14-traditional-building-character-overlay", 1),
             ("cp14-pre-1911-building-overlay", 2), ("cp14-commercial-character-building-overlay", 3)]


def character():
    out = []
    for slug, kind in CHARACTER:
        try:
            feats = json.loads(get(f"{ODS}/{slug}/exports/geojson?select=geo_shape", 600)).get("features", [])
        except Exception as e:                                 # noqa: BLE001
            print(f"  {slug} failed: {e!r}")
            continue
        n = 0
        for f in feats:
            g = f.get("geometry") or {}
            polys = [g["coordinates"]] if g.get("type") == "Polygon" else g.get("coordinates", []) if g.get("type") == "MultiPolygon" else []
            for poly in polys:
                ring = [[round(x, 6), round(y, 6)] for x, y in poly[0]]
                if len(ring) >= 4 and any(W <= x <= E and S <= y <= N for x, y in ring):
                    out.append({"kind": kind, "ring": ring}); n += 1
        print(f"  {slug}: {n} outlines in the box")
    with open(os.path.join(config.RAW_DIR, "character.json"), "w", encoding="utf-8") as f:
        json.dump({"elements": out}, f, separators=(",", ":"))
    print(f"Wrote {len(out)} character outlines")


def main():
    os.makedirs(config.RAW_DIR, exist_ok=True)
    try:
        character()
    except Exception as e:                                     # noqa: BLE001
        print(f"  character overlays failed: {e!r}")
    found = collections.OrderedDict()
    for text in ("dog", "off leash", "waste collection", "bin", "collection day", "rubbish", "recycling"):
        ids = search(text)
        print(f"search {text!r}: {ids}")
        for i in ids:
            found[i] = True
    print("Dog areas:")
    dogs = [i for i in found if "dog" in i or "leash" in i]
    for slug in dogs:
        describe(slug)
    parks = dog_parks(dogs)
    with open(os.path.join(config.RAW_DIR, "dog_parks.json"), "w", encoding="utf-8") as f:
        json.dump({"elements": parks}, f)
    print(f"Wrote {len(parks)} dog off-leash areas")
    try:
        bin_days()
    except Exception as e:                                     # noqa: BLE001
        print(f"  bin days failed: {e!r}")
    print("Waste and bins:")
    for slug in [i for i in found if any(w in i for w in ("waste", "bin", "rubbish", "recycl", "collection"))]:
        describe(slug)


if __name__ == "__main__":
    main()
