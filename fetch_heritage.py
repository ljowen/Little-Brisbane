#!/usr/bin/env python3
"""Fetch Brisbane's heritage places from Wikipedia's "Heritage of Brisbane" category.

Usage:  python3 fetch_heritage.py
Writes  data/raw/heritage.json   one row per article that has coordinates: title, lat, lon, description

Walks the category and its sub-categories (heritage registers, by suburb) through the MediaWiki API.
Wikipedia text is CC BY-SA 4.0.
"""
import json, os, time, urllib.parse, urllib.request

import config

API = "https://en.wikipedia.org/w/api.php"
ROOT = "Category:Heritage of Brisbane"
UA = {"User-Agent": "little-brisbane-bake/0.1 (hobby project; github.com/ljowen)"}
S, W, N, E = config.BBOX
MAX_DEPTH, MAX_CATEGORIES = 4, 400


def api(params):
    params = dict(params, format="json", formatversion="2")
    url = API + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.loads(r.read())


def members(category):
    """Pages (with coordinates and descriptions) and sub-categories directly in one category."""
    pages, subcats, cont = [], [], {}
    while True:
        doc = api(dict({"action": "query", "generator": "categorymembers", "gcmtitle": category, "gcmlimit": "200",
                        "gcmtype": "page|subcat", "prop": "coordinates|description", "colimit": "200"}, **cont))
        for p in (doc.get("query") or {}).get("pages", []):
            if p.get("ns") == 14:
                subcats.append(p["title"])
            elif p.get("ns") == 0:
                pages.append(p)
        cont = doc.get("continue") or {}
        if not cont:
            break
        time.sleep(0.1)
    return pages, subcats


def main():
    seen_cats, queue, found, no_coords = {ROOT}, [(ROOT, 0)], {}, 0
    while queue and len(seen_cats) <= MAX_CATEGORIES:
        cat, depth = queue.pop(0)
        try:
            pages, subcats = members(cat)
        except Exception as e:                                 # noqa: BLE001
            print(f"  {cat}: {e!r}")
            continue
        for p in pages:
            c = (p.get("coordinates") or [{}])[0]
            if "lat" not in c:
                no_coords += p["title"] not in found
                continue
            if S <= c["lat"] <= N and W <= c["lon"] <= E:
                found[p["title"]] = {"title": p["title"], "lat": c["lat"], "lon": c["lon"], "desc": p.get("description", "")}
        if depth < MAX_DEPTH:
            for s in subcats:
                if s not in seen_cats:
                    seen_cats.add(s)
                    queue.append((s, depth + 1))
        time.sleep(0.1)
    rows = sorted(found.values(), key=lambda r: r["title"])
    os.makedirs(config.RAW_DIR, exist_ok=True)
    json.dump({"rows": rows}, open(os.path.join(config.RAW_DIR, "heritage.json"), "w", encoding="utf-8"))
    print(f"Heritage: walked {len(seen_cats)} categories, {len(rows)} places with coordinates inside the map, {no_coords} articles without coordinates")
    print("  sample: " + "; ".join(r["title"] for r in rows[:12]))


if __name__ == "__main__":
    main()
