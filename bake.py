#!/usr/bin/env python3
"""Bake raw OpenStreetMap layers into one compact file for the Tiny Brisbane app.

Usage:  python3 bake.py
Reads   data/raw/*.json   (from fetch_osm.py)
Writes  data/tiny_brisbane.json

Output format (schema 1). All coordinates are integers in units of
meta.unit metres, measured east (x) and north (y) from the south-west corner
of the box. Point lists are flat: [x0, y0, x1, y1, ...].

  meta       box, unit, size, counts, attribution
  water      [polygon, ...]   polygon = [outer_ring, hole, ...], rings not closed
  green      same shape as water
  roads      [[class, flags, points], ...]
               class: 0 motorway/trunk, 1 primary, 2 secondary/tertiary,
                      3 local street, 4 busway, 5 foot or cycle bridge
               flags: 1 = bridge, 2 = tunnel, 4 = covered (under a roof)
  rail       [[flags, points], ...]
  ferry      [points, ...]                      ferry route lines
  buildings  packed: base64 of 8 bytes per small building when there are many (see building_layer),
             otherwise
             rects: flat [cx, cy, width, depth, angle_deg, height_m] * n
             polys: [[height_m, ring], ...]     larger or taller buildings
  labels     [[x, y, kind, name], ...]          kind: station | ferry | bridge | airport
  aero       runways and taxiways as point lists, aprons as polygons
  river      [points, ...]                      centre line of the Brisbane River
  green      parks and lawns; bush: woodland and reserves; wetland: mangroves and marsh
  trees      flat [x, y, type, ...]             individually mapped trees; type indexes tree_types
  signals    flat [x, y, ...]                   one point per signalled intersection
  paths      [[kind, points], ...]              off-road paths; kind 0 walking, 1 cycling
  dogparks   [[x, y, radius_m], ...]            council dog off-leash areas
  art        [[x, y, kind, name, artist, year], ...]   public artworks
  heritage   [[x, y, name], ...]                heritage places from Wikipedia's category
  play       cricket: flat [x, y, ...] grounds; piers: flat [x, y, ...]; cliffs: [points, ...]
  bins       grid of suburb indexes on 400 m squares, and per suburb [name, weekday (0 Monday), next recycling date, next garden date]

Map data (c) OpenStreetMap contributors, ODbL.
"""
import base64, datetime, gzip, json, math, os, re, struct, sys

from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import linemerge, polygonize, unary_union
from shapely.validation import make_valid

import config

S, W, N, E = config.BBOX
R_EARTH = 6371008.8
COS_MID = math.cos(math.radians((S + N) / 2))
WIDTH = math.radians(E - W) * R_EARTH * COS_MID      # metres
HEIGHT = math.radians(N - S) * R_EARTH
BOX = box(0, 0, WIDTH, HEIGHT)
U = config.UNIT
warnings = []


def warn(msg):
    warnings.append(msg)
    print("  WARNING:", msg)


# ---------- reading and projecting ----------

def load(name):
    path = os.path.join(config.RAW_DIR, name + ".json")
    if not os.path.exists(path):
        warn(f"{path} is missing; layer '{name}' will be empty")
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("elements", [])


def proj(lat, lon):
    return (math.radians(lon - W) * R_EARTH * COS_MID,
            math.radians(lat - S) * R_EARTH)


def coords(geometry):
    return [proj(p["lat"], p["lon"]) for p in geometry if p]


def element_line(el):
    pts = coords(el.get("geometry", []))
    return LineString(pts) if len(pts) >= 2 else None


def polys_of(geom):
    """Every Polygon inside any geometry, after repairing it."""
    if geom is None or geom.is_empty:
        return []
    if not geom.is_valid:
        geom = make_valid(geom)
    if geom.geom_type == "Polygon":
        return [geom]
    return [p for g in getattr(geom, "geoms", []) for p in polys_of(g)]


def element_polygon(el):
    """Area geometry of a closed way or a multipolygon relation, or None."""
    if el["type"] == "way":
        pts = coords(el.get("geometry", []))
        if len(pts) < 4 or pts[0] != pts[-1]:
            return None
        return unary_union(polys_of(Polygon(pts)))
    if el["type"] == "relation":
        outer, inner = [], []
        for m in el.get("members", []):
            if m.get("type") != "way" or "geometry" not in m:
                continue
            pts = coords(m["geometry"])
            if len(pts) >= 2:
                (inner if m.get("role") == "inner" else outer).append(LineString(pts))
        if not outer:
            return None
        area = unary_union(list(polygonize(unary_union(outer))))
        if inner:
            area = area.difference(unary_union(list(polygonize(unary_union(inner)))))
        return area
    return None


def centre_of(el):
    if el["type"] == "node":
        return proj(el["lat"], el["lon"])
    pts = coords(el.get("geometry", []))
    if not pts and el["type"] == "relation":
        pts = [p for m in el.get("members", []) for p in coords(m.get("geometry", []))]
    if not pts:
        return None
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


# ---------- quantising ----------

def q(v):
    return int(round(v / U))


def flat(points, closed=False):
    """Quantise to the integer grid, drop repeats, return a flat list."""
    out, last = [], None
    for x, y in points:
        p = (q(x), q(y))
        if p != last:
            out.append(p)
            last = p
    if closed and len(out) > 1 and out[0] == out[-1]:
        out.pop()
    return [c for p in out for c in p]


# ---------- layers ----------

def sea_polygons(elements):
    """Open sea inside the box, built from coastline ways (OpenStreetMap keeps water on their right)."""
    lines = [l for l in (element_line(el) for el in elements
                         if el["type"] == "way" and el.get("tags", {}).get("natural") == "coastline") if l is not None]
    if not lines:
        return []
    merged = linemerge(MultiLineString(lines)) if len(lines) > 1 else lines[0]
    parts = [l for l in lines_of(merged.intersection(BOX)) if l.length > 1]
    if not parts:
        return []
    faces = list(polygonize(unary_union([BOX.boundary] + parts)))
    sea = []
    for f in faces:
        votes = 0
        for l in parts:
            if l.length < 30 or not f.intersects(l):
                continue
            for frac in (0.25, 0.5, 0.75):
                d = l.length * frac
                a, p, b2 = l.interpolate(max(0, d - 3)), l.interpolate(d), l.interpolate(min(l.length, d + 3))
                dx, dy = b2.x - a.x, b2.y - a.y
                n = math.hypot(dx, dy) or 1
                if f.contains(Point(p.x + dy / n * 6, p.y - dx / n * 6)):
                    votes += 1
                if f.contains(Point(p.x - dy / n * 6, p.y + dx / n * 6)):
                    votes -= 1
        if votes > 0:
            sea.append(f)
    print(f"  coastline: {len(parts)} stretches, {len(faces)} pieces, {len(sea)} are sea "
          f"({sum(f.area for f in sea)/1e6:.1f} km2)")
    return sea


TREE_TYPES = ["tree", "eucalypt", "jacaranda", "poinciana", "fig", "palm", "pine", "mangrove"]
TREE_WORDS = [   # first match wins; matched against species, genus and common-name tags, lower case
    (1, ("eucalypt", "corymbia", "angophora", "lophostemon", "gum", "ironbark", "bloodwood", "stringybark", "brush box", "tallowwood", "melaleuca", "paperbark")),
    (2, ("jacaranda",)),
    (3, ("delonix", "poinciana")),
    (4, ("ficus", "fig")),
    (5, ("palm", "archontophoenix", "livistona", "phoenix", "syagrus", "roystonea", "wodyetia", "howea", "washingtonia")),
    (6, ("araucaria", "agathis", "pinus", "pine", "callitris", "cupress", "casuarina", "she-oak", "sheoak")),
    (7, ("mangrove", "avicennia", "rhizophora")),
]


def tree_type(tags):
    text = " ".join(str(tags.get(k, "")) for k in ("species", "genus", "taxon", "species:en", "name")).lower()
    if not text.strip():
        return 0
    for kind, words in TREE_WORDS:
        if any(w in text for w in words):
            return kind
    return 0


def tree_layer(*sources):
    """Individually mapped trees: flat [x, y, type, ...]."""
    out, seen, kinds = [], set(), [0] * len(TREE_TYPES)
    for elements in sources:
        for el in elements:
            if el.get("type") != "node" or "lat" not in el:
                continue
            x, y = proj(el["lat"], el["lon"])
            if not (0 <= x <= WIDTH and 0 <= y <= HEIGHT):
                continue
            key = (int(x // 3), int(y // 3))                   # one tree per 3 m cell
            if key in seen:
                continue
            seen.add(key)
            k = tree_type(el.get("tags", {}))
            kinds[k] += 1
            out += [q(x), q(y), k]
    print("  mapped trees: " + ", ".join(f"{TREE_TYPES[i]} {n}" for i, n in enumerate(kinds) if n))
    return out


def signal_layer(elements):
    """Traffic signals, one point per intersection: flat [x, y, ...]."""
    cells = {}
    for el in elements:
        if el.get("type") != "node" or "lat" not in el:
            continue
        x, y = proj(el["lat"], el["lon"])
        if 0 <= x <= WIDTH and 0 <= y <= HEIGHT:
            cells.setdefault((int(x // 45), int(y // 45)), []).append((x, y))
    out, used = [], set()
    for key in sorted(cells):
        if key in used:
            continue
        pts = []
        for dx in (0, 1):                                      # merge with the cells to the east and north
            for dy in (-1, 0, 1):
                k2 = (key[0] + dx, key[1] + dy)
                if k2 in cells and k2 not in used and (dx or dy >= 0):
                    near = [p for p in cells[k2] if not pts or math.hypot(p[0] - pts[0][0], p[1] - pts[0][1]) < 45]
                    if len(near) == len(cells[k2]):
                        used.add(k2)
                    pts += near
        if pts:
            out += [q(sum(p[0] for p in pts) / len(pts)), q(sum(p[1] for p in pts) / len(pts))]
    return out


def path_layer(elements):
    """Off-road paths: [[kind, points], ...] with kind 0 for walking and 1 for cycling."""
    groups = {0: [], 1: []}
    for el in elements:
        tags = el.get("tags", {})
        line = element_line(el) if el["type"] == "way" else None
        if line is None:
            continue
        cycle = tags.get("highway") == "cycleway" or tags.get("bicycle") == "designated"
        groups[1 if cycle else 0].append(line)
    out = []
    for kind, lines in groups.items():
        out += [[kind, pts] for pts in merge_clip(lines, 2.5) if len(pts) >= 4]
    return out


def art_layer(osm, council, wiki_rows):
    """Public artworks: [[x, y, kind, name, artist, year], ...]. kind: statue | sculpture | mural | memorial.

    Positions come from OpenStreetMap and any council dataset. Wikipedia's list has no coordinates,
    so it only adds artists and years to works whose names match.
    """
    plain = lambda s: re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()
    wiki = {}
    for r in wiki_rows:
        wiki.setdefault(plain(r.get("name")), r)
    out, seen, matched = [], set(), set()
    for el in list(osm) + list(council):
        if el.get("type") != "node" or "lat" not in el:
            continue
        tags = el.get("tags", {})
        name = str(tags.get("name") or "").strip()
        x, y = proj(el["lat"], el["lon"])
        if not name or not (0 <= x <= WIDTH and 0 <= y <= HEIGHT):
            continue
        key = (plain(name), int(x // 40), int(y // 40))
        if key in seen:
            continue
        seen.add(key)
        w = wiki.get(plain(name))
        if w:
            matched.add(plain(name))
        artist = str(tags.get("artist_name") or (w or {}).get("artist") or "").strip()
        year = (re.search(r"\d{4}", str(tags.get("start_date") or (w or {}).get("year") or "")) or [""])[0]
        kind_tag = str(tags.get("artwork_type") or "").lower()
        kind = ("mural" if any(k in kind_tag for k in ("mural", "paint", "graffiti", "mosaic", "street")) else
                "statue" if any(k in kind_tag for k in ("statue", "bust")) else
                "memorial" if tags.get("historic") else "sculpture")
        out.append([q(x), q(y), kind, name[:70], artist[:60], year])
    print(f"  public art: {len(out)} works placed, {len(matched)} of Wikipedia's {len(wiki)} matched by name")
    missing = [r["name"] for k, r in wiki.items() if k not in matched]
    if missing:
        print("  on Wikipedia's list but not placed (no position found): " + "; ".join(missing[:40]))
    return out


def power_layer(elements):
    """Overhead transmission lines as [[kind, points], ...] (kind 0 main, 1 minor) and towers as flat [x, y, ...]."""
    lines, towers = [], []
    for el in elements:
        tags = el.get("tags", {})
        if el.get("type") == "node" and tags.get("power") == "tower":
            x, y = proj(el["lat"], el["lon"])
            if 0 <= x <= WIDTH and 0 <= y <= HEIGHT:
                towers += [q(x), q(y)]
        elif el.get("type") == "way" and tags.get("power") in ("line", "minor_line"):
            line = element_line(el)
            if line is None:
                continue
            for part in lines_of(line.intersection(BOX)):      # every point is a tower or pole, so no simplifying
                pts = flat(part.coords)
                if len(pts) >= 4:
                    lines.append([0 if tags["power"] == "line" else 1, pts])
    print(f"  power: {len(lines)} lines, {len(towers)//2} towers")
    return {"lines": lines, "towers": towers}


def play_layer(elements):
    """Cricket grounds and piers as points, cliffs as lines."""
    cricket, piers, cliffs = [], [], []
    for el in elements:
        tags = el.get("tags", {})
        if el.get("type") == "node" and tags.get("sport") == "cricket":
            x, y = proj(el["lat"], el["lon"])
            if 0 <= x <= WIDTH and 0 <= y <= HEIGHT:
                cricket += [q(x), q(y)]
        elif el.get("type") == "way" and tags.get("natural") == "cliff":
            line = element_line(el)
            if line is not None and line.length > 40:
                cliffs.append(line)
        elif el.get("type") == "way" and tags.get("man_made") == "pier":
            pts = coords(el.get("geometry", []))
            if len(pts) >= 2:
                # the outer end of the pier: whichever end is further from the middle of its other points
                x, y = pts[-1] if len(pts) < 4 or pts[0] != pts[-1] else (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
                if 0 <= x <= WIDTH and 0 <= y <= HEIGHT:
                    piers += [q(x), q(y)]
    lines = []
    for l in cliffs:                                           # kept in their mapped direction: high ground is on the left
        for part in lines_of(l.intersection(BOX)):
            pts = flat(part.simplify(2.0).coords)
            if len(pts) >= 4:
                lines.append(pts)
    print(f"  play: {len(cricket)//2} cricket grounds, {len(piers)//2} piers, {len(lines)} cliff lines")
    return {"cricket": cricket, "piers": piers, "cliffs": lines}


def dogpark_layer(elements):
    out = []
    for el in elements:
        if el.get("type") != "node" or "lat" not in el:
            continue
        x, y = proj(el["lat"], el["lon"])
        if 0 <= x <= WIDTH and 0 <= y <= HEIGHT:
            out.append([q(x), q(y), int(el.get("tags", {}).get("radius", 30))])
    return out


def bin_layer():
    """Which suburb each 400 m square is in, with each suburb's bin day."""
    path = os.path.join(config.RAW_DIR, "bin_days.json")
    if not os.path.exists(path):
        return None
    import numpy as np
    import shapely
    days = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]
    cell = 400.0
    cols, rows = int(math.ceil(WIDTH / cell)), int(math.ceil(HEIGHT / cell))
    X, Y = np.meshgrid((np.arange(cols) + 0.5) * cell, (np.arange(rows) + 0.5) * cell)
    grid = np.full((rows, cols), -1, dtype=np.int16)
    suburbs = []
    for sub in json.load(open(path, encoding="utf-8")).get("suburbs", []):
        if str(sub.get("day", "")).upper() not in days:
            continue
        hit = np.zeros((rows, cols), dtype=bool)
        for ring in sub["rings"]:
            pts = [proj(lat, lon) for lon, lat in ring]
            if len(pts) >= 3:
                poly = Polygon(pts).buffer(0)
                if not poly.is_empty and poly.intersects(BOX):
                    hit |= shapely.contains_xy(poly, X, Y)
        if hit.any():
            grid[hit] = len(suburbs)
            suburbs.append([sub["name"], days.index(sub["day"].upper()), sub.get("yellow", ""), sub.get("green", "")])
    print(f"  bin days: {len(suburbs)} suburbs cover {100 * float((grid >= 0).mean()):.0f}% of the map")
    return {"cell": cell, "cols": cols, "rows": rows, "grid": grid.ravel().tolist(), "suburbs": suburbs}


def green_kind(tags):
    if tags.get("natural") == "wetland":
        return "wetland"
    if tags.get("natural") in ("wood", "scrub") or tags.get("landuse") == "forest" or tags.get("leisure") == "nature_reserve":
        return "bush"
    return "park"


def aero_layer(elements):
    runways, taxi, aprons, names = [], [], [], []
    for el in elements:
        tags = el.get("tags", {})
        kind = tags.get("aeroway")
        if kind in ("runway", "taxiway") and el["type"] == "way":
            line = element_line(el)
            if line is not None:
                (runways if kind == "runway" else taxi).append(line)
        elif kind == "apron":
            aprons.append(el)
        elif kind == "aerodrome" and tags.get("name"):
            c = centre_of(el)
            if c and BOX.contains(Point(c)):
                names.append([q(c[0]), q(c[1]), "airport", tags["name"]])
    return {"runways": merge_clip(runways, config.TOL_LINE), "taxiways": merge_clip(taxi, 3.0),
            "aprons": area_layer(aprons, 3.0, 400)}, names


def river_line(elements):
    lines = [l for l in (element_line(el) for el in elements
                         if el["type"] == "way" and el.get("tags", {}).get("waterway") == "river") if l is not None]
    return merge_clip(lines, 6.0)


def area_layer(elements, tol, min_area, skip=lambda tags: False, extra=()):
    geoms = list(extra)
    for el in elements:
        if skip(el.get("tags", {})):
            continue
        g = element_polygon(el)
        if g is not None and not g.is_empty:
            geoms.append(g)
    if not geoms:
        return []
    merged = unary_union(geoms).intersection(BOX).simplify(tol)
    out = []
    for p in polys_of(merged):
        if p.area < min_area:
            continue
        p = orient(p)
        rings = [flat(p.exterior.coords, closed=True)]
        rings += [flat(h.coords, closed=True) for h in p.interiors
                  if Polygon(h).area >= min_area]
        if len(rings[0]) >= 6:
            out.append([r for r in rings if len(r) >= 6])
    out.sort(key=lambda rings: -len(rings[0]))
    return out


def lines_of(geom):
    if geom.is_empty:
        return []
    if geom.geom_type == "LineString":
        return [geom]
    return [l for g in getattr(geom, "geoms", []) for l in lines_of(g)]


def merge_clip(lines, tol):
    """Join end-to-end lines, clip to the box, simplify. Returns flat lists."""
    if not lines:
        return []
    merged = linemerge(MultiLineString(lines)) if len(lines) > 1 else lines[0]
    out = []
    for l in lines_of(merged.intersection(BOX)):
        pts = flat(l.simplify(tol).coords)
        if len(pts) >= 4:
            out.append(pts)
    return out


ROAD_CLASS = {
    "motorway": 0, "trunk": 0, "motorway_link": 0, "trunk_link": 0,
    "primary": 1, "primary_link": 1,
    "secondary": 2, "tertiary": 2, "secondary_link": 2,
    "residential": 3, "unclassified": 3, "pedestrian": 3,
    "busway": 4, "bus_guideway": 4,
    "footway": 5, "cycleway": 5, "path": 5,
}


def flags_of(tags):
    f = 0
    if tags.get("bridge") not in (None, "no"):
        f |= 1
    if tags.get("tunnel") not in (None, "no"):
        f |= 2
    if tags.get("covered") not in (None, "no") or tags.get("tunnel") == "building_passage":
        f |= 4                                                 # under a roof or a building
    return f


def road_layer(elements):
    groups = {}
    for el in elements:
        tags = el.get("tags", {})
        cls = ROAD_CLASS.get(tags.get("highway"))
        line = element_line(el) if el["type"] == "way" else None
        if cls is None or line is None:
            continue
        groups.setdefault((cls, flags_of(tags)), []).append(line)
    out = []
    for (cls, fl), lines in sorted(groups.items()):
        out += [[cls, fl, pts] for pts in merge_clip(lines, config.TOL_LINE)]
    return out


def rail_layer(elements):
    groups = {}
    for el in elements:
        tags = el.get("tags", {})
        if el["type"] != "way" or tags.get("railway") not in ("rail", "light_rail"):
            continue
        if tags.get("service") in ("yard", "siding", "spur"):
            continue
        line = element_line(el)
        if line is not None:
            groups.setdefault(flags_of(tags), []).append(line)
    out = []
    for fl, lines in sorted(groups.items()):
        out += [[fl, pts] for pts in merge_clip(lines, config.TOL_LINE)]
    return out


def ferry_layer(elements):
    lines = [element_line(el) for el in elements
             if el["type"] == "way" and el.get("tags", {}).get("route") == "ferry"]
    return merge_clip([l for l in lines if l is not None], config.TOL_LINE)


NUM = re.compile(r"-?\d+(?:\.\d+)?")


def number(text):
    m = NUM.search(str(text or "").replace(",", "."))
    return float(m.group()) if m else None


def building_height(tags):
    h = number(tags.get("height"))
    if h and h > 0:
        return h, "height"
    lv = number(tags.get("building:levels"))
    if lv and lv > 0:
        return lv * config.LEVEL_HEIGHT, "levels"
    return config.DEFAULT_HEIGHTS.get(tags.get("building"), config.FALLBACK_HEIGHT), "guess"


def as_rect(poly):
    """Oriented rectangle with the same area as the footprint."""
    c = list(poly.minimum_rotated_rectangle.exterior.coords)
    e1 = (c[1][0] - c[0][0], c[1][1] - c[0][1])
    e2 = (c[2][0] - c[1][0], c[2][1] - c[1][1])
    w, d = math.hypot(*e1), math.hypot(*e2)
    if w < 0.5 or d < 0.5:
        return None
    k = math.sqrt(poly.area / (w * d))
    cx, cy = (c[0][0] + c[2][0]) / 2, (c[0][1] + c[2][1]) / 2
    angle = round(math.degrees(math.atan2(e1[1], e1[0]))) % 180
    return [q(cx), q(cy), max(1, q(w * k)), max(1, q(d * k)), angle]


def building_layer(elements, extra=()):
    """extra: footprints from a second source. Any that sit on a building already here are dropped."""
    items, how = [], {"height": 0, "levels": 0, "guess": 0}
    added = 0
    if extra:
        from shapely import STRtree, points as make_points
        known = []
        for el in elements:
            g = element_polygon(el)
            known += [p for p in polys_of(g) if p.area >= config.MIN_BUILDING_AREA]
        tree = STRtree(known) if known else None
        fresh, centres = [], []
        for el in extra:
            pts = coords(el.get("geometry", []))
            if len(pts) < 4:
                continue
            cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            if 0 <= cx <= WIDTH and 0 <= cy <= HEIGHT:
                fresh.append(el)
                centres.append((cx, cy))
        taken = set()
        if tree is not None and centres:
            taken = set(tree.query(make_points(centres), predicate="within")[0].tolist())
        extra = [el for i, el in enumerate(fresh) if i not in taken]
        added = len(extra)
        print(f"  extra buildings: {len(fresh)} in the box, {len(taken)} already mapped, {added} added")
    for el in list(elements) + list(extra):
        tags = el.get("tags", {})
        if tags.get("location") == "underground" or (number(tags.get("layer")) or 0) < 0:
            continue
        g = element_polygon(el)
        for p in polys_of(g):
            if p.area < config.MIN_BUILDING_AREA or not BOX.contains(p.centroid):
                continue
            h, source = building_height(tags)
            how[source] += 1
            items.append((p, max(2, round(h))))
    # Sort along a coarse grid so neighbours sit together (compresses better).
    items.sort(key=lambda it: (int(it[0].centroid.y // 250), it[0].centroid.x))
    rects, polys = [], []
    for p, h in items:
        if p.area < config.RECT_MAX_AREA and h < config.RECT_MAX_HEIGHT:
            r = as_rect(p)
            if r:
                rects += r + [h]
                continue
        ring = flat(orient(Polygon(p.exterior)).simplify(config.TOL_BUILDING)
                    .exterior.coords, closed=True)
        if len(ring) >= 6:
            polys.append([h, ring])
    out = {"rects": rects, "polys": polys, "extra": added}
    if len(rects) // 6 > getattr(config, "PACK_RECTS_OVER", 30000):
        # Too many to list as text: eight bytes each (x, y as 16-bit; width, depth, angle, height as 8-bit).
        buf = bytearray(len(rects) // 6 * 8)
        for i in range(0, len(rects), 6):
            x, y, w, d, a, h = rects[i:i + 6]
            struct.pack_into("<HHBBBB", buf, i // 6 * 8, min(65535, max(0, x)), min(65535, max(0, y)),
                             min(255, w), min(255, d), min(255, a), min(255, h))
        out = {"rects": [], "packed": base64.b64encode(bytes(buf)).decode(), "count": len(rects) // 6, "polys": polys, "extra": added}
    return out, how


def label_layer(rail, ferry, bridges):
    found = {}

    def add(kind, el):
        name = el.get("tags", {}).get("name")
        c = centre_of(el)
        if name and c and BOX.contains(LineString([c, c]).centroid):
            found.setdefault((kind, name), []).append(c)

    for el in rail:
        if el.get("tags", {}).get("railway") == "station":
            add("station", el)
    for el in ferry:
        if el.get("tags", {}).get("amenity") == "ferry_terminal":
            add("ferry", el)
    for el in bridges:
        add("bridge", el)
    out = []
    for (kind, name), pts in sorted(found.items()):
        out.append([q(sum(p[0] for p in pts) / len(pts)),
                    q(sum(p[1] for p in pts) / len(pts)), kind, name])
    return out


# ---------- main ----------

def main():
    print(f"Box {config.BBOX}: {WIDTH:.0f} m x {HEIGHT:.0f} m, unit {U} m")
    raw_water = load("water")
    water = area_layer(raw_water, config.TOL_WATER, config.MIN_WATER_AREA,
                       skip=lambda t: t.get("natural") == "coastline" or t.get("waterway") == "river"
                       or t.get("water") in ("pool", "fountain")
                       or t.get("tunnel") not in (None, "no"),
                       extra=sea_polygons(raw_water))
    river = river_line(raw_water)
    aero, aero_names = aero_layer(load("aero"))
    raw_green = load("green")
    green = area_layer(raw_green, config.TOL_GREEN, config.MIN_GREEN_AREA, skip=lambda t: green_kind(t) != "park")
    bush = area_layer(raw_green, config.TOL_GREEN, config.MIN_GREEN_AREA, skip=lambda t: green_kind(t) != "bush")
    wetland = area_layer(raw_green, config.TOL_GREEN, config.MIN_GREEN_AREA, skip=lambda t: green_kind(t) != "wetland")
    trees = tree_layer(load("trees"), load("council_trees"))
    signals = signal_layer(load("signals"))
    paths = path_layer(load("paths"))
    dogparks = dogpark_layer(load("dog_parks"))
    wiki_path = os.path.join(config.RAW_DIR, "wiki_art.json")
    wiki_rows = json.load(open(wiki_path, encoding="utf-8")).get("rows", []) if os.path.exists(wiki_path) else []
    art = art_layer(load("art"), load("council_art"), wiki_rows)
    play = play_layer(load("play"))
    power = power_layer(load("power"))
    her_path = os.path.join(config.RAW_DIR, "heritage.json")
    heritage = []
    for r in (json.load(open(her_path, encoding="utf-8")).get("rows", []) if os.path.exists(her_path) else []):
        x, y = proj(r["lat"], r["lon"])
        if 0 <= x <= WIDTH and 0 <= y <= HEIGHT:
            heritage.append([q(x), q(y), re.sub(r"\s*\(.*?\)\s*$", "", r["title"])[:70]])
    print(f"  heritage places: {len(heritage)}")
    bins = bin_layer()
    roads = road_layer(load("roads"))
    raw_rail, raw_ferry = load("rail"), load("ferry")
    rail = rail_layer(raw_rail)
    ferry = ferry_layer(raw_ferry)
    buildings, how = building_layer(load("buildings"), load("buildings_extra"))
    labels = label_layer(raw_rail, raw_ferry, load("bridges")) + aero_names

    n_rect, n_poly = buildings.get("count", len(buildings["rects"]) // 6), len(buildings["polys"])
    counts = {"water": len(water), "green": len(green), "roads": len(roads),
              "rail": len(rail), "ferry": len(ferry), "building_rects": n_rect,
              "building_polys": n_poly, "labels": len(labels), "runways": len(aero["runways"]),
              "river_lines": len(river), "bush": len(bush), "wetland": len(wetland), "mapped_trees": len(trees) // 3,
              "signals": len(signals) // 2, "foot_paths": sum(1 for p in paths if p[0] == 0),
              "cycle_paths": sum(1 for p in paths if p[0] == 1)}
    doc = {
        "meta": {
            "schema": 1, "name": "Tiny Brisbane",
            "bbox": list(config.BBOX), "inner": list(getattr(config, "INNER_BBOX", config.BBOX)), "unit": U,
            "size": [q(WIDTH), q(HEIGHT)],
            "generated": datetime.date.today().isoformat(),
            "counts": counts,
            "attribution": "Map data (c) OpenStreetMap contributors, ODbL",
        },
        "water": water, "green": green, "roads": roads, "rail": rail,
        "ferry": ferry, "buildings": buildings, "labels": labels, "aero": aero, "river": river,
        "bush": bush, "wetland": wetland, "trees": trees, "tree_types": TREE_TYPES, "signals": signals, "paths": paths, "dogparks": dogparks, "art": art, "heritage": heritage, "play": play, "power": power,
    }
    if bins:
        doc["bins"] = bins
    text = json.dumps(doc, separators=(",", ":"), ensure_ascii=False)
    os.makedirs(os.path.dirname(config.OUT_FILE), exist_ok=True)
    with open(config.OUT_FILE, "w", encoding="utf-8") as f:
        f.write(text)

    raw_bytes = len(text.encode("utf-8"))
    gz = len(gzip.compress(text.encode("utf-8"), 9))
    print("\nLayer counts")
    for k, v in counts.items():
        print(f"  {k:15} {v}")
    total = sum(how.values())
    if total:
        print(f"  building heights: {how['height']} tagged, {how['levels']} from "
              f"levels, {how['guess']} guessed ({100*how['guess']//total}% guessed)")
    for name in ("roads", "paths", "buildings", "green", "bush", "trees"):
        print(f"  size of {name}: {len(json.dumps(doc[name], separators=(',', ':')))/1e6:.2f} MB")
    print(f"\nWrote {config.OUT_FILE}: {raw_bytes/1e6:.2f} MB, {gz/1e6:.2f} MB gzipped "
          f"(budget {config.MAP_BUDGET_GZ/1e6:.2f} MB)")
    if gz > config.MAP_BUDGET_GZ:
        warn("over the size budget. Raise MIN_BUILDING_AREA or RECT_MAX_AREA, "
             "or shrink BBOX, in config.py.")
    if not water:
        warn("no water polygons. The river is missing; check data/raw/water.json.")
    if warnings:
        print(f"\n{len(warnings)} warning(s) above.")
    return 1 if (not water or gz > config.MAP_BUDGET_GZ) else 0


if __name__ == "__main__":
    sys.exit(main())
