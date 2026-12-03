#!/usr/bin/env python3
"""Fetch Brisbane City Council's individually recorded trees (its botanic collections).

Usage:  python3 fetch_council_trees.py
Writes  data/raw/council_trees.json in the same shape as the OpenStreetMap layers.

The council publishes no city-wide street tree inventory. What it does publish, tree by
tree with species, are its botanic collections (for example Sherwood Arboretum).

(c) Brisbane City Council, CC BY 4.0.
"""
import json, os, urllib.parse, urllib.request

import config

ODS = "https://data.brisbane.qld.gov.au/api/explore/v2.1/catalog/datasets"
UA = {"User-Agent": "little-brisbane-bake/0.1 (hobby project; github.com/ljowen)"}
S, W, N, E = config.BBOX
NAME_KEYS = ("botanical_name", "species", "scientific_name", "taxon", "genus", "common_name", "name", "tree_species")


def get(url, timeout=120):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def main():
    found = []
    for query in ('search("botanic collection")', 'search("tree")'):
        try:
            doc = json.loads(get(f"{ODS}?limit=100&where={urllib.parse.quote(query)}", 60))
            ids = [d["dataset_id"] for d in doc.get("results", [])]
            print(f"portal search {query}: {len(ids)} datasets")
            print("  " + ", ".join(ids))
            found += [i for i in ids if i.startswith("botanic-collection") or ("tree" in i and "species" not in i and "precinct" not in i)]
        except Exception as e:                                 # noqa: BLE001
            print(f"portal search {query} failed: {e!r}")
    elements = []
    for slug in dict.fromkeys(found):
        try:
            feats = json.loads(get(f"{ODS}/{slug}/exports/geojson")).get("features", [])
        except Exception as e:                                 # noqa: BLE001
            print(f"{slug}: {e!r}")
            continue
        kept, keys = 0, set()
        for f in feats:
            g, p = f.get("geometry") or {}, f.get("properties") or {}
            keys.update(p.keys())
            if g.get("type") != "Point":
                continue
            lon, lat = g["coordinates"][:2]
            if not (S <= lat <= N and W <= lon <= E):
                continue
            label = " ".join(str(v) for k, v in p.items() if v and any(n in k.lower() for n in NAME_KEYS))
            elements.append({"type": "node", "lat": lat, "lon": lon, "tags": {"species": label[:120], "source": slug}})
            kept += 1
        print(f"{slug}: {len(feats)} records, {kept} trees in the box. Fields: {sorted(keys)[:14]}")
    os.makedirs(config.RAW_DIR, exist_ok=True)
    with open(os.path.join(config.RAW_DIR, "council_trees.json"), "w", encoding="utf-8") as f:
        json.dump({"elements": elements}, f)
    print(f"Wrote {len(elements)} council trees")


if __name__ == "__main__":
    main()
