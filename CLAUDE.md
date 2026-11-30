# Tiny Brisbane: notes for agents

## Git workflow
- Commit straight to `main` and push it. No feature branches and no pull requests: a push to `main`
  runs `.github/workflows/bake.yml`, which bakes the map and deploys the site to GitHub Pages.
- If a session is set up on another branch, still push the finished work to `main`
  (`git push origin HEAD:main`, fast-forward only; never force-push `main`).
- `baked` and `live` are written by the workflows. Don't commit to them by hand.

## Project layout
- `app.html` is the whole three.js app (one file, three.js r128 from cdnjs). `bake*.py` and `fetch_*.py`
  build `tiny_brisbane.json`, `tiny_transit.json` and `tiny_flood.json`, which land on the `baked` branch.
- `fetch_sounds.py` downloads the sound recordings from Wikimedia Commons and prepares them (ffmpeg, numpy);
  the bake workflow runs it, caches `sounds/` keyed on the script and `sounds_src/`, and ships it with the site.
  Originals committed to `sounds_src/` (named `magpie-1.ogg` and so on) are used instead of downloading. Commons
  rate-limits cloud sessions hard, so test the app locally with stand-in MP3s under `sounds/`.
- Python self-tests: `python3 tests/test_bake.py` and `python3 tests/test_gtfs.py`.

## Testing the app locally
- Copy `app.html` to `index.html` in a scratch folder, and put the baked data beside it under `data/`
  (`git show origin/baked:tiny_brisbane.json > data/tiny_brisbane.json`, and the same for `tiny_transit.json`).
  Serve the folder with `python3 -m http.server`.
- If cdnjs is blocked, get three.js r128 with `npm pack three@0.128.0` and have Playwright fulfil the
  cdnjs request from `package/build/three.min.js`. Launch Chromium with `--use-gl=swiftshader`.
- `window.tinyBrisbane` exposes `view`, `clock`, `worldOf`, `birds`, `origin` and more, so a test can move
  the camera (`view.tx`, `view.tz`, `view.dist`) and set the time (`clock.t`, in seconds after midnight).

## What it is
- A work of art, not a digital twin: a snapshot of Brisbane from open data, downloaded once and kept.
  Don't add work to keep the data current (no scheduled re-downloads, no freshness checks); the bake
  reuses what it has, and a manual run of the workflow with "refresh" ticked downloads it all again.

## The model's day
- The model runs one fixed day on a loop (`DAY` in `app.html`: a Wednesday in early November). Nothing on screen
  should depend on today's date; scheduled events (the afternoon storm, the flying foxes) hang off `clock.t` only.

## Style
- Comments and on-page text are in plain English. People, animals and vehicles are decoration; anything
  invented is described as invented in the About text (`app.html`) and the README.
