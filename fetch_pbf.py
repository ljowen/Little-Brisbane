#!/usr/bin/env python3
"""Fetch OpenStreetMap data for Greater Brisbane from one regional extract.

Usage:  python3 fetch_pbf.py [--force] [extract.osm.pbf]
Needs:  pip install osmium
Writes  data/raw/<layer>.json in the same shape fetch_osm.py produces, so bake.py
        reads either. Use this for a large box: public Overpass servers time out
        on anything this size.

To keep the model light, detail thins out away from the centre: every building is
kept inside config.INNER_BBOX, and outside it only large or tall ones.

Map data (c) OpenStreetMap contributors, ODbL. Extract by BBBike.org.
"""
import json, math, os, sys, time, urllib.request

import osmium

import config

EXTRACTS = [
    "https://download.bbbike.org/osm/bbbike/Brisbane/Brisbane.osm.pbf",
]
S, W, N, E = config.BBOX
IS, IW, IN, IE = config.INNER_BBOX
PAD = 0.004
M_LAT = 111195.0
M_LON = 111195.0 * math.cos(math.radians((S + N) / 2))

KEEP = ("name", "building", "building:levels", "height", "layer", "location", "bridge", "tunnel", "covered",
        "highway", "railway", "service", "route", "amenity", "natural", "water", "waterway", "leisure",
        "landuse", "man_made", "aeroway", "wetland", "species", "genus", "taxon", "species:en", "leaf_type", "bicycle", "footway", "segregated", "tourism", "artist_name", "artwork_type", "start_date", "material", "historic", "sport", "power", "voltage", "building:part", "min_height", "building:min_level", "roof:shape", "roof:height", "roof:levels", "building:colour", "roof:colour", "building:material", "golf")
ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary", "residential", "unclassified", "motorway_link",
         "trunk_link", "primary_link", "secondary_link", "busway", "bus_guideway", "pedestrian"}
FOOT = {"footway", "cycleway", "path"}
GREEN_LEISURE = {"park", "garden", "pitch", "golf_course", "nature_reserve"}
GOLF = {"fairway", "green", "tee", "bunker", "hole"}            # the parts of a golf course that are drawn, and the holes played
SPORTS = {"soccer", "tennis", "bowls"}                          # pitches that get players (cricket has its own)
GREEN_LANDUSE = {"grass", "forest", "recreation_ground", "village_green", "cemetery"}
GREEN_NATURAL = {"wood", "scrub", "wetland"}
LAYERS = ("water", "green", "roads", "rail", "ferry", "bridges", "buildings", "aero", "trees", "signals", "paths", "art", "play", "power", "golf")


class Out:
    """Writes {"elements": [...]} a row at a time, so memory stays flat."""

    def __init__(self, name):
        self.path = os.path.join(config.RAW_DIR, name + ".json")
        self.f = open(self.path + ".part", "w", encoding="utf-8")
        self.f.write('{"elements":[')
        self.n = 0

    def add(self, el):
        self.f.write(("," if self.n else "") + json.dumps(el, separators=(",", ":"), ensure_ascii=False))
        self.n += 1

    def close(self):
        self.f.write("]}")
        self.f.close()
        os.replace(self.path + ".part", self.path)


def tags_of(obj):
    return {k: obj.tags[k] for k in KEEP if k in obj.tags}


def inside(lat, lon, pad=PAD):
    return S - pad <= lat <= N + pad and W - pad <= lon <= E + pad


def ring_points(ring):
    return [{"lat": round(n.lat, 7), "lon": round(n.lon, 7)} for n in ring]


def touches_box(pts):
    lats = [p["lat"] for p in pts]
    lons = [p["lon"] for p in pts]
    return max(lats) >= S - PAD and min(lats) <= N + PAD and max(lons) >= W - PAD and min(lons) <= E + PAD


def ring_area(pts):
    a = 0.0
    for p, q in zip(pts, pts[1:]):
        a += p["lon"] * q["lat"] - q["lon"] * p["lat"]
    return abs(a) / 2 * M_LAT * M_LON


def number(text):
    try:
        return float(str(text).replace(",", ".").split()[0].rstrip("m"))
    except (ValueError, IndexError):
        return None


class Handler(osmium.SimpleHandler):
    def __init__(self, out):
        super().__init__()
        self.out = out
        self.seen = self.kept_buildings = self.dropped_buildings = 0

    def node(self, n):
        t = n.tags
        if t.get("railway") == "station":
            layer = "rail"
        elif t.get("amenity") == "ferry_terminal":
            layer = "ferry"
        elif t.get("natural") == "tree":
            layer = "trees"
        elif t.get("highway") == "traffic_signals":
            layer = "signals"
        elif t.get("power") == "tower":
            layer = "power"
        elif t.get("tourism") == "artwork" or t.get("historic") in ("memorial", "monument") and t.get("name"):
            layer = "art"
        elif t.get("golf") == "pin":
            layer = "golf"                                     # the flag on a green
        elif t.get("amenity") in ("bbq", "pub") or t.get("leisure") == "playground":
            layer = "play"                                     # park barbecues, playgrounds and pubs
        else:
            return
        if not n.location.valid() or not inside(n.location.lat, n.location.lon, 0):
            return
        self.out[layer].add({"type": "node", "id": n.id, "lat": n.location.lat, "lon": n.location.lon, "tags": tags_of(n)})

    def way(self, w):
        t = w.tags
        if t.get("golf") in GOLF:                              # fairways, greens, tees, bunkers and the holes' lines; may be kept below too
            pts = [{"lat": round(n.lat, 7), "lon": round(n.lon, 7)} for n in w.nodes if n.location.valid()]
            if len(pts) >= 2 and touches_box(pts):
                self.out["golf"].add({"type": "way", "id": w.id, "tags": {k: t.get(k) for k in ("golf", "par", "ref") if t.get(k)}, "geometry": pts})
        hw, rw = t.get("highway"), t.get("railway")
        if hw in ROADS or (hw in FOOT and t.get("bridge") not in (None, "no")):
            layer = "roads"
        elif hw in FOOT or hw == "steps":
            # Footpaths and cycleways, kerbside footpaths included. Crossings are left out.
            if t.get("footway") == "crossing" or t.get("tunnel") not in (None, "no") or t.get("indoor") == "yes":
                return
            layer = "paths"
        elif rw in ("rail", "light_rail"):
            layer = "rail"
        elif t.get("route") == "ferry":
            layer = "ferry"
        elif t.get("natural") == "coastline":
            layer = "water"
        elif t.get("aeroway") in ("runway", "taxiway"):
            layer = "aero"
        elif t.get("power") in ("line", "minor_line"):
            layer = "power"                                    # overhead transmission lines
        elif t.get("natural") == "cliff" or t.get("man_made") == "pier":
            layer = "play"                                     # cliffs for the climbers, piers for the anglers
        elif t.get("waterway") == "river" and "Brisbane River" in (t.get("name") or ""):
            layer = "water"
        else:
            return
        pts = [{"lat": round(n.lat, 7), "lon": round(n.lon, 7)} for n in w.nodes if n.location.valid()]
        if len(pts) >= 2 and touches_box(pts):
            self.out[layer].add({"type": "way", "id": w.id, "tags": tags_of(w), "geometry": pts})

    def area(self, a):
        t = a.tags
        if t.get("leisure") == "pitch" and "cricket" in (t.get("sport") or ""):   # cricket grounds, as points
            try:
                ring = ring_points(next(iter(a.outer_rings())))
                lat, lon = sum(p["lat"] for p in ring) / len(ring), sum(p["lon"] for p in ring) / len(ring)
                if inside(lat, lon, 0):
                    self.out["play"].add({"type": "node", "id": a.orig_id(), "lat": lat, "lon": lon, "tags": {"sport": "cricket"}})
            except Exception:                                  # noqa: BLE001
                pass
        if t.get("leisure") == "pitch" and set((t.get("sport") or "").split(";")) & SPORTS:   # club grounds, with their outline
            try:
                ring = ring_points(next(iter(a.outer_rings())))
                if len(ring) >= 4 and touches_box(ring):
                    self.out["play"].add({"type": "way", "id": a.orig_id(), "tags": {"leisure": "pitch", "sport": t.get("sport")}, "geometry": ring})
            except Exception:                                  # noqa: BLE001
                pass
        if t.get("leisure") == "playground" or t.get("amenity") in ("bbq", "pub"):   # drawn as outlines: kept as points
            try:
                ring = ring_points(next(iter(a.outer_rings())))
                lat, lon = sum(p["lat"] for p in ring) / len(ring), sum(p["lon"] for p in ring) / len(ring)
                if inside(lat, lon, 0):
                    self.out["play"].add({"type": "node", "id": a.orig_id(), "lat": lat, "lon": lon,
                                          "tags": {k: t.get(k) for k in ("leisure", "amenity") if t.get(k)}})
            except Exception:                                  # noqa: BLE001
                pass
        if t.get("tourism") == "artwork":                      # artworks drawn as outlines become points
            try:
                ring = ring_points(next(iter(a.outer_rings())))
                lat, lon = sum(p["lat"] for p in ring) / len(ring), sum(p["lon"] for p in ring) / len(ring)
                if inside(lat, lon, 0):
                    self.out["art"].add({"type": "node", "id": a.orig_id(), "lat": lat, "lon": lon, "tags": tags_of(a)})
            except Exception:                                  # noqa: BLE001
                pass
            if "building" not in t:
                return
        if "building:part" in t and t.get("building:part") != "no" and "building" not in t:
            try:                                               # a mapped piece of a building: podium, tower, roof and so on
                for outer in a.outer_rings():
                    pts = ring_points(outer)
                    if len(pts) >= 4 and inside(pts[0]["lat"], pts[0]["lon"], 0):
                        self.out["buildings"].add({"type": "way", "id": a.orig_id(), "tags": tags_of(a), "geometry": pts})
            except Exception:                                  # noqa: BLE001
                pass
            return
        if t.get("leisure") == "stadium" and t.get("name") and "building" not in t:
            try:                                               # a stadium mapped as a ground, not a building: keep its outline too
                for outer in a.outer_rings():
                    pts = ring_points(outer)
                    if len(pts) >= 4 and inside(pts[0]["lat"], pts[0]["lon"], 0):
                        self.out["buildings"].add({"type": "way", "id": a.orig_id(), "tags": dict(tags_of(a), building="stadium"), "geometry": pts})
            except Exception:                                  # noqa: BLE001
                pass
        if "building" in t:
            layer = "buildings"
        elif t.get("natural") == "water" or t.get("waterway") == "riverbank":
            layer = "water"
        elif t.get("leisure") in GREEN_LEISURE or t.get("landuse") in GREEN_LANDUSE or t.get("natural") in GREEN_NATURAL:
            layer = "green"
        elif t.get("man_made") == "bridge":
            layer = "bridges"
        elif t.get("aeroway") in ("apron", "aerodrome"):
            layer = "aero"
        elif t.get("railway") == "station" or t.get("amenity") == "ferry_terminal":
            layer = "rail" if t.get("railway") == "station" else "ferry"
        else:
            return
        try:
            outers = list(a.outer_rings())
        except Exception:                                      # noqa: BLE001 - a broken multipolygon
            return
        tags = tags_of(a)
        for outer in outers:
            pts = ring_points(outer)
            if len(pts) < 4 or not touches_box(pts):
                continue
            if layer == "buildings":
                lat = sum(p["lat"] for p in pts) / len(pts)
                lon = sum(p["lon"] for p in pts) / len(pts)
                if not inside(lat, lon, 0):
                    continue
                if not (IS <= lat <= IN and IW <= lon <= IE):  # away from the centre: big or tall only
                    tall = (number(t.get("height")) or 0) >= config.OUTER_TALL or (number(t.get("building:levels")) or 0) >= 4
                    if not tall and ring_area(pts) < config.OUTER_MIN_BUILDING_AREA:
                        self.dropped_buildings += 1
                        continue
                self.kept_buildings += 1
                self.out[layer].add({"type": "way", "id": a.orig_id(), "tags": tags, "geometry": pts})   # holes ignored
                continue
            inners = [ring_points(r) for r in a.inner_rings(outer)]
            if inners:
                self.out[layer].add({"type": "relation", "id": a.orig_id(), "tags": tags, "members":
                                     [{"type": "way", "role": "outer", "geometry": pts}] +
                                     [{"type": "way", "role": "inner", "geometry": r} for r in inners if len(r) >= 4]})
            else:
                self.out[layer].add({"type": "way", "id": a.orig_id(), "tags": tags, "geometry": pts})


def download(dest):
    for url in EXTRACTS:
        try:
            print(f"Downloading {url} ...", flush=True)
            req = urllib.request.Request(url, headers={"User-Agent": "little-brisbane-bake/0.1 (hobby project; github.com/ljowen)"})
            with urllib.request.urlopen(req, timeout=300) as r, open(dest + ".part", "wb") as f:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
            os.replace(dest + ".part", dest)
            print(f"  {os.path.getsize(dest)/1e6:.1f} MB", flush=True)
            return
        except Exception as e:                                 # noqa: BLE001
            print(f"  failed: {e!r}", flush=True)
    raise SystemExit("Could not download a regional extract.")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    os.makedirs(config.RAW_DIR, exist_ok=True)
    done = all(os.path.exists(os.path.join(config.RAW_DIR, l + ".json")) for l in LAYERS)
    if done and "--force" not in sys.argv:
        print("All layers cached, skipping. Use --force to refresh.")
        return
    src = args[0] if args else os.path.join("data", "extract", "region.osm.pbf")
    if not args:
        os.makedirs(os.path.dirname(src), exist_ok=True)
        if not os.path.exists(src):
            download(src)
    try:
        b = osmium.io.Reader(src).header().box()
        print(f"Extract covers lon {b.bottom_left.lon:.3f} to {b.top_right.lon:.3f}, lat {b.bottom_left.lat:.3f} to {b.top_right.lat:.3f}")
        if b.valid() and not (b.bottom_left.lon <= W and b.top_right.lon >= E and b.bottom_left.lat <= S and b.top_right.lat >= N):
            print("  WARNING: the extract does not cover the whole box; edges of the map will be empty.")
    except Exception as e:                                     # noqa: BLE001
        print(f"  (extract bounds not readable: {e!r})")
    out = {l: Out(l) for l in LAYERS}
    h = Handler(out)
    started = time.time()
    h.apply_file(src, locations=True, idx="flex_mem")
    for l in LAYERS:
        out[l].close()
        print(f"{l}: {out[l].n} elements, {os.path.getsize(out[l].path)/1e6:.1f} MB")
    print(f"Buildings kept {h.kept_buildings}, dropped as small and far from the centre {h.dropped_buildings}")
    print(f"Done in {time.time()-started:.0f} s. Next: python3 bake.py")


if __name__ == "__main__":
    main()
