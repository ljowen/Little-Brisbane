#!/usr/bin/env python3
"""Compare a fresh bake with the last published one, before it goes out.

Usage:  python3 tests/check_baked.py [new_folder] [old_folder]
        new_folder defaults to data/, old_folder to the files on the 'baked' branch.

For each baked file (map, timetable, floods) it counts what every layer holds and flags:
  - a layer the app reads that is missing from the new bake,
  - a layer that is empty now but was not before,
  - a layer that shrank by more than a third (a bad download, a filter gone wrong),
  - and, as a note only, a layer that more than tripled.
Prints a report (Markdown, so the workflow can show it) and exits 1 if anything was flagged.
"""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["tiny_brisbane.json", "tiny_transit.json", "tiny_flood.json"]
# What app.html reads from each file. Add to this when the app starts reading something new.
NEEDS = {
    "tiny_brisbane.json": ["meta", "water", "green", "roads", "rail", "ferry", "buildings", "buildings.polys", "labels", "aero",
                           "river", "bush", "wetland", "trees", "tree_types", "signals", "paths", "dogparks", "art", "heritage",
                           "play", "play.cricket", "play.piers", "play.cliffs", "play.pitches", "play.playgrounds", "play.bbqs", "play.pubs",
                           "golf", "golf.holes", "golf.greens", "golf.fairways", "golf.tees", "golf.bunkers", "golf.pins",
                           "power", "watermask", "bins", "bins.grid", "bins.suburbs"],
    "tiny_transit.json": ["meta", "routes", "paths", "patterns"],
    "tiny_flood.json": ["meta", "mask", "elev", "terrain"],
}
SHRINK, GROW = 2 / 3, 3.0


def counts(doc):
    """{"layer": size, "layer.part": size} for every layer and the parts of layers that are objects."""
    out = {}
    for k, v in doc.items():
        if k == "meta":
            out[k] = 1
            continue
        out[k] = len(v) if hasattr(v, "__len__") else 1
        if isinstance(v, dict):
            for kk, vv in v.items():
                out[f"{k}.{kk}"] = len(vv) if hasattr(vv, "__len__") else 1
    return out


def load(folder, name):
    if folder == "baked":
        try:
            subprocess.run(["git", "fetch", "-q", "origin", "baked"], cwd=ROOT, check=False, capture_output=True)
            text = subprocess.run(["git", "show", f"origin/baked:{name}"], cwd=ROOT, check=True, capture_output=True).stdout
        except subprocess.CalledProcessError:
            return None
        return json.loads(text)
    path = os.path.join(folder, name)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    new_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data")
    old_dir = sys.argv[2] if len(sys.argv) > 2 else "baked"
    problems, notes, lines = [], [], ["### Baked data compared with the last bake", "", "| file | layer | before | now |", "|---|---|---:|---:|"]
    for name in FILES:
        new, old = load(new_dir, name), load(old_dir, name)
        if new is None:
            (problems if old is not None else notes).append(f"{name}: not in the new bake")
            continue
        n, o = counts(new), counts(old) if old is not None else {}
        for key in NEEDS.get(name, []):
            if key not in n:
                (problems if key in o else notes).append(f"{name}: no '{key}', which the app reads" + ("" if key in o else " (not in the last bake either)"))
        for key in sorted(set(n) | set(o)):
            before, now = o.get(key), n.get(key, 0)
            flag = ""
            if before and not now:
                problems.append(f"{name}: '{key}' is empty now (was {before})"); flag = " **empty**"
            elif before and now < before * SHRINK:
                problems.append(f"{name}: '{key}' shrank from {before} to {now}"); flag = " **shrank**"
            elif before and now > before * GROW:
                notes.append(f"{name}: '{key}' grew from {before} to {now}"); flag = " grew"
            if flag or before != now:
                lines.append(f"| {name} | {key} | {before if before is not None else '-'} | {now}{flag} |")
    if len(lines) == 4:
        lines.append("| | (no layer changed size) | | |")
    lines += [""] + [f"- **Problem:** {p}" for p in problems] + [f"- Note: {x}" for x in notes]
    lines.append("" if problems else "No problems.")
    print("\n".join(lines))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
