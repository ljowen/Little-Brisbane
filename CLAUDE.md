# Little Brisbane: notes for agents

## Git workflow
- Commit straight to `main` and push it. No feature branches and no pull requests: a push to `main`
  runs `.github/workflows/bake.yml`, which bakes the map and deploys the site to GitHub Pages.
- If a session is set up on another branch, still push the finished work to `main`
  (`git push origin HEAD:main`, fast-forward only; never force-push `main`).
- `baked` is written by the bake workflow. Don't commit to it by hand.
- Other sessions push to `main` all the time. Merge `origin/main` before you start and again just before you push,
  and run the smoke test after that last merge (see below), not only before it: a clean merge can still break.

## Project layout
- `app.html` is the whole three.js app (one file, three.js r128 from cdnjs). `bake*.py` and `fetch_*.py`
  build `tiny_brisbane.json`, `tiny_transit.json` and `tiny_flood.json`, which land on the `baked` branch.
- `fetch_sounds.py` downloads the sound recordings from Wikimedia Commons and prepares them (ffmpeg, numpy);
  the bake workflow runs it, caches `sounds/` keyed on the script and `sounds_src/`, and ships it with the site.
  Originals committed to `sounds_src/` (named `magpie-1.ogg` and so on) are used instead of downloading. Commons
  rate-limits cloud sessions hard, so test the app locally with stand-in MP3s under `sounds/`.
- Python self-tests: `python3 tests/test_bake.py` and `python3 tests/test_gtfs.py`.
- `tests/smoke.js` loads the app in headless Chromium; `tests/check_baked.py` compares a bake with the last one.

## Testing before you push
- Run `node tests/smoke.js --out <your scratchpad>/smoke` before every push that touches `app.html`. It builds a
  scratch site (the baked data from the `baked` branch, three.js from npm, so a blocked CDN does not matter), loads
  the app with `?strict` in full and with `?detail=low`, fails on any page error or on any part of the model that is
  broken or missing, runs the clock through the day at a few places, and saves a picture of every named view to
  `<out>/shots`, with all of them on `<out>/shots/sheet.png`. It takes about eight minutes, so run it in the background.
  `--quick` (about two minutes) is enough while you work; run the full one before you push.
- Look at the pictures, not just the result: `sheet.png` for everything, and the views of whatever you touched, or
  that shares code with it, in full (`--views "Ekka,tennis"` takes just those). A pass means nothing threw; only the
  pictures show that things still look right.
- After changing a `bake*.py` or `fetch_*.py`, run the Python self-tests. The bake workflow compares each new bake with
  the last one (`tests/check_baked.py`) and flags a layer that is missing, empty or a third smaller, in the run's
  summary and in `check_log.txt` on the `baked` branch: read it once your push has baked
  (`git fetch origin baked && git show origin/baked:check_log.txt`). When the app starts reading a new layer, add it
  to `NEEDS` in that script.

## Adding a part to the model
- Build it inside a guard that reports to the health list, like the others in `start()`:
  `try { thing = makeThing(...); } catch (e) { broke("No thing", e); }`.
- Add a line for it to `parts()` (above `window.tinyBrisbane` in `app.html`): its name, whether it should be there
  (given `DETAIL`, the address's switches and what the baked data holds), and what it holds (a count, or 1).
  `tinyBrisbane.health()` then reports it, and the smoke test fails if it goes missing.
- Add a named view for it to `VIEWS` (just below `parts()`): where (`at: [lat, lon]`, or `where()` for things the
  code places) and when (`hour`) it shows best, with a camera distance and tilt. `tinyBrisbane.goto(name)` jumps
  there and the smoke test photographs it.
- Expose it on `window.tinyBrisbane` so tests and the console can reach it.

## Poking at the app by hand
- `window.tinyBrisbane` exposes `goto`, `VIEWS`, `health`, `view`, `clock`, `worldOf` and every part of the model, so
  a script can move the camera (`view.tx`, `view.tz`, `view.dist`, `view.pitch`, `view.yaw`) and set the time
  (`clock.t`, in seconds after midnight). `tests/smoke.js` shows how to drive it with Playwright, serve the site
  and stand in for the CDN.

## What it is
- A work of art, not a digital twin: a snapshot of Brisbane from open data, downloaded once and kept.
  Don't add work to keep the data current (no scheduled re-downloads, no freshness checks); the bake
  reuses what it has, and a manual run of the workflow with "refresh" ticked downloads it all again.

## The model's day
- The model runs one fixed day on a loop (`DAY` in `app.html`: a Wednesday in early November). Nothing on screen
  should depend on today's date; scheduled events (the afternoon storm, the flying foxes) hang off `clock.t` only.

## Style
- Comments and on-page text are in plain English. People, animals and vehicles are decoration; anything
  invented is described as invented in `DETAILS.md` (the README stays short; the app itself shows only the credits).
- Every person in the model has a mullet: adults and children, walkers, players, crowds, rowers, swimmers, everyone,
  under any hat or helmet. Give each new figure's head one with `mullet()` in `app.html` (it takes the head's
  centre and radius, and which way it faces if not +x); don't model hair any other way. The pigs in blue and the
  heelers are animals, so they go without.
