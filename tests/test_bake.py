#!/usr/bin/env python3
"""Self-test for bake.py using made-up data in Overpass 'out geom' format.

Run from the project folder:  python3 tests/test_bake.py
It never touches data/raw or data/tiny_brisbane.json.
Add --keep <folder> to also save the baked test map there (for preview.html).
"""
import json, math, os, random, shutil, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

# The tests use the small original box, whatever the real map covers.
config.BBOX = (-27.495, 153.000, -27.445, 153.055)
config.INNER_BBOX = config.BBOX
config.TOL_WATER, config.TOL_GREEN, config.MIN_WATER_AREA, config.MIN_GREEN_AREA = 2.0, 3.0, 400, 400

S, W, N, E = config.BBOX
MX = math.degrees(1 / (6371008.8 * math.cos(math.radians((S + N) / 2))))  # deg lon per m
MY = math.degrees(1 / 6371008.8)                                          # deg lat per m


def ll(x, y):
    """Metres from the south-west corner -> {lat, lon}."""
    return {"lat": S + y * MY, "lon": W + x * MX}


def way(i, pts, tags):
    return {"type": "way", "id": i, "tags": tags, "geometry": [ll(*p) for p in pts]}


def write(folder, name, elements):
    with open(os.path.join(folder, name + ".json"), "w") as f:
        json.dump({"elements": elements}, f)


def fixture(folder):
    rnd = random.Random(7)
    # River: one relation whose outer ring is split across two ways and runs
    # well outside the box on both sides, with an island as an inner ring.
    north = [(-800, 2600), (1500, 2900), (3000, 2500), (6500, 2800)]
    south = [(6500, 2800), (6500, 2500), (3000, 2200), (1500, 2600), (-800, 2300), (-800, 2600)]
    island = [(2900, 2300), (3100, 2300), (3100, 2400), (2900, 2400), (2900, 2300)]
    river = {"type": "relation", "id": 1, "tags": {"natural": "water", "water": "river"},
             "members": [
                 {"type": "way", "role": "outer", "geometry": [ll(*p) for p in north]},
                 {"type": "way", "role": "outer", "geometry": [ll(*p) for p in south]},
                 {"type": "way", "role": "inner", "geometry": [ll(*p) for p in island]}]}
    pool = way(2, [(100, 100), (110, 100), (110, 125), (100, 125), (100, 100)],
               {"natural": "water", "water": "pool"})
    write(folder, "water", [river, pool])
    write(folder, "green", [
        way(10, [(500, 500), (900, 500), (900, 900), (500, 900), (500, 500)], {"leisure": "park"}),
        way(11, [(800, 800), (1200, 800), (1200, 1200), (800, 1200), (800, 800)], {"landuse": "grass"}),
        way(12, [(0, 0), (5, 0), (5, 5), (0, 5), (0, 0)], {"leisure": "garden"})])   # too small
    write(folder, "roads", [
        way(20, [(-200, 1000), (1000, 1000)], {"highway": "primary"}),
        way(21, [(1000, 1000), (1500, 1005), (2000, 1010)], {"highway": "primary"}),   # joins way 20
        way(25, [(1500, 1005), (1500, 1600)], {"highway": "secondary"}),       # a T-junction partway along way 21
        way(22, [(2000, 2000), (2000, 3200)], {"highway": "motorway", "bridge": "yes", "layer": "2"}),
        way(23, [(2500, 2100), (2500, 3000)], {"highway": "footway", "bridge": "yes"}),
        way(24, [(100, 100), (300, 100)], {"highway": "service"})])             # not wanted
    write(folder, "rail", [
        way(30, [(0, 4000), (5000, 4000)], {"railway": "rail"}),
        way(31, [(0, 4100), (500, 4100)], {"railway": "rail", "service": "yard"}),
        {"type": "node", "id": 32, **ll(2500, 4000), "tags": {"railway": "station", "name": "Central"}},
        {"type": "node", "id": 33, **ll(9000, 4000), "tags": {"railway": "station", "name": "Faraway"}}])
    write(folder, "ferry", [
        way(40, [(500, 2500), (4500, 2600)], {"route": "ferry"}),
        {"type": "node", "id": 41, **ll(1500, 2650), "tags": {"amenity": "ferry_terminal", "name": "South Bank"}}])
    write(folder, "bridges", [
        way(50, [(1990, 2300), (2010, 2300), (2010, 2900), (1990, 2900), (1990, 2300)],
            {"man_made": "bridge", "name": "Story Bridge"})])
    buildings = []
    for i in range(3000):
        x, y = rnd.uniform(-100, 5500), rnd.uniform(-100, 5600)
        w, d, a = rnd.uniform(6, 30), rnd.uniform(6, 30), rnd.uniform(0, math.pi)
        ca, sa = math.cos(a), math.sin(a)
        ring = [(x + dx * ca - dy * sa, y + dx * sa + dy * ca)
                for dx, dy in ((0, 0), (w, 0), (w, d), (0, d), (0, 0))]
        tags = {"building": rnd.choice(["yes", "house", "apartments", "office"])}
        r = rnd.random()
        if r < 0.2:
            tags["height"] = f"{rnd.uniform(5, 120):.1f} m"
        elif r < 0.5:
            tags["building:levels"] = str(rnd.randint(1, 30))
        buildings.append(way(1000 + i, ring, tags))
    buildings.append(way(9000, [(4000, 1000), (4060, 1000), (4060, 1030), (4030, 1030),
                                (4030, 1060), (4000, 1060), (4000, 1000)],
                         {"building": "office", "height": "150"}))             # L-shaped tower
    buildings.append(way(9002, [(4400, 1000), (4420, 1000), (4420, 1008), (4408, 1008), (4408, 1018), (4400, 1018),
                                (4400, 1000)], {"building": "house"}))           # an L-shaped house
    buildings.append(way(9001, [(4200, 1000), (4220, 1000), (4220, 1020), (4200, 1020),
                                (4200, 1000)], {"building": "yes", "layer": "-1"}))
    write(folder, "buildings", buildings)
    a = math.radians(30)                                     # a soccer field 100 x 60 m, turned 30 degrees
    field = [(3000 + u * math.cos(a) - v * math.sin(a), 500 + u * math.sin(a) + v * math.cos(a))
             for u, v in ((-50, -30), (50, -30), (50, 30), (-50, 30), (-50, -30))]
    courts = [(3300, 300), (3334, 300), (3334, 318), (3300, 318), (3300, 300)]   # two tennis courts side by side
    sq = lambda x, y, r: [(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r), (x - r, y - r)]
    write(folder, "golf", [
        way(80, [(4000, 1000), (4000, 1350)], {"golf": "hole", "par": "4"}),          # 350 m, tee to green
        way(81, [(4100, 1000), (4100, 1180)], {"golf": "hole"}),                       # no par: 180 m is a par 3
        way(82, sq(4000, 1350, 12), {"golf": "green"}), way(83, sq(4000, 1180, 30), {"golf": "fairway"}),
        way(84, sq(4000, 1000, 5), {"golf": "tee"}), way(85, sq(4015, 1330, 4), {"golf": "bunker"}),
        {"type": "node", "id": 86, **ll(4000, 1352), "tags": {"golf": "pin"}}])
    write(folder, "play", [
        way(60, field, {"leisure": "pitch", "sport": "soccer"}),
        way(61, field, {"leisure": "pitch", "sport": "soccer"}),                # mapped twice
        way(62, courts, {"leisure": "pitch", "sport": "tennis"}),
        way(63, [(3500, 300), (3510, 300), (3510, 305), (3500, 305), (3500, 300)], {"leisure": "pitch", "sport": "bowls"}),   # too small
        way(64, [(3600, 300), (3640, 300), (3640, 340), (3600, 340), (3600, 300)], {"leisure": "pitch", "sport": "basketball"}),
        {"type": "node", "id": 65, **ll(700, 700), "tags": {"leisure": "playground"}},
        {"type": "node", "id": 66, **ll(720, 700), "tags": {"amenity": "bbq"}},
        {"type": "node", "id": 71, **ll(900, 700), "tags": {"amenity": "pub"}},
        {"type": "node", "id": 72, **ll(905, 702), "tags": {"amenity": "pub"}},
        {"type": "node", "id": 67, **ll(1500, 1500), "tags": {"sport": "cricket"}}])


def main():
    tmp = tempfile.mkdtemp(prefix="tinybris_")
    config.RAW_DIR = tmp
    config.OUT_FILE = os.path.join(tmp, "out.json")
    fixture(tmp)
    import bake
    code = bake.main()
    d = json.load(open(config.OUT_FILE))
    sx, sy = d["meta"]["size"]
    u = d["meta"]["unit"]
    checks = []

    def check(name, ok):
        checks.append(bool(ok))
        print(("PASS " if ok else "FAIL ") + name)

    def in_box(pts, slack=2):
        return all(-slack <= pts[i] <= sx + slack and -slack <= pts[i + 1] <= sy + slack
                   for i in range(0, len(pts), 2))

    def ring_area(r):
        n = len(r) // 2
        return abs(sum(r[2*i] * r[2*((i+1) % n)+1] - r[2*((i+1) % n)] * r[2*i+1]
                       for i in range(n))) / 2 * u * u

    print()
    check("bake exit code is 0", code == 0)
    check("river is one polygon with one island hole",
          len(d["water"]) == 1 and len(d["water"][0]) == 2)
    check("river clipped to the box", all(in_box(r) for p in d["water"] for r in p))
    river = ring_area(d["water"][0][0]) if d["water"] else 0
    check(f"river area plausible ({river/1e6:.2f} km2)", 1.2e6 < river < 2.2e6)
    check("pool skipped", all(ring_area(p[0]) > 1000 for p in d["water"]))
    check("two overlapping parks merged, tiny garden dropped", len(d["green"]) == 1)
    green = ring_area(d["green"][0][0]) if d["green"] else 0
    check(f"merged park area is 310,000 m2 ({green:.0f})", abs(green - 310000) < 3000)
    prim = [r for r in d["roads"] if r[0] == 1]
    check("two primary ways joined, then cut at the T-junction", len(prim) == 2)
    check("primary road clipped at the west edge", prim and min(min(p[2][0::2]) for p in prim) == 0)
    sec = [r for r in d["roads"] if r[0] == 2]
    ends = lambda p: {(p[0], p[1]), (p[-2], p[-1])}
    check("the side road shares an end with both primary pieces",
          len(sec) == 1 and len(prim) == 2 and len(ends(sec[0][2]) & ends(prim[0][2]) & ends(prim[1][2])) == 1)
    check("motorway bridge flagged", any(r[0] == 0 and r[1] & 1 for r in d["roads"]))
    check("motorway bridge keeps its layer", any(r[0] == 0 and r[3] == 2 for r in d["roads"]))
    check("foot bridge kept as class 5", any(r[0] == 5 and r[1] & 1 for r in d["roads"]))
    check("service road excluded (5 roads total)", len(d["roads"]) == 5)
    check("rail yard track dropped", len(d["rail"]) == 1)
    check("ferry route present", len(d["ferry"]) == 1)
    names = {(l[2], l[3]) for l in d["labels"]}
    check("labels: station, ferry terminal, bridge; outside station dropped",
          names == {("station", "Central"), ("ferry", "South Bank"), ("bridge", "Story Bridge")})
    rects, polys = d["buildings"]["rects"], d["buildings"]["polys"]
    check("rect list is a multiple of 6", len(rects) % 6 == 0)
    n = len(rects) // 6 + len(polys)
    plain = len(rects) // 6 + sum(1 for p in polys if len(p) == 2)
    check(f"most of 3000 buildings kept, counting towers once ({plain} plain, {n - plain} pieces)", 2300 < plain <= 3001 and n > plain)
    check("rect centres inside the box",
          in_box([c for i in range(0, len(rects), 6) for c in rects[i:i+2]], 0))
    check("rects are low", all(rects[i+5] < config.RECT_MAX_HEIGHT for i in range(0, len(rects), 6)))
    podium = [p for p in polys if len(p) == 6 and p[2] == 0 and len(p[1]) == 12 and abs(ring_area(p[1]) - 2700) < 30]
    crown = [p for p in polys if len(p) == 6 and p[0] == 150]
    check("L-shaped 150 m tower becomes a podium on its full outline, a shaft and a crown",
          len(podium) == 1 and podium[0][0] == 16 and len(crown) == 1 and crown[0][2] == 142.5 and any(p[0] == 144 for p in polys))
    check("underground building skipped",
          not any(abs(rects[i] * u - 4210) < 2 and abs(rects[i+1] * u - 1010) < 2
                  for i in range(0, len(rects), 6)))
    kinds = d["buildings"]["kinds"]
    check("one kind per rect", len(kinds) == len(rects) // 6)
    wing = [i for i in range(len(kinds)) if kinds[i] & 128 and abs(rects[i * 6] * u - 4410) < 12 and abs(rects[i * 6 + 1] * u - 1009) < 12]
    check("L-shaped house drawn as a block and a wing, marked as a house", len(wing) == 1 and kinds[wing[0] - 1] & 7 == 1 and not kinds[wing[0] - 1] & 128)
    play = d.get("play", {})
    P = play.get("pitches", [])
    pitches = [P[i:i + 6] for i in range(0, len(P), 6)]
    check("one soccer field and one tennis block; the double, the tiny green and the basketball court dropped",
          sorted(p[0] for p in pitches) == [0, 1])
    soccer = next((p for p in pitches if p[0] == 0), None)
    check("soccer field is 100 x 60 m at 30 degrees, centred where drawn",
          soccer and abs(soccer[3] - 100) <= 1 and abs(soccer[4] - 60) <= 1 and soccer[5] in (30, 31, 29)
          and abs(soccer[1] * u - 3000) < 2 and abs(soccer[2] * u - 500) < 2)
    check("a playground and a barbecue", len(play.get("playgrounds", [])) == 2 and len(play.get("bbqs", [])) == 2)
    check("a pub mapped twice is one pub", len(play.get("pubs", [])) == 2)
    golf = d.get("golf", {})
    holes = golf.get("holes", [])
    check("two golf holes, par 4 and (guessed from its length) par 3, each from the tee",
          sorted(h[0] for h in holes) == [3, 4] and all(abs(h[1][1] * u - 1000) < 2 for h in holes))
    check("a green, a fairway, a tee, a bunker and a pin",
          [len(golf.get(k, [])) for k in ("greens", "fairways", "tees", "bunkers")] == [1, 1, 1, 1] and len(golf.get("pins", [])) == 2)
    check("cricket still read", len(play.get("cricket", [])) == 2)
    check("all numbers are integers", all(isinstance(v, int) for v in rects)
          and all(isinstance(v, int) for p in d["water"] for r in p for v in r))
    print(f"\n{sum(checks)}/{len(checks)} checks passed")
    if "--keep" in sys.argv:
        dest = sys.argv[sys.argv.index("--keep") + 1]
        os.makedirs(dest, exist_ok=True)
        shutil.copy(config.OUT_FILE, os.path.join(dest, "test_map.json"))
        print("Saved", os.path.join(dest, "test_map.json"))
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
