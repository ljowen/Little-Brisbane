#!/usr/bin/env python3
"""Fetch the buildings OpenStreetMap is missing, from Overture Maps.

Usage:  python3 fetch_overture.py
Needs:  pip install overturemaps
Writes  data/raw/buildings_extra.json in the same shape as the OpenStreetMap layers.

OpenStreetMap has mapped houses in only some Brisbane suburbs. Overture's building set
adds footprints traced from imagery by Microsoft and Google where OpenStreetMap has
none. Only those additions are kept here; OpenStreetMap's own buildings come from the
regional extract, with their tags.

(c) OpenStreetMap contributors, Overture Maps Foundation, Microsoft, Google. ODbL.
"""
import collections, json, os, subprocess, sys, time

import config

S, W, N, E = config.BBOX
OUT = os.path.join(config.RAW_DIR, "buildings_extra.json")
TMP = os.path.join("data", "extract", "overture_buildings.geojsonl")


def main():
    if os.path.exists(OUT) and "--force" not in sys.argv:
        print(f"{OUT} cached, skipping. Use --force to refresh.")
        return
    os.makedirs(os.path.dirname(TMP), exist_ok=True)
    os.makedirs(config.RAW_DIR, exist_ok=True)
    cmd = ["overturemaps", "download", f"--bbox={W},{S},{E},{N}", "-f", "geojsonseq", "--type=building", "-o", TMP]
    print(" ".join(cmd), flush=True)
    started = time.time()
    for attempt, wait in enumerate((0, 45, 120, 240)):         # the catalogue rate-limits; wait and try again
        if wait:
            print(f"  failed; trying again in {wait} s", flush=True)
            time.sleep(wait)
        if subprocess.run(cmd).returncode == 0:
            break
    else:
        raise SystemExit("Overture download failed four times; the map will be built without the extra buildings.")
    print(f"  downloaded {os.path.getsize(TMP)/1e6:.0f} MB in {time.time()-started:.0f} s", flush=True)

    sources, kept, total, first = collections.Counter(), 0, 0, None
    with open(TMP, encoding="utf-8") as src, open(OUT + ".part", "w", encoding="utf-8") as out:
        out.write('{"elements":[')
        for line in src:
            line = line.strip().lstrip("\x1e")
            if not line:
                continue
            f = json.loads(line)
            total += 1
            p, g = f.get("properties") or {}, f.get("geometry") or {}
            if first is None:
                first = {k: p[k] for k in list(p)[:12]}
            src_list = p.get("sources") or []
            if isinstance(src_list, str):
                try:
                    src_list = json.loads(src_list)
                except ValueError:
                    src_list = []
            names = {str(s.get("dataset", "")) for s in src_list if isinstance(s, dict)} or {"unknown"}
            for n in names:
                sources[n] += 1
            if any("openstreetmap" in n.lower() for n in names):
                continue                                       # already in the regional extract, with better tags
            if g.get("type") == "Polygon":
                rings = [g["coordinates"][0]]
            elif g.get("type") == "MultiPolygon":
                rings = [poly[0] for poly in g["coordinates"]]
            else:
                continue
            # What kind of building, where Overture knows: its class (house, warehouse, church...) or broader subtype.
            kind = next((str(p[k]) for k in ("class", "subtype") if isinstance(p.get(k), str) and p.get(k)), "yes")
            tags = {"building": kind}
            if isinstance(p.get("height"), (int, float)) and p["height"] > 0:
                tags["height"] = str(round(p["height"], 1))
            elif isinstance(p.get("num_floors"), (int, float)) and p["num_floors"] > 0:
                tags["building:levels"] = str(int(p["num_floors"]))
            for ring in rings:
                if len(ring) < 4:
                    continue
                el = {"type": "way", "tags": tags, "geometry": [{"lat": round(c[1], 7), "lon": round(c[0], 7)} for c in ring]}
                out.write(("," if kept else "") + json.dumps(el, separators=(",", ":")))
                kept += 1
        out.write("]}")
    os.replace(OUT + ".part", OUT)
    os.remove(TMP)
    print(f"Overture buildings in the box: {total}. By source: {dict(sources)}")
    print(f"First record's fields: {first}")
    print(f"Kept {kept} buildings that OpenStreetMap does not have ({os.path.getsize(OUT)/1e6:.0f} MB)")


if __name__ == "__main__":
    main()
