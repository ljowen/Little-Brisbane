#!/usr/bin/env node
// Smoke test for the app: loads app.html in headless Chromium against the baked data and checks that nothing broke.
//
//   node tests/smoke.js --out <folder> [--quick] [--views all|none|name,name] [--data <folder>] [--app <file>]
//
// About 8 minutes in full on a cloud machine; --quick (about 2 minutes) checks the full app only, at fewer hours and
// places, and takes pictures only of the views named with --views. --app tests another copy of app.html.
//
// It builds a scratch site in <folder>/site (app.html as index.html, the baked data beside it under data/, three.js
// from npm so a blocked CDN does not matter), then, for the full app and for ?detail=low, both with ?strict:
//   1. loads the page and fails on any page error, console error, or part of the model that is broken or missing
//      (tinyBrisbane.health());
//   2. runs the clock through the day at a few places and fails on any error along the way;
// and finally saves a screenshot of every named view (tinyBrisbane.goto) to <folder>/shots, to be looked at.
// The baked data comes from --data if given, else data/ if it holds the baked files, else the 'baked' branch.
// Exits 1 if anything failed. Needs Playwright with its Chromium, and npm (for three.js, fetched once).
"use strict";
const fs = require("fs"), path = require("path"), http = require("http"), os = require("os"), { execSync } = require("child_process");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const arg = (name, fallback) => { const i = process.argv.indexOf("--" + name); return i < 0 ? fallback : process.argv[i + 1]; };
const OUT = path.resolve(arg("out", process.env.SMOKE_OUT || path.join(os.tmpdir(), "tiny-brisbane-smoke")));
const QUICK = process.argv.includes("--quick");
const WANT_VIEWS = arg("views", QUICK ? "none" : "all");
const APP = path.resolve(arg("app", path.join(ROOT, "app.html")));
const DATA = ["tiny_brisbane.json", "tiny_transit.json", "tiny_flood.json"];
const failures = [], warnings = [];
const fail = msg => { failures.push(msg); console.log("  FAIL " + msg); };
const warn = msg => { warnings.push(msg); console.log("  warn " + msg); };

function buildSite() {
  const site = path.join(OUT, "site"), data = path.join(site, "data");
  fs.mkdirSync(data, { recursive: true });
  fs.copyFileSync(APP, path.join(site, "index.html"));
  const from = arg("data", null);
  for (const f of DATA) {
    const local = from ? path.join(from, f) : path.join(ROOT, "data", f);
    if (fs.existsSync(local)) { fs.copyFileSync(local, path.join(data, f)); continue; }
    if (from) { warn(`${f} is not in ${from}`); continue; }
    try {
      try { execSync("git fetch -q origin baked", { cwd: ROOT, stdio: "ignore" }); } catch (e) { /* offline: use what we have */ }
      fs.writeFileSync(path.join(data, f), execSync(`git show origin/baked:${f}`, { cwd: ROOT, maxBuffer: 1 << 30 }));
    } catch (e) { warn(`no ${f} in data/ or on the baked branch`); }
  }
  const three = path.join(OUT, "three", "package", "build", "three.min.js");
  if (!fs.existsSync(three)) {
    fs.mkdirSync(path.join(OUT, "three"), { recursive: true });
    const tgz = execSync("npm pack three@0.128.0 --silent", { cwd: path.join(OUT, "three") }).toString().trim().split("\n").pop();
    execSync(`tar xzf ${tgz}`, { cwd: path.join(OUT, "three") });
  }
  return { site, three };
}

function serve(dir) {
  const types = { ".html": "text/html", ".json": "application/json", ".js": "application/javascript", ".mp3": "audio/mpeg", ".ogg": "audio/ogg" };
  const server = http.createServer((req, res) => {
    const file = path.join(dir, decodeURIComponent(req.url.split("?")[0]).replace(/^\/+/, "") || "index.html");
    if (!file.startsWith(dir) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { "Content-Type": types[path.extname(file)] || "application/octet-stream" });
    fs.createReadStream(file).pipe(res);
  });
  return new Promise(ok => server.listen(0, "127.0.0.1", () => ok(server)));
}

// Two frames after a change, so every part has drawn it at least once.
const settle = page => page.evaluate(() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok))));

async function run() {
  const { site, three } = buildSite();
  const server = await serve(site), base = `http://127.0.0.1:${server.address().port}/index.html`;
  const browser = await chromium.launch({ args: ["--use-gl=swiftshader", "--enable-unsafe-swiftshader"] });
  const modes = [["full", "?strict"], ["detail=low", "?strict&detail=low"]];
  for (const [label, query] of QUICK ? modes.slice(0, 1) : modes) {
    console.log(`\n== ${label} (${query})`);
    const page = await browser.newPage({ viewport: { width: 1000, height: 700 } });
    const errors = [];
    page.on("pageerror", e => errors.push("page error: " + e.message));
    page.on("console", m => {
      const t = m.text();
      if (/GL Driver|Sound not loaded|Failed to load resource/.test(t)) return;   // noise, or a sound file that is not there
      if (m.type() === "error") errors.push("console error: " + t);
      else if (m.type() === "warning") warnings.push(`${label}: ${t.slice(0, 200)}`);
    });
    await page.route("**/three.min.js", r => r.fulfill({ path: three, contentType: "application/javascript" }));
    const t0 = Date.now();
    await page.goto(base + query);
    try {                                                      // ready, or showing its "could not load" message (which links the 2D map)
      await page.waitForFunction(() => (window.tinyBrisbane && window.tinyBrisbane.health) || document.querySelector('#msg a[href*="preview"]'), null, { timeout: 240000 });
      if (!(await page.evaluate(() => !!(window.tinyBrisbane && window.tinyBrisbane.health)))) throw new Error("failed");
    }
    catch (e) {                                                // with ?strict, a part that breaks stops the page: say which
      const msg = await page.$eval("#msg", el => el.innerText).catch(() => "");
      fail(`${label}: the page did not finish loading${msg ? ": " + msg.split("\n")[0] : ""}`);
      errors.forEach(e => fail(`${label}: ${e}`)); warnings.filter(w => w.startsWith(label)).forEach(w => console.log("  " + w));
      await page.close(); continue;
    }
    console.log(`  loaded in ${((Date.now() - t0) / 1000).toFixed(0)} s`);
    await settle(page);
    const h = await page.evaluate(() => window.tinyBrisbane.health());
    for (const name of h.missing) fail(`${label}: missing: ${name}`);
    for (const [name, err] of Object.entries(h.broken)) fail(`${label}: broken: ${name}: ${err.split("\n")[0]}`);
    console.log("  parts: " + Object.entries(h.parts).map(([k, v]) => `${k} ${v}`).join(", "));
    // A day at a few places: every part's update runs at every hour without an error.
    const places = QUICK || label !== "full" ? ["city", "Ekka"] : ["city", "Ekka", "King George Square rally", "bin trucks", "airport"];
    const step = QUICK || label !== "full" ? 6 : 3;
    for (const place of places) {
      for (let hour = 0; hour < 24; hour += step) {
        const ok = await page.evaluate(([p, hr]) => { const tb = window.tinyBrisbane; if (!tb.goto(p)) return false; tb.clock.t = hr * 3600; tb.invalidate(); return true; }, [place, hour]);
        if (!ok) { if (label === "full") warn(`no view called "${place}"`); break; }
        await settle(page);
      }
    }
    const draws = await page.evaluate(async () => { const tb = window.tinyBrisbane; tb.goto("city"); await new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok))); return tb.renderer.info.render.calls; });
    console.log(`  through the day at ${places.length} places; ${draws} draw calls over the city at noon`);
    // Pictures of every named view, from the full app only.
    if (label === "full" && WANT_VIEWS !== "none") {
      const shots = path.join(OUT, "shots"); fs.mkdirSync(shots, { recursive: true });
      const all = await page.evaluate(() => window.tinyBrisbane.VIEWS), names = WANT_VIEWS === "all" ? all : WANT_VIEWS.split(",");
      await page.addStyleTag({ content: "#bar, #wx { display: none !important; }" });   // the controls and plaques would cover the bottom of every picture
      for (const name of names) {
        if (!all.includes(name)) { fail(`no view called "${name}"`); continue; }
        const at = await page.evaluate(n => window.tinyBrisbane.goto(n), name);
        if (!at) { warn(`view "${name}" has nothing to show (is its data baked?)`); continue; }
        await page.waitForTimeout(1500);                           // let the crowds walk in and the shadows catch up
        const file = path.join(shots, name.replace(/[^a-z0-9]+/gi, "-").toLowerCase() + ".png");
        await page.screenshot({ path: file });
      }
      // And all of them on one sheet, to look over in one go.
      const saved = names.map(n => n.replace(/[^a-z0-9]+/gi, "-").toLowerCase()).filter(f => fs.existsSync(path.join(shots, f + ".png")));
      fs.writeFileSync(path.join(shots, "sheet.html"), `<!doctype html><body style="margin:0;background:#fff;font:600 13px system-ui;display:grid;grid-template-columns:repeat(4,300px)">` +
        saved.map(f => `<figure style="margin:2px"><img src="${f}.png" style="width:296px;display:block"><figcaption>${f}</figcaption></figure>`).join("") + "</body>");
      const sheet = await browser.newPage({ viewport: { width: 1200, height: 400 } });
      await sheet.goto("file://" + path.join(shots, "sheet.html")); await sheet.screenshot({ path: path.join(shots, "sheet.png"), fullPage: true }); await sheet.close();
      console.log(`  ${saved.length} views saved in ${shots}, all of them on ${path.join(shots, "sheet.png")}`);
    }
    const seen = new Map(); for (const e of errors) seen.set(e, (seen.get(e) || 0) + 1);   // the same error every frame is one failure
    for (const [e, n] of seen) fail(`${label}: ${e}${n > 1 ? ` (${n} times)` : ""}`);
    await page.close();
  }
  await browser.close(); server.close();
  console.log(`\n${failures.length ? "FAILED" : "PASSED"}: ${failures.length} failures, ${warnings.length} warnings`);
  if (warnings.length) console.log(warnings.map(w => "  warn " + w).join("\n"));
  process.exit(failures.length ? 1 : 0);
}
run().catch(e => { console.error(e); process.exit(1); });
