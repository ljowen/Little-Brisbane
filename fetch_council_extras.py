#!/usr/bin/env python3
"""Fetch two Brisbane City Council datasets: bin collection days and dog off-leash areas.

Usage:  python3 fetch_council_extras.py
Writes  data/raw/council_bins.json   collection day and zone for each suburb, plus the calendar of weeks
        data/raw/council_dogs.json   dog off-leash areas, in the same shape as the OpenStreetMap layers

(c) Brisbane City Council, CC BY 4.0.
"""
import collections, json, os, urllib.parse, urllib.request

import config

ODS = "https://data.brisbane.qld.gov.au/api/explore/v2.1/catalog/datasets"
UA = {"User-Agent": "tiny-brisbane-bake/0.1 (hobby project; github.com/ljowen)"}
S, W, N, E = config.BBOX


def get(url, timeout=120):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.loads(r.read())


def fields_of(slug):
    meta = get(f"{ODS}/{slug}", 60)
    names = [f["name"] for f in meta.get("fields", [])]
    print(f"{slug}: fields {names}")
    return names


def pick(names, *words, avoid=()):
    for n in names:
        low = n.lower()
        if all(w in low for w in words) and not any(a in low for a in avoid):
            return n
    return None


def bins():
    out = {"suburbs": {}, "weeks": []}
    slug = "waste-collection-days-collection-days"
    try:
        names = fields_of(slug)
        suburb, day, zone = pick(names, "suburb"), pick(names, "day", avoid=("holiday",)), pick(names, "zone")
        print(f"  using suburb={suburb} day={day} zone={zone}")
        sample = get(f"{ODS}/{slug}/records?limit=2", 60).get("results", [])
        print(f"  sample: {json.dumps(sample)[:600]}")
        if suburb and day:
            cols = ",".join(c for c in (suburb, day, zone) if c)
            tally = collections.defaultdict(collections.Counter)
            offset = 0
            while True:
                q = urllib.parse.urlencode({"select": cols + ",count(*) as n", "group_by": cols, "limit": 100, "offset": offset})
                rows = get(f"{ODS}/{slug}/records?{q}", 120).get("results", [])
                for r in rows:
                    tally[str(r.get(suburb) or "").strip().upper()][(str(r.get(day) or "").strip(), str(r.get(zone) or "").strip() if zone else "")] += r.get("n", 1)
                offset += len(rows)
                if len(rows) < 100 or offset > 20000:
                    break
            for name, c in tally.items():
                (d, z), n = c.most_common(1)[0]
                if name:
                    out["suburbs"][name] = {"day": d, "zone": z, "share": round(n / sum(c.values()), 2)}
            days = collections.Counter(v["day"] for v in out["suburbs"].values())
            zones = collections.Counter(v["zone"] for v in out["suburbs"].values())
            print(f"  {len(out['suburbs'])} suburbs. Days: {dict(days)}. Zones: {dict(zones)}")
    except Exception as e:                                     # noqa: BLE001
        print(f"  bins: {e!r}")
    slug = "waste-collection-days-collection-weeks"
    try:
        fields_of(slug)
        rows = get(f"{ODS}/{slug}/records?limit=100", 60).get("results", [])
        out["weeks"] = rows
        print(f"  {len(rows)} week records. First three: {json.dumps(rows[:3])[:700]}")
    except Exception as e:                                     # noqa: BLE001
        print(f"  weeks: {e!r}")
    return out


def dogs():
    slug, elements = "park-dog-off-leash-areas", []
    try:
        feats = get(f"{ODS}/{slug}/exports/geojson", 180).get("features", [])
        kinds = collections.Counter((f.get("geometry") or {}).get("type") for f in feats)
        print(f"{slug}: {len(feats)} records, geometry {dict(kinds)}, fields {sorted((feats[0].get('properties') or {}).keys())[:16] if feats else []}")
        for f in feats:
            g, p = f.get("geometry") or {}, f.get("properties") or {}
            name = next((str(v) for k, v in p.items() if v and "name" in k.lower()), "")
            if g.get("type") == "Point":
                lon, lat = g["coordinates"][:2]
                if S <= lat <= N and W <= lon <= E:
                    elements.append({"type": "node", "lat": lat, "lon": lon, "tags": {"name": name}})
            else:
                rings = [g["coordinates"][0]] if g.get("type") == "Polygon" else [poly[0] for poly in g.get("coordinates", [])] if g.get("type") == "MultiPolygon" else []
                for ring in rings:
                    if len(ring) >= 4 and S <= ring[0][1] <= N and W <= ring[0][0] <= E:
                        elements.append({"type": "way", "tags": {"name": name}, "geometry": [{"lat": c[1], "lon": c[0]} for c in ring]})
        print(f"  {len(elements)} off-leash areas in the box")
    except Exception as e:                                     # noqa: BLE001
        print(f"  dogs: {e!r}")
    return {"elements": elements}


def main():
    os.makedirs(config.RAW_DIR, exist_ok=True)
    json.dump(bins(), open(os.path.join(config.RAW_DIR, "council_bins.json"), "w"))
    json.dump(dogs(), open(os.path.join(config.RAW_DIR, "council_dogs.json"), "w"))


if __name__ == "__main__":
    main()
