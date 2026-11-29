#!/usr/bin/env python3
"""Snapshot Translink's live vehicle positions into a small JSON file.

Translink's live feeds cannot be read straight from a web page (they send no
cross-origin header), so a scheduled GitHub workflow runs this and publishes
the result where the app can fetch it. It is a few minutes behind real time.
For truly live positions, deploy worker.js and give the app its address.

Usage:  python3 relay_live.py [Ferry.pb Rail.pb Bus.pb]     (files are for testing)
Writes  dist-live/live.json:
  {"asOf": unix seconds, "vehicles": [[mode, route, label, lat, lon], ...]}

Live data (c) State of Queensland (Translink), CC BY 4.0.
"""
import json, os, struct, sys, time, urllib.request

import config

BASE = "https://gtfsrt.api.translink.com.au/api/realtime/SEQ/VehiclePositions/"
FEEDS = [("ferry", "Ferry"), ("rail", "Rail"), ("metro", "Bus")]
METRO = {"M1", "M2"}
S, W, N, E = config.BBOX
PAD = 0.003                                                    # about 300 m beyond the box


def fields(buf, pos, end):
    """Yield (field number, wire type, value) for one protobuf message."""
    while pos < end:
        tag, shift = 0, 0
        while True:
            b = buf[pos]; pos += 1
            tag |= (b & 127) << shift; shift += 7
            if not b & 128:
                break
        f, w = tag >> 3, tag & 7
        if w == 0:
            v, shift = 0, 0
            while True:
                b = buf[pos]; pos += 1
                v |= (b & 127) << shift; shift += 7
                if not b & 128:
                    break
            yield f, w, v
        elif w == 2:
            n, shift = 0, 0
            while True:
                b = buf[pos]; pos += 1
                n |= (b & 127) << shift; shift += 7
                if not b & 128:
                    break
            yield f, w, (pos, pos + n); pos += n
        elif w == 5:
            yield f, w, pos; pos += 4
        elif w == 1:
            yield f, w, pos; pos += 8
        else:
            raise ValueError("unreadable feed")


def read_feed(buf):
    out = []
    for f, w, v in fields(buf, 0, len(buf)):
        if f != 2 or w != 2:
            continue
        veh = {"route": "", "label": "", "lat": None, "lon": None, "time": 0}
        for f2, w2, v2 in fields(buf, *v):
            if f2 != 4 or w2 != 2:
                continue
            for f3, w3, v3 in fields(buf, *v2):
                if f3 == 5 and w3 == 0:
                    veh["time"] = v3
                elif f3 == 1 and w3 == 2:
                    for f4, w4, v4 in fields(buf, *v3):
                        if f4 == 5 and w4 == 2:
                            veh["route"] = buf[v4[0]:v4[1]].decode("utf-8", "replace")
                elif f3 == 2 and w3 == 2:
                    for f4, w4, v4 in fields(buf, *v3):
                        if f4 == 1 and w4 == 5:
                            veh["lat"] = struct.unpack_from("<f", buf, v4)[0]
                        elif f4 == 2 and w4 == 5:
                            veh["lon"] = struct.unpack_from("<f", buf, v4)[0]
                elif f3 == 8 and w3 == 2:
                    for f4, w4, v4 in fields(buf, *v3):
                        if f4 == 2 and w4 == 2:
                            veh["label"] = buf[v4[0]:v4[1]].decode("utf-8", "replace")
        if veh["lat"] is not None and veh["lon"] is not None:
            out.append(veh)
    return out


def main():
    files = sys.argv[1:]
    vehicles, newest, problems = [], 0, []
    for i, (mode, name) in enumerate(FEEDS):
        try:
            if files:
                if i >= len(files):
                    continue
                buf = open(files[i], "rb").read()
            else:
                req = urllib.request.Request(BASE + name, headers={"User-Agent": "tiny-brisbane-relay/0.1"})
                with urllib.request.urlopen(req, timeout=40) as r:
                    buf = r.read()
            kept = 0
            for v in read_feed(buf):
                short = v["route"].split("-")[0]
                kind = "bus" if mode == "metro" and short not in METRO else mode   # the Bus feed carries Metro and every other bus
                if not (S - PAD <= v["lat"] <= N + PAD and W - PAD <= v["lon"] <= E + PAD):
                    continue
                vehicles.append([kind, short, v["label"], round(v["lat"], 5), round(v["lon"], 5)])
                newest = max(newest, v["time"])
                kept += 1
            print(f"{name}: {kept} vehicles in the box")
        except Exception as e:                                 # noqa: BLE001 - one bad feed should not sink the rest
            problems.append(f"{name}: {e!r}")
            print(f"{name}: FAILED {e!r}")
    if not vehicles and problems:
        raise SystemExit("No feed could be read: " + "; ".join(problems))
    os.makedirs("dist-live", exist_ok=True)
    doc = {"asOf": newest or int(time.time()), "fetched": int(time.time()), "vehicles": vehicles,
           "attribution": "Live positions (c) State of Queensland (Translink), CC BY 4.0"}
    with open("dist-live/live.json", "w", encoding="utf-8") as f:
        json.dump(doc, f, separators=(",", ":"), ensure_ascii=False)
    print(f"Wrote dist-live/live.json with {len(vehicles)} vehicles, as of {time.strftime('%H:%M:%S UTC', time.gmtime(doc['asOf']))}")


if __name__ == "__main__":
    main()
