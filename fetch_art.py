#!/usr/bin/env python3
"""Fetch lists of Brisbane's public art, to add artists and dates to the artworks on the map.

Usage:  python3 fetch_art.py
Writes  data/raw/wiki_art.json      rows from Wikipedia's "List of public art in Brisbane"
        data/raw/council_art.json   any council public art dataset with locations, if one exists

Positions come from OpenStreetMap (tourism=artwork, read by fetch_pbf.py). Wikipedia's list has
names, places, artists and years but no coordinates, so it is matched to those by name.

Wikipedia text is CC BY-SA 4.0. Council data (c) Brisbane City Council, CC BY 4.0.
"""
import html.parser, json, os, re, urllib.parse, urllib.request

import config

UA = {"User-Agent": "little-brisbane-bake/0.1 (hobby project; github.com/ljowen)"}
WIKI = "https://en.wikipedia.org/api/rest_v1/page/html/List_of_public_art_in_Brisbane"
ODS = "https://data.brisbane.qld.gov.au/api/explore/v2.1/catalog/datasets"
S, W, N, E = config.BBOX


def get(url, timeout=120):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


class Tables(html.parser.HTMLParser):
    """Collects every table as rows of cell text."""

    def __init__(self):
        super().__init__()
        self.tables, self.row, self.cell, self.skip = [], None, None, 0

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
        elif tag in ("style", "script", "sup"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(re.sub(r"\s+", " ", "".join(self.cell)).strip())
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.row:
                self.tables[-1].append(self.row)
            self.row = None
        elif tag in ("style", "script", "sup") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if self.cell is not None and not self.skip:
            self.cell.append(data)


def wikipedia():
    rows = []
    try:
        p = Tables()
        p.feed(get(WIKI).decode("utf-8", "replace"))
        for table in p.tables:
            if not table:
                continue
            head = [c.lower() for c in table[0]]
            if "name" not in head or "location" not in head:
                continue
            col = {k: head.index(k) for k in ("name", "location", "artist", "year") if k in head}
            for r in table[1:]:
                cell = lambda k: r[col[k]] if k in col and col[k] < len(r) else ""
                if cell("name"):
                    rows.append({"name": cell("name"), "location": cell("location"), "artist": cell("artist"), "year": cell("year")})
        print(f"Wikipedia: {len(rows)} artworks listed. First: {rows[:2]}")
    except Exception as e:                                     # noqa: BLE001
        print(f"Wikipedia: {e!r}")
    return rows


def council():
    elements = []
    try:
        q = urllib.parse.quote('search("public art")')
        ids = [d["dataset_id"] for d in json.loads(get(f"{ODS}?limit=50&where={q}", 60)).get("results", [])]
        print(f"council search 'public art': {ids}")
        for slug in [i for i in ids if "art" in i.split("-") or "artwork" in i or "public-art" in i]:
            try:
                feats = json.loads(get(f"{ODS}/{slug}/exports/geojson", 180)).get("features", [])
            except Exception as e:                             # noqa: BLE001
                print(f"  {slug}: {e!r}")
                continue
            kept = 0
            fields = sorted((feats[0].get("properties") or {}).keys())[:20] if feats else []
            for f in feats:
                g, p = f.get("geometry") or {}, f.get("properties") or {}
                if g.get("type") != "Point":
                    continue
                lon, lat = g["coordinates"][:2]
                if not (S <= lat <= N and W <= lon <= E):
                    continue
                find = lambda *words: next((str(v) for k, v in p.items() if v and any(w in k.lower() for w in words)), "")
                elements.append({"type": "node", "lat": lat, "lon": lon, "tags": {
                    "name": find("title", "name", "artwork"), "artist_name": find("artist"), "start_date": find("year", "date"),
                    "artwork_type": find("type", "category")}})
                kept += 1
            print(f"  {slug}: {len(feats)} records, {kept} placed in the box. Fields: {fields}")
    except Exception as e:                                     # noqa: BLE001
        print(f"council art: {e!r}")
    return elements


def main():
    os.makedirs(config.RAW_DIR, exist_ok=True)
    json.dump({"rows": wikipedia()}, open(os.path.join(config.RAW_DIR, "wiki_art.json"), "w", encoding="utf-8"))
    json.dump({"elements": council()}, open(os.path.join(config.RAW_DIR, "council_art.json"), "w", encoding="utf-8"))


if __name__ == "__main__":
    main()
