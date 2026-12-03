#!/usr/bin/env python3
"""Bake the Translink timetable into moving-vehicle data for Little Brisbane.

Usage:  python3 bake_gtfs.py [path/to/gtfs.zip]
Reads   the South East Queensland GTFS zip (downloaded if no path is given)
Writes  data/tiny_transit.json

Keeps ferries, trains, Brisbane Metro and buses for one ordinary weekday, and only
the parts of each trip that run inside the map box.

Output format (schema 1). Coordinates use the same integer grid as the map.

  meta      date, counts, attribution
  routes    [[mode, short_name, long_name, colour_hex], ...]   mode: ferry | rail | metro | bus
  paths     [[x0, y0, x1, y1, ...], ...]                        a stretch of track or river inside the box
  patterns  [[route_index, path_index, keys, starts, headsign], ...]
              keys:   flat [t0, d0, t1, d1, ...]  seconds after the trip's start, metres along the path
              starts: sorted trip start times, seconds after midnight (can pass 86400)

Timetable data (c) State of Queensland (Translink), CC BY 4.0.
"""
import collections, csv, datetime, gzip, io, json, math, os, sys, urllib.request, zipfile

from shapely.geometry import LineString

import config

GTFS_URL = "https://gtfsrt.api.translink.com.au/GTFS/SEQ_GTFS.zip"
OUT_FILE = "data/tiny_transit.json"
METRO_NAMES = {"M1", "M2"}
TOL = 2.0            # path simplification, metres
MIN_LENGTH = 120     # ignore stretches inside the box shorter than this, metres

S, W, N, E = config.BBOX
R_EARTH = 6371008.8
COS_MID = math.cos(math.radians((S + N) / 2))
WIDTH = math.radians(E - W) * R_EARTH * COS_MID
HEIGHT = math.radians(N - S) * R_EARTH
U = config.UNIT


def proj(lat, lon):
    return (math.radians(lon - W) * R_EARTH * COS_MID, math.radians(lat - S) * R_EARTH)


def table(zf, name):
    """Rows of one GTFS file as dicts, streamed."""
    if name not in zf.namelist():
        print(f"  note: {name} is not in the feed")
        return
    with zf.open(name) as f:
        for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline="")):
            yield row


def secs(text):
    h, m, s = text.strip().split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def mode_of(route):
    try:
        t = int(route.get("route_type") or -1)
    except ValueError:
        return None
    if t == 4 or 1000 <= t < 1100 or 1200 <= t < 1300:
        return "ferry"
    if t == 2 or 100 <= t < 200:
        return "rail"
    if (route.get("route_short_name") or "").strip().upper() in METRO_NAMES:
        return "metro"
    if t == 3 or 700 <= t < 800:
        return "bus"
    return None


def pick_date(zf):
    """A Wednesday the feed covers, as an ordinary weekday: the next one if the feed still runs,
    otherwise the first in it (the bake keeps one downloaded feed, so it may be long out of date)."""
    lo, hi = "99999999", "00000000"
    for r in table(zf, "calendar.txt"):
        lo, hi = min(lo, r["start_date"]), max(hi, r["end_date"])
    d = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=10))).date()   # Brisbane time
    if lo != "99999999" and not (lo <= d.strftime("%Y%m%d") <= hi):
        d = datetime.datetime.strptime(lo, "%Y%m%d").date()
    for _ in range(60):
        stamp = d.strftime("%Y%m%d")
        if d.weekday() == 2 and (lo == "99999999" or lo <= stamp <= hi):
            return d
        d += datetime.timedelta(days=1)
    raise SystemExit(f"No Wednesday found inside the feed's dates ({lo} to {hi})")


def services_on(zf, date):
    stamp, day = date.strftime("%Y%m%d"), date.strftime("%A").lower()
    active = set()
    for r in table(zf, "calendar.txt"):
        if r.get(day) == "1" and r["start_date"] <= stamp <= r["end_date"]:
            active.add(r["service_id"])
    for r in table(zf, "calendar_dates.txt"):
        if r["date"] == stamp:
            (active.add if r["exception_type"] == "1" else active.discard)(r["service_id"])
    return active


# ---------- geometry ----------

class Line:
    """A polyline in metres with distance-along lookups."""

    def __init__(self, pts):
        self.pts = [pts[0]] + [p for i, p in enumerate(pts[1:]) if p != pts[i]]
        self.cum = [0.0]
        for a, b in zip(self.pts, self.pts[1:]):
            self.cum.append(self.cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        self.length = self.cum[-1]

    def locate(self, p, after=0.0):
        """Distance along the line of the point nearest p, not before `after`.
        Prefers the earliest good match, so loops and out-and-back legs work."""
        best = []
        for i in range(len(self.pts) - 1):
            if self.cum[i + 1] < after:
                continue
            a, b = self.pts[i], self.pts[i + 1]
            dx, dy = b[0] - a[0], b[1] - a[1]
            seg = dx * dx + dy * dy
            t = 0.0 if seg == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / seg))
            s = max(after, self.cum[i] + t * math.sqrt(seg))
            best.append((math.hypot(a[0] + t * dx - p[0], a[1] + t * dy - p[1]), s))
        if not best:
            return self.length
        nearest = min(b[0] for b in best)
        return min(s for dist, s in best if dist <= nearest + 15)

    def point(self, s):
        s = max(0.0, min(self.length, s))
        lo, hi = 0, len(self.cum) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.cum[mid] <= s:
                lo = mid
            else:
                hi = mid
        a, b, span = self.pts[lo], self.pts[lo + 1], self.cum[lo + 1] - self.cum[lo]
        t = 0.0 if span == 0 else (s - self.cum[lo]) / span
        return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))

    def inside_spans(self):
        """Stretches [s_in, s_out] of the line that lie inside the map box."""
        spans = []
        for i in range(len(self.pts) - 1):
            a, b = self.pts[i], self.pts[i + 1]
            t0, t1, ok = 0.0, 1.0, True
            for p, q in ((-(b[0] - a[0]), a[0]), (b[0] - a[0], WIDTH - a[0]),
                         (-(b[1] - a[1]), a[1]), (b[1] - a[1], HEIGHT - a[1])):   # Liang-Barsky
                if p == 0:
                    ok = ok and q >= 0
                elif p < 0:
                    t0 = max(t0, q / p)
                else:
                    t1 = min(t1, q / p)
            if not ok or t0 >= t1:
                continue
            span = self.cum[i + 1] - self.cum[i]
            s0, s1 = self.cum[i] + t0 * span, self.cum[i] + t1 * span
            if spans and s0 - spans[-1][1] < 1.0:
                spans[-1][1] = s1
            else:
                spans.append([s0, s1])
        return [sp for sp in spans if sp[1] - sp[0] >= MIN_LENGTH]

    def cut(self, s0, s1):
        pts = [self.point(s0)] + [p for p, c in zip(self.pts, self.cum) if s0 < c < s1] + [self.point(s1)]
        return pts


def time_at(knots, s):
    """Time when a trip reaches distance s. knots: [(time, distance), ...] ascending."""
    if s <= knots[0][1]:
        return knots[0][0]
    for (t0, s0), (t1, s1) in zip(knots, knots[1:]):
        if s0 <= s <= s1 and s1 > s0:
            return t0 + (t1 - t0) * (s - s0) / (s1 - s0)
    return knots[-1][0]


def q(v):
    return int(round(v / U))


def main():
    if len(sys.argv) > 1:
        src = sys.argv[1]
    else:
        src = os.path.join("data", "gtfs", "SEQ_GTFS.zip")
        os.makedirs(os.path.dirname(src), exist_ok=True)
    if len(sys.argv) <= 1 and os.path.exists(src):
        print(f"Using the feed already downloaded, {src} (delete it to download a fresh one)", flush=True)
    elif len(sys.argv) <= 1:
        print(f"Downloading {GTFS_URL} ...", flush=True)
        req = urllib.request.Request(GTFS_URL, headers={"User-Agent": "little-brisbane-bake/0.1"})
        with urllib.request.urlopen(req, timeout=180) as r, open(src + ".part", "wb") as f:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
        os.replace(src + ".part", src)                         # only a whole download is kept
        print(f"  {os.path.getsize(src)/1e6:.1f} MB", flush=True)
    zf = zipfile.ZipFile(src)

    date = pick_date(zf)
    active = services_on(zf, date)
    print(f"Timetable day: {date:%A %d %B %Y}, {len(active)} services running", flush=True)

    routes, types = {}, collections.Counter()
    for r in table(zf, "routes.txt"):
        types[r.get("route_type")] += 1
        m = mode_of(r)
        if m:
            routes[r["route_id"]] = (m, (r.get("route_short_name") or "").strip(),
                                     (r.get("route_long_name") or "").strip(),
                                     (r.get("route_color") or "").strip().lower())
    print(f"Route types in the feed: {dict(types)}")
    print(f"Kept routes: {dict(collections.Counter(v[0] for v in routes.values()))}", flush=True)

    trips = {}
    for t in table(zf, "trips.txt"):
        if t["route_id"] in routes and t["service_id"] in active:
            trips[t["trip_id"]] = (t["route_id"], t.get("shape_id") or "", (t.get("trip_headsign") or "").strip())
    print(f"Trips on the day: {len(trips)}", flush=True)

    stop_times = collections.defaultdict(list)
    for st in table(zf, "stop_times.txt"):
        if st["trip_id"] in trips:
            try:
                arr = secs(st.get("arrival_time") or st["departure_time"])
                dep = secs(st.get("departure_time") or st["arrival_time"])
            except (ValueError, KeyError):
                continue                                   # untimed stop
            stop_times[st["trip_id"]].append((int(st["stop_sequence"]), st["stop_id"], arr, dep))
    print(f"Trips with stop times: {len(stop_times)}", flush=True)

    need_shapes = {v[1] for v in trips.values() if v[1]}
    shape_pts = collections.defaultdict(list)
    for s in table(zf, "shapes.txt"):
        if s["shape_id"] in need_shapes:
            shape_pts[s["shape_id"]].append((int(s["shape_pt_sequence"]),
                                             proj(float(s["shape_pt_lat"]), float(s["shape_pt_lon"]))))
    stops = {s["stop_id"]: proj(float(s["stop_lat"]), float(s["stop_lon"])) for s in table(zf, "stops.txt")
             if s.get("stop_lat") and s.get("stop_lon")}
    print(f"Shapes: {len(shape_pts)} of {len(need_shapes)} wanted, stops: {len(stops)}", flush=True)

    # Group trips that share a route, shape, stops and timings.
    groups = collections.defaultdict(list)
    for trip_id, rows in stop_times.items():
        rows.sort()
        if len(rows) < 2:
            continue
        route_id, shape_id, headsign = trips[trip_id]
        start = rows[0][3]
        key = (route_id, shape_id, headsign, tuple((r[1], r[2] - start, r[3] - start) for r in rows))
        groups[key].append(start)
    print(f"Distinct stopping patterns: {len(groups)}", flush=True)

    lines, path_index, paths, out_routes, route_index, patterns = {}, {}, [], [], {}, []
    stats, located = collections.Counter(), {}
    for (route_id, shape_id, headsign, seq), starts in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[1][0])):
        seq = [s for s in seq if s[0] in stops]
        if len(seq) < 2:
            continue
        line_key = shape_id or ("stops", tuple(s[0] for s in seq))
        if line_key not in lines:
            pts = [p for _, p in sorted(shape_pts[shape_id])] if shape_id in shape_pts else [stops[s[0]] for s in seq]
            lines[line_key] = Line(pts) if len(pts) >= 2 else None
        line = lines[line_key]
        if line is None or line.length < MIN_LENGTH:
            continue
        loc_key = (line_key, tuple(s[0] for s in seq))
        if loc_key not in located:                         # the slow step, so do it once per stop list
            at, found = 0.0, []
            for stop_id, _, _ in seq:
                at = line.locate(stops[stop_id], at)
                found.append(at)
            located[loc_key] = found
        knots = []
        for (stop_id, arr, dep), at in zip(seq, located[loc_key]):
            knots += [(arr, at)] if arr == dep else [(arr, at), (dep, at)]
        for n, (s_in, s_out) in enumerate(line.inside_spans()):
            a, b = max(s_in, knots[0][1]), min(s_out, knots[-1][1])
            if b - a < MIN_LENGTH:
                continue
            pk = (line_key, n, round(a), round(b))
            if pk not in path_index:
                simple = LineString(line.cut(a, b)).simplify(TOL)
                flat, last = [], None
                for x, y in simple.coords:
                    p = (q(x), q(y))
                    if p != last:
                        flat += p
                        last = p
                if len(flat) < 4:
                    continue
                path_index[pk] = (len(paths), simple.length)
                paths.append(flat)
            pi, plen = path_index[pk]
            scale = plen / (b - a)
            inner = [(t, s) for t, s in knots if a < s < b]
            pts = [(time_at(knots, a), a)] + inner + [(time_at(knots, b), b)]
            keys, prev = [], None
            for t, s in pts:
                k = (int(round(t)), int(round((s - a) * scale)))
                if k != prev:
                    keys += k
                    prev = k
            if len(keys) < 4 or keys[-2] <= keys[0]:
                continue
            if route_id not in route_index:
                route_index[route_id] = len(out_routes)
                out_routes.append(list(routes[route_id]))
            patterns.append([route_index[route_id], pi, keys, sorted(starts), headsign])
            stats[routes[route_id][0]] += len(starts)

    doc = {
        "meta": {
            "schema": 1, "date": date.isoformat(), "day": f"{date:%A}",
            "generated": datetime.date.today().isoformat(), "unit": U,
            "counts": {"routes": len(out_routes), "paths": len(paths), "patterns": len(patterns),
                       "trips_in_box": dict(stats)},
            "attribution": "Timetable (c) State of Queensland (Translink), CC BY 4.0",
        },
        "routes": out_routes, "paths": paths, "patterns": patterns,
    }
    text = json.dumps(doc, separators=(",", ":"), ensure_ascii=False)
    os.makedirs(os.path.dirname(OUT_FILE), exist_ok=True)
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        f.write(text)
    gz = len(gzip.compress(text.encode("utf-8"), 9))
    print(f"\nRoutes kept in the box: {len(out_routes)}")
    for r in sorted(out_routes):
        print(f"  {r[0]:6} {r[1]:8} {r[2][:50]}")
    print(f"Paths: {len(paths)}, patterns: {len(patterns)}, trips passing through the box: {dict(stats)}")
    print(f"Wrote {OUT_FILE}: {len(text.encode('utf-8'))/1e6:.2f} MB, {gz/1e6:.2f} MB gzipped")
    if not patterns:
        print("WARNING: nothing was kept. Check the route types and box above.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
