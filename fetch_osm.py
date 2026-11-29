#!/usr/bin/env python3
"""Download raw OpenStreetMap data for the Tiny Brisbane box via Overpass.

Usage:  python3 fetch_osm.py [--force] [layer ...]
Writes one JSON file per layer into data/raw/. Layers already on disk are
skipped unless --force is given. Standard library only.

Map data (c) OpenStreetMap contributors, ODbL.
"""
import json, os, sys, time, urllib.parse, urllib.request
import config

S, W, N, E = config.BBOX
B = f"({S},{W},{N},{E})"

ROAD_RE = ("^(motorway|trunk|primary|secondary|tertiary|residential|unclassified|"
           "motorway_link|trunk_link|primary_link|secondary_link|busway|"
           "bus_guideway|pedestrian)$")

LAYERS = {
    "water": f"""
        way["natural"="water"]{B};
        relation["natural"="water"]{B};
        way["waterway"="riverbank"]{B};
        relation["waterway"="riverbank"]{B};
        way["natural"="coastline"]{B};""",
    "green": f"""
        way["leisure"~"^(park|garden|pitch|golf_course|nature_reserve)$"]{B};
        relation["leisure"~"^(park|garden|pitch|golf_course|nature_reserve)$"]{B};
        way["landuse"~"^(grass|forest|recreation_ground|village_green|cemetery)$"]{B};
        relation["landuse"~"^(grass|forest|recreation_ground|village_green|cemetery)$"]{B};
        way["natural"~"^(wood|scrub)$"]{B};
        relation["natural"~"^(wood|scrub)$"]{B};""",
    "roads": f"""
        way["highway"~"{ROAD_RE}"]{B};
        way["highway"~"^(footway|cycleway|path)$"]["bridge"]{B};""",
    "rail": f"""
        way["railway"~"^(rail|light_rail)$"]{B};
        node["railway"="station"]{B};
        way["railway"="station"]{B};""",
    "ferry": f"""
        way["route"="ferry"]{B};
        node["amenity"="ferry_terminal"]{B};
        way["amenity"="ferry_terminal"]{B};""",
    "bridges": f"""
        way["man_made"="bridge"]{B};
        relation["man_made"="bridge"]{B};""",
    "buildings": f"""
        way["building"]{B};
        relation["building"]{B};""",
}


def fetch(name, body):
    query = f"[out:json][timeout:300];({body});out geom;"
    data = urllib.parse.urlencode({"data": query}).encode()
    last = None
    for attempt in range(4):
        url = config.OVERPASS_URLS[attempt % len(config.OVERPASS_URLS)]
        try:
            req = urllib.request.Request(url, data=data, headers={
                "User-Agent": "tiny-brisbane-bake/0.1 (hobby project)"})
            with urllib.request.urlopen(req, timeout=330) as r:
                raw = r.read()
            parsed = json.loads(raw)          # fails loudly on an HTML error page
            if "elements" not in parsed:
                raise ValueError("no 'elements' in response")
            if parsed.get("remark"):
                raise ValueError("Overpass remark: " + parsed["remark"])
            return raw, len(parsed["elements"])
        except Exception as e:                # noqa: BLE001 - retry any failure
            last = e
            wait = 10 * (attempt + 1)
            print(f"  {name}: {e!r} from {url}; retrying in {wait}s")
            time.sleep(wait)
    raise SystemExit(f"Giving up on layer '{name}': {last!r}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    force = "--force" in sys.argv
    unknown = [a for a in args if a not in LAYERS]
    if unknown:
        raise SystemExit(f"Unknown layer(s) {unknown}. Choose from {list(LAYERS)}")
    os.makedirs(config.RAW_DIR, exist_ok=True)
    for name in (args or LAYERS):
        path = os.path.join(config.RAW_DIR, name + ".json")
        if os.path.exists(path) and not force:
            print(f"{name}: cached ({os.path.getsize(path)/1e6:.1f} MB), skipping")
            continue
        print(f"{name}: fetching ...")
        raw, n = fetch(name, LAYERS[name])
        with open(path, "wb") as f:
            f.write(raw)
        print(f"{name}: {n} elements, {len(raw)/1e6:.1f} MB")
        time.sleep(2)                         # be polite to the public server
    print("Done. Next: python3 bake.py")


if __name__ == "__main__":
    main()
