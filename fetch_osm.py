#!/usr/bin/env python3
"""Download raw OpenStreetMap data for the Little Brisbane box via Overpass.

Usage:  python3 fetch_osm.py [--force] [layer ...]
Writes one JSON file per layer into data/raw/. Layers already on disk are
skipped unless --force is given. Standard library only.

Map data (c) OpenStreetMap contributors, ODbL.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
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
    """Return (raw bytes, element count), or raise RuntimeError after all tries."""
    query = f"[out:json][timeout:120];({body});out geom;"
    data = urllib.parse.urlencode({"data": query}).encode()
    last = None
    for attempt in range(3 * len(config.OVERPASS_URLS)):
        url = config.OVERPASS_URLS[attempt % len(config.OVERPASS_URLS)]
        host = urllib.parse.urlparse(url).netloc
        started = time.time()
        try:
            req = urllib.request.Request(url, data=data, headers={
                "User-Agent": "little-brisbane-bake/0.1 (hobby project; github.com/ljowen)",
                "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=100) as r:
                raw = r.read()
            parsed = json.loads(raw)          # fails loudly on an HTML error page
            if "elements" not in parsed:
                raise ValueError("no 'elements' in response")
            if parsed.get("remark"):
                raise ValueError("Overpass remark: " + parsed["remark"])
            return raw, len(parsed["elements"])
        except Exception as e:                # noqa: BLE001 - retry any failure
            detail = ""
            if isinstance(e, urllib.error.HTTPError):
                try:
                    detail = " body: " + e.read(300).decode("utf-8", "replace").replace("\n", " ")
                except Exception:             # noqa: BLE001
                    pass
            last = f"{type(e).__name__}: {e}{detail}"
            print(f"  {name}: {host} failed after {time.time()-started:.0f}s - {last}", flush=True)
            # back off harder after each full pass over the mirrors
            time.sleep(5 if (attempt + 1) % len(config.OVERPASS_URLS) else 30 * (attempt + 1) // len(config.OVERPASS_URLS))
    raise RuntimeError(last)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    force = "--force" in sys.argv
    unknown = [a for a in args if a not in LAYERS]
    if unknown:
        raise SystemExit(f"Unknown layer(s) {unknown}. Choose from {list(LAYERS)}")
    os.makedirs(config.RAW_DIR, exist_ok=True)
    failed = []
    for name in (args or LAYERS):
        path = os.path.join(config.RAW_DIR, name + ".json")
        if os.path.exists(path) and not force:
            print(f"{name}: cached ({os.path.getsize(path)/1e6:.1f} MB), skipping", flush=True)
            continue
        print(f"{name}: fetching ...", flush=True)
        try:
            raw, n = fetch(name, LAYERS[name])
        except RuntimeError as e:
            print(f"{name}: GAVE UP - {e}", flush=True)
            failed.append(name)
            continue
        with open(path, "wb") as f:
            f.write(raw)
        print(f"{name}: {n} elements, {len(raw)/1e6:.1f} MB", flush=True)
        time.sleep(2)                         # be polite to the public server
    if failed:
        raise SystemExit(f"Failed layers: {failed}. Run again to retry just those.")
    print("Done. Next: python3 bake.py")


if __name__ == "__main__":
    main()
