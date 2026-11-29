#!/usr/bin/env python3
"""Self-test for bake_gtfs.py with a tiny made-up GTFS feed.

Run from the project folder:  python3 tests/test_gtfs.py [--keep <folder>]
"""
import io, json, math, os, shutil, sys, tempfile, zipfile, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

# The tests use the small original box, whatever the real map covers.
config.BBOX = (-27.495, 153.000, -27.445, 153.055)
config.INNER_BBOX = config.BBOX
config.TOL_WATER, config.TOL_GREEN, config.MIN_WATER_AREA, config.MIN_GREEN_AREA = 2.0, 3.0, 400, 400

S, W, N, E = config.BBOX
MX = math.degrees(1 / (6371008.8 * math.cos(math.radians((S + N) / 2))))
MY = math.degrees(1 / 6371008.8)
ll = lambda x, y: (S + y * MY, W + x * MX)          # metres from the SW corner -> lat, lon


def hms(t):
    return f"{t//3600:02d}:{t//60%60:02d}:{t%60:02d}"


def make_feed(path):
    f = {k: [] for k in ("routes", "trips", "stop_times", "stops", "shapes", "calendar", "calendar_dates")}
    f["routes"] = ["route_id,route_short_name,route_long_name,route_type,route_color",
                   "F1,F1,CityCat,4,0077c8", "R1,FGBN,Ferny Grove line,2,e31837",
                   "M1,M1,Metro 1,3,00a4b7", "B9,199,Ordinary bus,3,888888"]
    f["calendar"] = ["service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date",
                     "WK,1,1,1,1,1,0,0,20200101,20991231", "SAT,0,0,0,0,0,1,0,20200101,20991231"]
    f["calendar_dates"] = ["service_id,date,exception_type"]
    f["stops"] = ["stop_id,stop_name,stop_lat,stop_lon"]
    f["shapes"] = ["shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence"]
    f["trips"] = ["route_id,service_id,trip_id,shape_id,trip_headsign"]
    f["stop_times"] = ["trip_id,arrival_time,departure_time,stop_id,stop_sequence"]

    def line(shape_id, pts):
        for i, (x, y) in enumerate(pts):
            la, lo = ll(x, y)
            f["shapes"].append(f"{shape_id},{la:.7f},{lo:.7f},{i+1}")

    def stop(stop_id, x, y):
        la, lo = ll(x, y)
        f["stops"].append(f"{stop_id},{stop_id},{la:.7f},{lo:.7f}")

    def trip(route, service, trip_id, shape, start, plan):
        f["trips"].append(f"{route},{service},{trip_id},{shape},To somewhere")
        for i, (sid, arr, dep) in enumerate(plan):
            f["stop_times"].append(f"{trip_id},{hms(start+arr)},{hms(start+dep)},{sid},{i+1}")

    # Ferry: straight west-to-east line at y=2500, from 1 km outside the box to 1 km past it,
    # at exactly 10 m/s between stops, with a 60 s wait at the two stops inside.
    line("river", [(-1000, 2500), (2000, 2500), (4000, 2500), (6500, 2500)])
    for sid, x in (("fa", -1000), ("fb", 1000), ("fc", 3000), ("fd", 6000)):
        stop(sid, x, 2510)                                      # 10 m off the line
    plan = [("fa", 0, 0), ("fb", 200, 260), ("fc", 460, 520), ("fd", 820, 820)]
    for n, start in enumerate([6*3600, 6*3600+900, 7*3600, 23*3600+50*60 + 0, 25*3600]):
        trip("F1", "WK", f"f{n}", "river", start, plan)
    trip("F1", "SAT", "fsat", "river", 9*3600, plan)            # wrong day
    # Rail: an L that leaves the box and comes back, so it makes two stretches inside.
    line("rail", [(500, 5000), (500, 5700), (3000, 5700), (3000, 4000)])
    for sid, x, y in (("ra", 500, 5000), ("rb", 3000, 4000)):
        stop(sid, x, y)
    trip("R1", "WK", "r0", "rail", 8*3600, [("ra", 0, 0), ("rb", 490, 490)])
    # Metro with no shape: falls back to straight lines between stops.
    for sid, x, y in (("ma", 1000, 1000), ("mb", 2000, 1000)):
        stop(sid, x, y)
    trip("M1", "WK", "m0", "", 9*3600, [("ma", 0, 0), ("mb", 100, 100)])
    for sid, x, y in (("ba", 1000, 300), ("bb", 2000, 300)):
        stop(sid, x, y)
    trip("B9", "WK", "b0", "", 9*3600, [("ba", 0, 0), ("bb", 100, 100)])   # ordinary bus: dropped
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, rows in f.items():
            z.writestr(name + ".txt", "\ufeff" + "\n".join(rows) + "\n")


def main():
    tmp = tempfile.mkdtemp(prefix="tinygtfs_")
    feed = os.path.join(tmp, "feed.zip")
    make_feed(feed)
    import bake_gtfs
    bake_gtfs.OUT_FILE = os.path.join(tmp, "transit.json")
    sys.argv = ["bake_gtfs.py", feed]
    code = bake_gtfs.main()
    d = json.load(open(bake_gtfs.OUT_FILE))
    u = d["meta"]["unit"]
    checks = []

    def check(name, ok):
        checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name)

    print()
    check("exit code 0", code == 0)
    check("timetable day is a Wednesday", datetime.date.fromisoformat(d["meta"]["date"]).weekday() == 2)
    modes = sorted(r[0] for r in d["routes"])
    check("ferry, metro and rail kept; ordinary bus dropped", modes == ["ferry", "metro", "rail"])
    by = lambda mode: [p for p in d["patterns"] if d["routes"][p[0]][0] == mode]
    fer = by("ferry")
    check("one ferry pattern holding the 5 weekday trips", len(fer) == 1 and len(fer[0][3]) == 5)
    check("starts sorted, with one past midnight", fer and fer[0][3] == sorted(fer[0][3]) and fer[0][3][-1] == 90000)
    path = d["paths"][fer[0][1]] if fer else []
    check("ferry path runs edge to edge of the box",
          path and path[0] == 0 and abs(path[-2] - d_width(u)) <= 1 and len(path) == 4)
    keys = fer[0][2] if fer else []
    pairs = list(zip(keys[0::2], keys[1::2]))
    print("   ferry keys:", pairs)
    # enters at x=0: 1000 m after stop fa at 10 m/s = 100 s. Stops at 1000 m and 3000 m. Leaves at the east edge.
    width = bake_gtfs.WIDTH
    leave = 520 + (width - 3000) / 10
    want = [(100, 0), (200, 1000), (260, 1000), (460, 3000), (520, 3000), (round(leave), round(width))]
    check("ferry timings: in at 100 s, waits at both stops, out on time",
          len(pairs) == len(want) and all(abs(a[0]-b[0]) <= 1 and abs(a[1]-b[1]) <= 2 for a, b in zip(pairs, want)))
    rail = by("rail")
    check("rail trip split into two stretches inside the box", len(rail) == 2)
    if len(rail) == 2:
        a, b = sorted(rail, key=lambda p: p[2][0])
        check("second rail stretch starts after the first ends", b[2][0] > a[2][-2])
    met = by("metro")
    check("metro without a shape uses a straight line between stops",
          len(met) == 1 and met[0][2] == [0, 0, 100, 1000])
    print(f"\n{sum(checks)}/{len(checks)} checks passed")
    if "--keep" in sys.argv:
        dest = sys.argv[sys.argv.index("--keep") + 1]
        os.makedirs(dest, exist_ok=True)
        shutil.copy(bake_gtfs.OUT_FILE, os.path.join(dest, "test_transit.json"))
    shutil.rmtree(tmp, ignore_errors=True)
    return 0 if all(checks) else 1


def d_width(u):
    import bake_gtfs
    return round(bake_gtfs.WIDTH / u)


if __name__ == "__main__":
    sys.exit(main())
