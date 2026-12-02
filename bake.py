#!/usr/bin/env python3
"""Bake raw OpenStreetMap layers into one compact file for the Little Brisbane app.

Usage:  python3 bake.py
Reads   data/raw/*.json   (from fetch_osm.py)
Writes  data/tiny_brisbane.json

Output format (schema 1). All coordinates are integers in units of
meta.unit metres, measured east (x) and north (y) from the south-west corner
of the box. Point lists are flat: [x0, y0, x1, y1, ...].

  meta       box, unit, size, counts, attribution
  water      [polygon, ...]   polygon = [outer_ring, hole, ...], rings not closed
  green      same shape as water
  roads      [[class, flags, points, layer], ...]
               class: 0 motorway/trunk, 1 primary, 2 secondary/tertiary,
                      3 local street, 4 busway, 5 foot or cycle bridge
               flags: 1 = bridge, 2 = tunnel, 4 = covered (under a roof)
               layer: OpenStreetMap's layer tag (which of two crossing ways is on top), 0 if none
               Lines are cut at every junction, so lines that meet share an end point.
  rail       [[flags, points, layer], ...]      cut at junctions, like roads
  ferry      [points, ...]                      ferry route lines
  buildings  packed: base64 of 8 bytes per small building when there are many (see building_layer),
             otherwise
             rects: flat [cx, cy, width, depth, angle_deg, height_m] * n
             polys: [[height_m, ring], ...]     larger or taller buildings; pieces of a building add
                    bottom_m, wall colour, roof colour and windows (1 or 0) after the ring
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
             pitches: flat [sport, cx, cy, length_m, width_m, angle_deg, ...], sport 0 soccer, 1 tennis, 2 bowls;
             the angle is the long side's, anticlockwise from east. playgrounds, bbqs, pubs: flat [x, y, ...]
  golf       fairways, greens, tees, bunkers: areas like green; holes: [[par, points from tee to green], ...]; pins: flat [x, y, ...]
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


TREE_TYPES = ["tree", "eucalypt", "jacaranda", "poinciana", "fig", "palm", "pine", "mangrove", "flame tree", "frangipani"]
TREE_WORDS = [   # first match wins; matched against species, genus and common-name tags, lower case
    (1, ("eucalypt", "corymbia", "angophora", "lophostemon", "gum", "ironbark", "bloodwood", "stringybark", "brush box", "tallowwood", "melaleuca", "paperbark")),
    (2, ("jacaranda",)),
    (3, ("delonix", "poinciana")),
    (8, ("brachychiton acerifolius", "illawarra flame", "flame tree")),
    (9, ("plumeria", "frangipani")),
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


def water_mask(water, cell=10.0):
    """Where the water is, as a grid of bits (row 0 on the southern edge), so nothing gets planted or walked into it."""
    import numpy as np
    import shapely
    polys = []
    for rings in water:
        ring = [(rings[0][i] * U, rings[0][i + 1] * U) for i in range(0, len(rings[0]), 2)]
        holes = [[(r[i] * U, r[i + 1] * U) for i in range(0, len(r), 2)] for r in rings[1:]]
        if len(ring) >= 3:
            polys += polys_of(Polygon(ring, holes))
    cols, rows = int(math.ceil(WIDTH / cell)), int(math.ceil(HEIGHT / cell))
    if not polys:
        return {"cell": cell, "cols": cols, "rows": rows, "data": ""}
    area = unary_union(polys)
    shapely.prepare(area)
    X, Y = np.meshgrid((np.arange(cols) + 0.5) * cell, (np.arange(rows) + 0.5) * cell)
    wet = shapely.contains_xy(area, X, Y)
    print(f"  water mask: {cols} x {rows} cells of {cell:.0f} m, {wet.mean()*100:.1f}% water")
    return {"cell": cell, "cols": cols, "rows": rows, "data": base64.b64encode(np.packbits(wet.ravel()).tobytes()).decode()}


SPORT_CODES = {"soccer": 0, "tennis": 1, "bowls": 2}
SPORT_SIZES = {0: (40, 140), 1: (15, 120), 2: (20, 90)}      # a believable long side, in metres


def pitch_rect(el):
    """[sport, cx, cy, length, width, angle] of a mapped pitch, from its smallest enclosing rectangle, or None."""
    sport = next((SPORT_CODES[s] for s in (el.get("tags", {}).get("sport") or "").split(";") if s in SPORT_CODES), None)
    pts = coords(el.get("geometry", []))
    if sport is None or len(pts) < 4:
        return None
    poly = Polygon(pts)
    if not poly.is_valid:
        poly = make_valid(poly)
    if poly.is_empty or poly.area < 100:
        return None
    rect = list(poly.minimum_rotated_rectangle.exterior.coords)[:4]
    sides = [(rect[i], rect[(i + 1) % 4]) for i in range(2)]
    lens = [math.dist(a, b) for a, b in sides]
    long_i = 0 if lens[0] >= lens[1] else 1
    (ax, ay), (bx, by) = sides[long_i]
    length, width = lens[long_i], lens[1 - long_i]
    lo, hi = SPORT_SIZES[sport]
    if not lo <= length <= hi or width < 8:
        return None
    angle = math.degrees(math.atan2(by - ay, bx - ax)) % 180
    c = poly.minimum_rotated_rectangle.centroid
    if not (0 <= c.x <= WIDTH and 0 <= c.y <= HEIGHT):
        return None
    return [sport, q(c.x), q(c.y), round(length), round(width), round(angle)]


def play_layer(elements):
    """Cricket grounds, piers, playgrounds and barbecues as points, cliffs as lines, club pitches as rectangles."""
    cricket, piers, cliffs, pier_lines, pier_areas = [], [], [], [], []
    pitches, playgrounds, bbqs, pubs, seen = [], [], [], [], set()
    for el in elements:
        tags = el.get("tags", {})
        if el.get("type") == "way" and tags.get("leisure") == "pitch":
            r = pitch_rect(el)
            if r and (r[0], r[1] // 20, r[2] // 20) not in seen:  # one pitch mapped twice is drawn once
                seen.add((r[0], r[1] // 20, r[2] // 20))
                pitches += r
            continue
        if el.get("type") == "node" and tags.get("amenity") == "pub":
            x, y = proj(el["lat"], el["lon"])
            if 0 <= x <= WIDTH and 0 <= y <= HEIGHT and ("pub", round(x / 50), round(y / 50)) not in seen:
                seen.add(("pub", round(x / 50), round(y / 50)))  # a pub mapped as a point and as its building is one pub
                pubs.extend([q(x), q(y)])
            continue
        if el.get("type") == "node" and (tags.get("leisure") == "playground" or tags.get("amenity") == "bbq"):
            x, y = proj(el["lat"], el["lon"])
            if 0 <= x <= WIDTH and 0 <= y <= HEIGHT:
                (playgrounds if tags.get("leisure") == "playground" else bbqs).extend([q(x), q(y)])
            continue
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
                    if len(pts) >= 4 and pts[0] == pts[-1]:    # the deck itself, so anglers have something to stand on
                        ring = flat(pts, closed=True)
                        if len(ring) >= 6:
                            pier_areas.append([ring])
                    else:
                        pier_lines.append(flat(pts))
    lines = []
    for l in cliffs:                                           # kept in their mapped direction: high ground is on the left
        for part in lines_of(l.intersection(BOX)):
            pts = flat(part.simplify(2.0).coords)
            if len(pts) >= 4:
                lines.append(pts)
    print(f"  play: {len(cricket)//2} cricket grounds, {len(piers)//2} piers, {len(lines)} cliff lines, "
          f"{len(pitches)//6} club pitches, {len(playgrounds)//2} playgrounds, {len(bbqs)//2} barbecues, {len(pubs)//2} pubs")
    return {"cricket": cricket, "piers": piers, "cliffs": lines, "pier_lines": pier_lines, "pier_areas": pier_areas,
            "pitches": pitches, "playgrounds": playgrounds, "bbqs": bbqs, "pubs": pubs}


def golf_layer(elements):
    """Golf courses: fairways, greens, tees and bunkers as areas, each hole's line from tee to green, and the pins."""
    def kind(name, tol, min_area):
        return area_layer([el for el in elements if el.get("type") == "way"], tol, min_area,
                          skip=lambda t: t.get("golf") != name)
    out = {"fairways": kind("fairway", 1.5, 200), "greens": kind("green", 0.8, 60),
           "tees": kind("tee", 0.8, 15), "bunkers": kind("bunker", 0.8, 10), "holes": [], "pins": []}
    for el in elements:
        tags = el.get("tags", {})
        if el.get("type") == "way" and tags.get("golf") == "hole":
            line = element_line(el)                              # mapped from the tee to the green
            if line is None or line.length < 40:
                continue
            clipped = line.intersection(BOX)
            if clipped.geom_type != "LineString" or clipped.length < 0.9 * line.length:
                continue                                         # off the edge of the board
            pts = flat(clipped.simplify(1.0).coords)
            try:
                par = int(str(tags.get("par", "")).strip()[:1])
            except ValueError:
                par = 0
            if par not in (3, 4, 5):
                par = 3 if line.length < 230 else 4 if line.length < 430 else 5
            if len(pts) >= 4:
                out["holes"].append([par, pts])
        elif el.get("type") == "node" and tags.get("golf") == "pin":
            x, y = proj(el["lat"], el["lon"])
            if 0 <= x <= WIDTH and 0 <= y <= HEIGHT:
                out["pins"] += [q(x), q(y)]
    print(f"  golf: {len(out['holes'])} holes, {len(out['greens'])} greens, {len(out['fairways'])} fairways, "
          f"{len(out['tees'])} tees, {len(out['bunkers'])} bunkers, {len(out['pins']) // 2} pins")
    return out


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


def node_key(p):
    return (round(p[0], 2), round(p[1], 2))


def junctions_of(lines):
    """Points where three or more line ends meet, or where a line passes through another's end or
    middle: the network's junctions. Lines are cut there, so every junction is an end of each line at
    it, and the app can tell which lines meet (for traffic) and which only cross (for bridges)."""
    degree = {}
    for line in lines:
        cs = list(line.coords)
        for i, p in enumerate(cs):
            k = node_key(p)
            degree[k] = degree.get(k, 0) + (1 if i in (0, len(cs) - 1) else 2)
    return {k for k, d in degree.items() if d >= 3}


def split_at(line, cuts):
    """Cut a line at each of its inner points that is a junction."""
    cs, out, start = list(line.coords), [], 0
    for i in range(1, len(cs) - 1):
        if node_key(cs[i]) in cuts:
            out.append(LineString(cs[start:i + 1]))
            start = i
    out.append(LineString(cs[start:]))
    return out


def merge_clip(lines, tol, cuts=None):
    """Join end-to-end lines, cut them at junctions (if given), clip to the box, simplify.
    Returns flat lists."""
    if not lines:
        return []
    merged = linemerge(MultiLineString(lines)) if len(lines) > 1 else lines[0]
    if cuts:
        merged = MultiLineString([p for l in lines_of(merged) for p in split_at(l, cuts)])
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


def layer_of(tags):
    """OpenStreetMap's layer tag: which of two crossing ways is on top. 0 when missing or odd."""
    try:
        return max(-5, min(5, int(round(float(str(tags.get("layer", "0")).split(";")[0])))))
    except ValueError:
        return 0


def road_layer(elements):
    groups, every = {}, []
    for el in elements:
        tags = el.get("tags", {})
        cls = ROAD_CLASS.get(tags.get("highway"))
        line = element_line(el) if el["type"] == "way" else None
        if cls is None or line is None:
            continue
        groups.setdefault((cls, flags_of(tags), layer_of(tags)), []).append(line)
        every.append(line)
    cuts = junctions_of(every)
    out = []
    for (cls, fl, layer), lines in sorted(groups.items()):
        out += [[cls, fl, pts, layer] for pts in merge_clip(lines, config.TOL_LINE, cuts)]
    return out


def rail_layer(elements):
    groups, every = {}, []
    for el in elements:
        tags = el.get("tags", {})
        if el["type"] != "way" or tags.get("railway") not in ("rail", "light_rail"):
            continue
        if tags.get("service") in ("yard", "siding", "spur"):
            continue
        line = element_line(el)
        if line is not None:
            groups.setdefault((flags_of(tags), layer_of(tags)), []).append(line)
            every.append(line)
    cuts = junctions_of(every)
    out = []
    for (fl, layer), lines in sorted(groups.items()):
        out += [[fl, pts, layer] for pts in merge_clip(lines, config.TOL_LINE, cuts)]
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
    fix = config.HEIGHT_FIXES.get(tags.get("name"))
    if fix:
        return fix, "height"
    h = number(tags.get("height"))
    if h and h > 0:
        return h, "height"
    lv = number(tags.get("building:levels"))
    if lv and lv > 0:
        return lv * config.LEVEL_HEIGHT, "levels"
    return config.DEFAULT_HEIGHTS.get(tags.get("building"), config.FALLBACK_HEIGHT), "guess"


# What a building is for, as a number the app draws by: 0 not known, 1 house, 2 flats, 3 shop or office,
# 4 warehouse or works, 5 church, 6 school, hall or hospital, 7 shed or garage.
USE = {}
for code, names in ((1, "house detached semidetached_house semi bungalow terrace hut cabin static_caravan"),
                    (2, "apartments dormitory hotel"),
                    (3, "retail commercial shop office supermarket kiosk mall"),
                    (4, "industrial warehouse factory manufacture hangar service agricultural barn farm_auxiliary storage_tank"),
                    (5, "church cathedral chapel mosque temple synagogue religious shrine monastery"),
                    (6, "school university college kindergarten education civic public government hospital medical "
                        "train_station transportation fire_station sports_hall"),
                    (7, "garage garages shed carport roof outbuilding greenhouse boathouse")):
    for n in names.split():
        USE[n] = code


def use_class(tags, area, h):
    b = str(tags.get("building", "yes")).lower()
    if b in USE:
        return USE[b]
    if tags.get("amenity") == "place_of_worship":
        return 5
    if tags.get("shop") or tags.get("office"):
        return 3
    if b == "residential":
        return 1 if area < 380 else 2
    if area < 40 and h < 4.5:                                  # untagged: guess from size
        return 7
    if area < 380 and h < 10:
        return 1
    if area > 1500 and h < 16:
        return 4
    return 0


def boxes(poly):
    """A small footprint as one to three oriented rectangles [cx, cy, w, d, angle]: a main block and its wings,
    so an L- or T-shaped house keeps its shape. Cuts are tried along the footprint's own corners."""
    from shapely import affinity, clip_by_rect
    pts = list(poly.exterior.coords)
    walls = [(math.degrees(math.atan2(y1 - y0, x1 - x0)) % 90, math.hypot(x1 - x0, y1 - y0)) for (x0, y0), (x1, y1) in zip(pts, pts[1:])]
    near = lambda a, b: min(abs(a - b), 90 - abs(a - b)) < 3
    ang = max((a for a, _ in walls), key=lambda a: sum(n for b, n in walls if near(a, b)))   # the way most of the wall runs
    o = poly.centroid
    local = affinity.rotate(poly, -ang, origin=o)               # now its sides run along the axes
    def fit(g):
        x0, y0, x1, y1 = g.bounds
        return (x1 - x0) * (y1 - y0)
    whole = fit(local)
    parts = [local]
    if poly.area >= 60 and poly.area / whole < 0.86:
        for _ in range(2):                                      # up to two cuts: three pieces
            worst = max(parts, key=lambda g: fit(g) - g.area)
            if fit(worst) - worst.area < 0.1 * worst.area:
                break
            x0, y0, x1, y1 = worst.bounds
            best, best_err = None, fit(worst) - worst.area
            xs = sorted({round(x, 1) for x, _ in worst.exterior.coords if x0 + 2 < x < x1 - 2})
            ys = sorted({round(y, 1) for _, y in worst.exterior.coords if y0 + 2 < y < y1 - 2})
            for cut in [("x", v) for v in xs] + [("y", v) for v in ys]:
                a, b = (clip_by_rect(worst, x0, y0, cut[1], y1), clip_by_rect(worst, cut[1], y0, x1, y1)) if cut[0] == "x" else \
                       (clip_by_rect(worst, x0, y0, x1, cut[1]), clip_by_rect(worst, x0, cut[1], x1, y1))
                if a.geom_type != "Polygon" or b.geom_type != "Polygon" or a.area < 12 or b.area < 12:
                    continue                                    # only clean cuts: one piece each side
                err = fit(a) - a.area + fit(b) - b.area
                if err < best_err * 0.6:
                    best, best_err = (a, b), err
            if best is None:
                break
            parts.remove(worst); parts += list(best)
    if len(parts) == 1:
        return None                                             # one block: as_rect does it, keeping the area
    out, ca, sa = [], math.cos(math.radians(ang)), math.sin(math.radians(ang))
    for g in sorted(parts, key=lambda g: -g.area):               # the biggest piece first: it is the house proper
        x0, y0, x1, y1 = g.bounds
        lx, ly = (x0 + x1) / 2 - o.x, (y0 + y1) / 2 - o.y
        cx, cy = o.x + lx * ca - ly * sa, o.y + lx * sa + ly * ca
        out.append([q(cx), q(cy), max(1, q(x1 - x0)), max(1, q(y1 - y0)), round(ang) % 180])
    return out


def character_codes(items):
    """For each building, the City Plan character overlay it stands in: 0 none, 1 a character-house area,
    2 a pre-1911 site, 3 a commercial character building."""
    from shapely import STRtree, points as make_points
    shapes, codes = [], []
    for el in load("character"):
        ring = [proj(lat, lon) for lon, lat in el.get("ring", [])]
        if len(ring) >= 4:
            g = make_valid(Polygon(ring))
            if not g.is_empty:
                shapes.append(g); codes.append(int(el.get("kind", 1)))
    out = [0] * len(items)
    if not shapes or not items:
        return out
    tree = STRtree(shapes)
    pts = make_points([(it[0].centroid.x, it[0].centroid.y) for it in items])
    which, hit = tree.query(pts, predicate="within")
    for i, j in zip(which.tolist(), hit.tolist()):
        out[i] = max(out[i], codes[j])
    print(f"  character: {sum(1 for c in out if c == 1)} in character-house areas, {sum(1 for c in out if c == 2)} pre-1911, "
          f"{sum(1 for c in out if c == 3)} commercial character buildings")
    return out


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


CSS_COLOURS = {"white": "#ffffff", "grey": "#9a9a9a", "gray": "#9a9a9a", "lightgrey": "#d0d0d0", "lightgray": "#d0d0d0",
               "darkgrey": "#606060", "darkgray": "#606060", "black": "#333333", "brown": "#8b5a3c", "red": "#c0392b",
               "beige": "#e8dcc0", "cream": "#f3ead3", "yellow": "#e9c84a", "orange": "#e08a3c", "blue": "#4a7fc0",
               "green": "#5a9a62", "silver": "#c4c9cf", "tan": "#d2b48c", "maroon": "#7a2e2e", "pink": "#e6a5b5"}


def soft(text):
    """A tagged colour, washed toward cream so it sits with the pastel palette. '' when unreadable."""
    t = str(text or "").strip().lower()
    t = CSS_COLOURS.get(t, t)
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", t)
    if not m:
        return ""
    h = m.group(1)
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    rgb = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(c * 0.62 + w * 0.38):02x}" for c, w in zip(rgb, (246, 240, 228)))


def inset(poly, d):
    """The footprint shrunk by d metres (or grown, for negative d): its largest piece, or None."""
    pieces = polys_of(poly.buffer(-d, join_style=2))
    return max(pieces, key=lambda g: g.area) if pieces else None


def short_side(poly):
    c = list(poly.minimum_rotated_rectangle.exterior.coords)
    return min(math.hypot(c[1][0] - c[0][0], c[1][1] - c[0][1]), math.hypot(c[2][0] - c[1][0], c[2][1] - c[1][1]))


def along(poly, frac):
    """The part of a footprint within the first `frac` of its length, measured along its longer side."""
    c = list(poly.minimum_rotated_rectangle.exterior.coords)
    e1, e2 = (c[1][0] - c[0][0], c[1][1] - c[0][1]), (c[2][0] - c[1][0], c[2][1] - c[1][1])
    if math.hypot(*e1) < math.hypot(*e2):
        c = c[1:] + c[1:2]
        e1, e2 = e2, (c[2][0] - c[1][0], c[2][1] - c[1][1])
    a, bb = c[0], (c[0][0] + e1[0] * frac, c[0][1] + e1[1] * frac)
    strip = Polygon([a, bb, (bb[0] + e2[0], bb[1] + e2[1]), (a[0] + e2[0], a[1] + e2[1])]).buffer(0.5)
    pieces = polys_of(poly.intersection(strip))
    return max(pieces, key=lambda g: g.area) if pieces else None


def bowl(p, add, seats="#cfd6dc"):
    """A stadium: rings of seating rising toward the outside, a canopy over the top tiers and a green field."""
    w, c = short_side(p) * 0.085, p.centroid
    rings = [inset(p, w * i) for i in range(4)]
    if any(r is None for r in rings):
        return False
    wedges = []
    for i in range(28):
        a0, a1 = 2 * math.pi * i / 28, 2 * math.pi * (i + 1) / 28
        wedges.append(Polygon([(c.x, c.y), (c.x + 900 * math.cos(a0), c.y + 900 * math.sin(a0)), (c.x + 900 * math.cos(a1), c.y + 900 * math.sin(a1))]))
    for i, top in enumerate((34, 23, 12)):                     # a ring has a hole, so it is built as wedges
        ring = rings[i].difference(rings[i + 1])
        for wdg in wedges:
            for piece in polys_of(ring.intersection(wdg)):
                add(piece, 0, top, "#e9e6df" if i == 0 else seats, seats, 1 if i == 0 else 0)
    roof = rings[0].buffer(4).difference(rings[2])
    for wdg in wedges:
        for piece in polys_of(roof.intersection(wdg)):
            add(piece, 39, 40.6, "#f4f6f7", "#fbfbf9", 0)
    add(rings[3], 0, 1.2, "#86c66f", "#86c66f", 0)
    return True


# Landmark buildings get a hand-written recipe: a few stacked or overhanging pieces that give the
# real building's character from its mapped footprint. Stylised, not surveyed.
def hero_parts(name, p, h, tagged):
    P = []
    add = lambda geom, lo, hi, wall="", roof="", win=1: P.append((geom, lo, hi, wall, roof, win)) if geom is not None and not geom.is_empty else None
    n = name.lower()
    if re.search(r"gallery of modern art|\bgoma\b", n):        # a white pavilion under one vast, thin, overhanging roof
        top = h if tagged else 24
        add(p, 0, top, "#f6f4ef", "#eeeae2", 1)
        add(inset(p, -1.2), 6, top - 5, "#dcc09a", "", 0)                                         # timber-battened screens
        add(inset(p, -13), top, top + 1.8, "#55585e", "#f3f1ea", 0)
    elif re.search(r"queensland performing arts|\bqpac\b", n):  # tiers of sandy concrete stepping up to the fly towers
        add(p, 0, 9, "#e2d6c0", "#d6cab4", 1)
        add(inset(p, 7), 9, 17, "#dccfb9", "#d0c4ae", 0)
        add(inset(p, 15), 17, 25, "#d6c9b3", "#cabea8", 0)
        add(inset(p, 27), 25, 37, "#cfc2ac", "#c4b8a2", 0)
        add(inset(p, -3), 8.2, 9.4, "#cdbfa8", "#d6cab4", 0)                                      # the long horizontal eaves
    elif re.search(r"queensland art gallery", n):
        add(p, 0, 8, "#e6ddcd", "#dad1c1", 0)
        add(inset(p, 6), 8, 14, "#e0d7c7", "#d4cbbb", 1)
        add(inset(p, -4), 13.4, 14.6, "#cfc6b6", "#dad1c1", 0)
    elif re.search(r"queensland museum", n):
        add(p, 0, 12, "#e0d6c4", "#d4cab8", 1)
        add(inset(p, 8), 12, 20, "#dacfbd", "#cec3b1", 0)
        add(inset(p, 16), 20, 27, "#d4c9b7", "#c8bdab", 0)
    elif re.search(r"state library of queensland", n):         # a white box with a larger box floating over it
        add(p, 0, 14, "#f4f2ed", "#e9e6df", 1)
        add(inset(p, -5), 13, 23, "#ebe7df", "#e0dcd3", 1)
        add(inset(p, -8), 23, 24.4, "#5a5d63", "#eeeae2", 0)
    elif re.search(r"suncorp stadium|lang park", n) and p.area > 8000:
        bowl(p, add, "#e7b04a")                                # gold seats
    elif re.search(r"gabba|brisbane cricket ground", n) and p.area > 8000:
        bowl(p, add, "#d6dbe0")
    elif re.search(r"treasury", n) and "hotel" not in n and p.area > 1500:   # sandstone, with string courses and corner pavilions
        add(p, 0, 22, "#ead3a4", "#9aa3ad", 1)
        add(inset(p, -0.9), 7, 8, "#f1e3c2", "#f1e3c2", 0)
        add(inset(p, -1.1), 21, 22.6, "#f1e3c2", "#9aa3ad", 0)
        for x, y in list(p.minimum_rotated_rectangle.exterior.coords)[:4]:
            add(box(x - 7, y - 7, x + 7, y + 7).intersection(p.buffer(1)), 0, 27, "#efdcb4", "#8f9aa3", 1)
    elif re.search(r"customs house", n) and p.area > 500:      # sandstone, with a copper dome
        add(p, 0, 16, "#ead3a4", "#9aa3ad", 1)
        c, r = p.centroid, short_side(p) * 0.3
        drum = Point(c.x, c.y).buffer(r, 8)
        add(drum, 15, 22, "#efdcb4", "#9fc9b8", 1)
        for d, lo, hi in ((r * 0.2, 22, 25), (r * 0.45, 25, 27.5), (r * 0.7, 27.5, 29.5)):
            add(inset(drum, d), lo, hi, "#9fc9b8", "#8fbcaa", 0)
    elif re.search(r"^(the )?brisbane powerhouse$", n) and p.area > 1200:        # a brick power station: tall walls, a long roof lantern, two stacks
        top = h if tagged else 26
        add(p, 0, top, "#d39a7c", "#b9bdc3", 1)
        add(inset(p, short_side(p) * 0.3), top - 0.5, top + 4.5, "#c98f73", "#aeb3b9", 1)
        c = p.centroid
        for dx in (-9, 9):
            add(Point(c.x + dx, c.y).buffer(2.2, 6), top, top + 22, "#c58a6e", "#8f8a86", 0)
    elif re.search(r"skytower", n):                            # the tallest: a slender shaft with a stepped crown
        top = h if tagged else 270
        add(p, 0, 20, "", "", 1); add(inset(p, 2), 18.5, top - 20, "#bcd7ee", "#eaf0f3", 1)
        add(inset(p, 5), top - 21.5, top - 8, "#cfe2f2", "#eaf0f3", 1); add(inset(p, 9), top - 9.5, top, "#dcebf6", "#f4f6f7", 0)
    elif re.search(r"^(1|one) william st", n):                 # a curved glass slab with a long sloping top
        top = max(h, 259)                                      # 259.8 m; the mapped figure is lower
        add(p, 0, top - 45, "#a9c8dd", "#e4ecf0", 1)
        for i, frac in enumerate((0.8, 0.6, 0.4, 0.2)):
            add(along(p, frac), top - 46.5 + i * 11.5, top - 45 + (i + 1) * 11.25, "#b7d2e4", "#eef3f5", 1)
    elif re.search(r"riparian plaza", n):                      # a tower with a tall communications spire
        top = h if tagged else 200
        add(p, 0, 16, "", "", 1); add(inset(p, 2.5), 14.5, top, "#c2d9cf", "#eef2ee", 1)
        c = p.centroid
        add(box(c.x - 1.6, c.y - 1.6, c.x + 1.6, c.y + 1.6), top - 1, top + 50, "#dfe3e6", "#dfe3e6", 0)
    elif re.search(r"^infinity( tower)?$", n) and h >= 150:
        top = h if tagged else 249
        add(p, 0, top - 24, "#c9d8e6", "#eef2f5", 1)
        add(along(p, 0.66), top - 25.5, top - 12, "#d4e1ec", "#eef2f5", 1); add(along(p, 0.33), top - 13.5, top, "#dee8f0", "#f4f6f7", 1)
    elif re.search(r"aurora|soleil|central plaza|meriton|riverside centre|waterfront place|santos place|180 brisbane|480 queen", n) and h >= 60:
        top = h                                                # other well-known towers: a podium and a three-step crown
        add(p, 0, 15, "", "", 1); add(inset(p, 2.5), 13.5, top - 18, "", "", 1)
        add(inset(p, 5), top - 19.5, top - 9, "", "", 1); add(inset(p, 8), top - 10.5, top, "", "", 0)
    elif re.search(r"^(brisbane )?city hall$", n):             # sandstone block and the clock tower with its copper dome
        add(p, 0, 26, "#ead3a4", "#b9c2c9", 1)
        c = p.centroid
        tower = box(c.x - 7, c.y - 7, c.x + 7, c.y + 7)
        add(tower, 25, 64, "#ead3a4", "#e2c793", 1)
        add(inset(tower, 1.5), 64, 76, "#efdcb4", "#e2c793", 0)
        for i, (d, lo, hi) in enumerate(((2.5, 76, 81), (4, 81, 85), (5.5, 85, 88), (6.6, 88, 92))):
            add(inset(tower, d), lo, hi, "#9fc9b8", "#8fbcaa", 0)
    return P


def building_layer(elements, extra=()):
    """extra: footprints from a second source. Any that sit on a building already here are dropped."""
    from shapely import STRtree, points as make_points
    items, how = [], {"height": 0, "levels": 0, "guess": 0}
    added = 0
    is_part = lambda el: "building:part" in el.get("tags", {}) and "building" not in el.get("tags", {})
    mapped = [el for el in elements if is_part(el)]
    elements = [el for el in elements if not is_part(el)]
    if extra:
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

    # Pieces: (shape, bottom, top, wall colour, roof colour, windows). Bottoms above 0 float, for overhangs.
    pieces = []
    for el in mapped:                                          # pieces mapped in OpenStreetMap ("simple 3D buildings")
        tags = el.get("tags", {})
        top = number(tags.get("height")) or (number(tags.get("building:levels")) or 0) * config.LEVEL_HEIGHT
        low = number(tags.get("min_height")) or (number(tags.get("building:min_level")) or 0) * config.LEVEL_HEIGHT
        if not top or top <= low:
            continue
        wall, roof = soft(tags.get("building:colour")), soft(tags.get("roof:colour"))
        for p in polys_of(element_polygon(el)):
            if p.area < 8 or not BOX.contains(p.centroid):
                continue
            rise = number(tags.get("roof:height")) or 0
            shape = tags.get("roof:shape", "flat")
            if shape in ("pyramidal", "dome", "onion", "cone", "hipped", "round", "gabled") and (rise or shape != "flat"):
                rise = min(rise or min(8.0, short_side(p) * 0.3), max(1.0, top - low - 1))
                body, half = top - rise, short_side(p) / 2
                pieces.append((p, low, body, wall, roof, 1))
                for i in range(3):                             # the roof, as three shrinking steps
                    pieces.append((inset(p, half * (i + 0.6) / 3.6), body + rise * i / 3, body + rise * (i + 1) / 3, roof or wall, roof, 0))
            else:
                pieces.append((p, low, top, wall, roof, 1))
    arena = re.compile(r"suncorp stadium|lang park|gabba|brisbane cricket ground")
    zones = []
    for el in elements:
        t = el.get("tags", {})
        if t.get("name") and arena.search(t["name"].lower()):
            zones += [z for z in polys_of(element_polygon(el)) if z.area > 8000]
    if zones:                                                  # keep only the outermost outline of each ground
        zones = [z for z in zones if not any(o is not z and o.area > z.area and z.centroid.within(o) for o in zones)]
        pieces = [pc for pc in pieces if pc[0] is None or not any(pc[0].centroid.within(z) for z in zones)]
    matched, bowls = [], set()
    mapped_shapes = [g for g, lo, *_ in pieces if g is not None]
    part_tree = STRtree(mapped_shapes) if mapped_shapes else None
    covered = heroes = stepped = 0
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
            h = max(2, round(h))
            zone = next((i for i, z in enumerate(zones) if p.centroid.within(z)), None)
            if zone is not None:                               # inside a stadium: one bowl per ground, and nothing else
                if zone in bowls or not (tags.get("name") and arena.search(tags["name"].lower())) or p.area < 8000:
                    continue
                bowls.add(zone)
            special = hero_parts(str(tags.get("name") or ""), p, h, source != "guess") if tags.get("name") and p.area > 500 else []
            if special:
                pieces += special
                heroes += 1
                matched.append(f"{tags['name']} ({h} m{'' if source != 'guess' else ', height guessed'})")
                continue
            if part_tree is not None and p.area > 60:          # its mapped pieces replace the plain outline
                inside = sum(mapped_shapes[i].intersection(p).area for i in part_tree.query(p))
                if inside > 0.5 * p.area:
                    covered += 1
                    continue
            narrow = short_side(p) if (h >= 20 and p.area >= 350) else 0
            if h >= 45 and p.area >= 500 and narrow > 18:      # a tower: podium, shaft, crown and a plant room
                pod = min(16, round(h * 0.18))
                shaft, crown = inset(p, max(2.5, narrow * 0.07)), inset(p, max(4.5, narrow * 0.14))
                if shaft is not None and crown is not None and shaft.area > 0.45 * p.area:
                    pieces += [(p, 0, pod, "", "", 1), (shaft, pod - 1.5, h - 6, "", "", 1), (crown, h - 7.5, h, "", "", 1),
                               (inset(p, narrow * 0.3), h - 0.5, h + 4, "#c5c9ce", "#b9bdc3", 0)]
                    stepped += 1
                    continue
            if narrow > 14:                                    # a mid-rise: a lift overrun or plant room on the roof
                pieces.append((inset(p, narrow * 0.34), h - 0.5, h + 3.2, "#cdd0d4", "#c1c5ca", 0))
            items.append((p, h, use_class(tags, p.area, h)))
    print(f"  building pieces: {len(mapped)} mapped in OpenStreetMap, replacing {covered} outlines; {heroes} landmark recipes; {stepped} towers given setbacks")
    print("  landmark recipes used for: " + "; ".join(matched))
    tall = sorted(((building_height(el.get("tags", {}))[0], el["tags"]["name"]) for el in elements if el.get("tags", {}).get("name")), reverse=True)[:45]
    print("  tallest named buildings: " + "; ".join(f"{n} {round(hh)}" for hh, n in tall))
    wanted = re.compile(r"stadium|gabba|cricket ground|treasury|powerhouse|customs|william st|skytower|riparian|star brisbane|queen.s wharf")
    print("  names worth knowing: " + "; ".join(sorted({el["tags"]["name"] for el in elements if el.get("tags", {}).get("name") and wanted.search(el["tags"]["name"].lower())})[:40]))
    # Sort along a coarse grid so neighbours sit together (compresses better).
    items.sort(key=lambda it: (int(it[0].centroid.y // 250), it[0].centroid.x))
    rects, polys, kinds = [], [], []
    chars, split = character_codes(items), 0
    for (p, h, use), ch in zip(items, chars):
        if p.area < config.RECT_MAX_AREA and h < config.RECT_MAX_HEIGHT:
            # kinds: use (bits 0-2), character (bits 3-4), and bit 7 set on a wing of the building before it
            try:
                parts = boxes(p) if use in (0, 1, 3, 5) and p.geom_type == "Polygon" else None
            except Exception:                                  # noqa: BLE001  an odd outline: keep it as one block
                parts = None
            if parts:
                split += 1
                for n, r in enumerate(parts):
                    rects += r + [h]; kinds.append(use | ch << 3 | (128 if n else 0))
                continue
            r = as_rect(p)
            if r:
                rects += r + [h]; kinds.append(use | ch << 3)
                continue
        ring = flat(orient(Polygon(p.exterior)).simplify(config.TOL_BUILDING)
                    .exterior.coords, closed=True)
        if len(ring) >= 6:
            polys.append([h, ring])
    for geom, low, top, wall, roof, win in pieces:             # [top, outline, bottom, wall colour, roof colour, windows]
        if geom is None or geom.is_empty or top - low < 0.5:
            continue
        for p in polys_of(geom):
            if p.area < 8:
                continue
            ring = flat(orient(Polygon(p.exterior)).simplify(config.TOL_BUILDING).exterior.coords, closed=True)
            if len(ring) >= 6:
                polys.append([round(top, 1), ring, round(max(0, low), 1), wall, roof, win])
    print(f"  {split} footprints drawn as a main block and wings; uses: " +
          ", ".join(f"{n} {sum(1 for k in kinds if k & 7 == c)}" for c, n in enumerate("unknown house flats shop works church school shed".split())))
    out = {"rects": rects, "kinds": kinds, "polys": polys, "extra": added}
    if len(rects) // 6 > getattr(config, "PACK_RECTS_OVER", 30000):
        # Too many to list as text: eight bytes each (x, y as 16-bit; width, depth, angle, height as 8-bit).
        buf = bytearray(len(rects) // 6 * 8)
        for i in range(0, len(rects), 6):
            x, y, w, d, a, h = rects[i:i + 6]
            struct.pack_into("<HHBBBB", buf, i // 6 * 8, min(65535, max(0, x)), min(65535, max(0, y)),
                             min(255, w), min(255, d), min(255, a), min(255, h))
        out = {"rects": [], "packed": base64.b64encode(bytes(buf)).decode(), "kinds": base64.b64encode(bytes(kinds)).decode(),
               "count": len(rects) // 6, "polys": polys, "extra": added}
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
    watermask = water_mask(water)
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
    golf = golf_layer(load("golf"))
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
            "schema": 1, "name": "Little Brisbane",
            "bbox": list(config.BBOX), "inner": list(getattr(config, "INNER_BBOX", config.BBOX)), "unit": U,
            "size": [q(WIDTH), q(HEIGHT)],
            "generated": datetime.date.today().isoformat(),
            "counts": counts,
            "attribution": "Map data (c) OpenStreetMap contributors, ODbL",
        },
        "water": water, "green": green, "roads": roads, "rail": rail,
        "ferry": ferry, "buildings": buildings, "labels": labels, "aero": aero, "river": river,
        "bush": bush, "wetland": wetland, "trees": trees, "tree_types": TREE_TYPES, "signals": signals, "paths": paths, "dogparks": dogparks, "art": art, "heritage": heritage, "play": play, "golf": golf, "power": power, "watermask": watermask,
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
