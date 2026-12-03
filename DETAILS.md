# Little Brisbane: the details

## How it is made

- Python scripts (`fetch_*.py`, `bake*.py`) download OpenStreetMap, Overture Maps, Translink's timetable and
  Brisbane City Council's open data, and bake them into three compact JSON files: the map, the timetable and
  the floods.
- `app.html` is the whole app: one file of plain JavaScript with [three.js](https://threejs.org/) (r128), no
  build step and no framework. Every house, tree, person and vehicle is built in the browser from the baked data.
- A GitHub Actions workflow bakes the data, packs it into the page and publishes the site to GitHub Pages.
- Nothing needs to stay current. The data is only downloaded again when someone asks for it (a manual run of
  the bake workflow with "refresh" ticked).

## What is in it

- Timetable: ferries, trains, buses and Brisbane Metro run to the Translink timetable for an ordinary
  Wednesday. The clock runs in real time; scrub it or pause it.
- Light: the sun follows its real path, with night lights after dark; place labels; raised bridges and a
  Story Bridge model; decorative cars and walkers.
- The flood: every afternoon the storm brings one. From a quarter to four the water fills Brisbane City
  Council's mapped outline of the February 2022 flood (the widest of the three it has mapped: 1974, 2011
  and 2022), rising lowest ground first; it is all the way up an hour later and drains away between 5:30
  and 6 pm. A picture of what happened, not a flood model, and the timing is invented. While the water is
  up, every person and animal wears a red and white flotation ring and tinnies and stand-up
  paddleboards wander the floodwater, turning at its edges (invented, for fun).
- Greater Brisbane: the map runs from Mt Coot-tha to the Port of Brisbane and from the
  airport to Toohey Forest, about 29 km by 27 km.
- Planes and ships: decoration on the real runways and the real lower river.
- Trees and traffic lights: individually mapped trees (OpenStreetMap, plus the council's
  Sherwood Arboretum collection) with their species where recorded; eucalypt bush, mangrove wetland
  and mixed park planting elsewhere, placed at random, with Illawarra flame trees (in scarlet flower in
  November) in the parks, frangipani in the back yards and beds of Lomandra just inside park edges.
  Lily pads, water lilies and turtles (invented) on the lakes, ponds and reservoirs. Lights stand at the real signalled
  intersections with invented timing, and the decorative cars obey them.
- Paths and models: off-road footpaths (grey) and cycleways (blue) from OpenStreetMap,
  with walkers and cyclists on them. Cars, people and cyclists are proper little models, and trees
  grow trunks, limbs and clumps of leaves when you zoom in. `?detail=low` goes back to plain shapes.
- Every house: buildings OpenStreetMap lacks are added from Overture Maps (Microsoft and
  Esri Community Maps footprints), about 343,000 buildings in all. Small ones are drawn as copies
  of one pitched-roof house, built a square kilometre at a time as they come into view.
  Kerbside footpaths are included too.
- Terrain: the whole model sits on a smoothed ground surface from open elevation tiles.
  Parks and water are cut to lie exactly on it; roads, buildings, trees and vehicles take their
  height from it. `?terrain=off` flattens it again.
- Storybook style: a soft pastel palette, rounder trees, windows on larger buildings,
  two-colour houses that become little Queenslanders up close, and modelled ferries, trains and Metro.
- Sights and local life: the Wheel of Brisbane, swimmers at Streets Beach, the Grand Arbour's
  bougainvillea arches along its real walk, the Milton brewery (its mapped tanks drawn round), Stefan's Needle, Kangaroo Point cliffs with climbers, cricket on the real cricket grounds,
  anglers on the piers, dogs in the council's off-leash areas, wheelie bins out on the council's
  collection days, bull sharks, water dragons that waddle with a swinging tail, magpies that
  forage and (in swooping season) chase cyclists with cable-tied helmets, kookaburras laughing from
  low branches at dawn and dusk, possums out from dusk to dawn up in the park and backyard trees and
  walking the wires between the street poles, a State of Origin match
  (Queensland against New South Wales) under lights at Suncorp Stadium, and Riverfire every evening from 6:30 pm for half an hour, with fireworks and a low
  C-17 flying up and down the river the whole time. Public art (OpenStreetMap, council data and Wikipedia's list) and heritage places
  (Wikipedia's Heritage of Brisbane category) are marked.
- More local life: soccer, tennis and lawn bowls on the real pitches, courts and greens
  (OpenStreetMap; juniors after school, tennis early and late, bowls in whites by day and barefoot
  in the evening), kids on the real playgrounds and sausage sizzles at the real park barbecues;
  a neon POKIES sign at the kerb outside every pub OpenStreetMap knows of (real pubs, invented signs);
  golf courses drawn from OpenStreetMap (fairways, greens, tees, bunkers and the flags at the mapped pins), with
  invented groups of two to four playing every mapped hole from 6 am until about 6:30 pm, teeing off, walking up the
  fairway with their bags and putting out, and heading in when the storm comes;
  the BRISBANE sign where OpenStreetMap has it beside QPAC, lit in colour at night; Watermark
  (Richard Tipping, 2000), the word FLOOD in red letters half sunk in the ground by the Brisbane Powerhouse; The World Turns
  (Michael Parekowhai, 2011), the bronze elephant upside down against a rock outside GOMA (shaped after a photo); sunbathers on towels on
  the sand at Streets Beach from 8 am, packed up for the storm (invented); an
  evening gig at the Riverstage, a lunchtime rally in King George Square (invented slogans) and the
  Ekka at the Showgrounds (rides, stalls and crowds; really held in August). Overhead, a rescue
  helicopter to the Royal Brisbane and Women's Hospital, a police helicopter (with a searchlight
  at night), a river sightseeing flight, light aircraft at Archerfield, jets climbing out over the
  city and flocks of ibises, lorikeets and pelicans. Bin trucks work the streets of the suburbs whose
  collection day is Wednesday, until noon, and a few walkers are blue or red heelers on their hind
  legs. All the people, games, events, aircraft and trucks are invented.
- One day on a loop: the model lives the same day whatever the date, a Wednesday in early
  November (sun path, bin calendar, jacarandas and poincianas in flower, magpies swooping). There is no live
  weather: an afternoon storm line crosses from the west at about 3:30 pm, with
  rain streaks drawn on the graphics card, lightning, umbrellas up, and roads that stay wet and
  shiny into the evening.
- Flying foxes: a loose flock of three hundred and twenty leaves each of five camps (Indooroopilly Island, UQ at St Lucia, the City Botanic
  Gardens, Sherwood Arboretum and Toohey Forest) from half past five, a few minutes apart (before sunset, for the look of it),
  and heads off its own way to feed, returning before dawn. The real camps hold thousands; which way each flock goes is invented. A GPU flocking simulation: each bat keeps to
  its place in the flock, matches its neighbours' heading (from a grid every bat is splatted into each
  frame) and spreads out of a crush. Needs WebGL 2 with float render targets.
- Water: the river reflects the city, bridges and fireworks, but not the boats (the scene drawn mirrored
  into a half-size picture; `?reflect=off` turns it off), takes the sunset's colour, and CityCats
  leave foam wakes. It is a muddy brown-green, as the real river is. Kayakers and people in tinnies
  work up and down the river through the day, single scullers from first light until 8 am (kayaks,
  sculls and the rowing eights keep to the edges, just clear of the low-tide mud), and stand-up paddleboarders circle on Enoggera
  Reservoir and the other water bodies over six hectares. Invented.
- Tide: the river and its creeks rise and fall twice a day. As the tide goes out, a strip of
  wet mud shows along the banks (wider where the land behind is low, narrow under steep banks) and
  is covered again as it comes in. The water itself stays put; the mud is drawn over its edge. The
  tide times and heights are a stand-in, not the real predictions for the model's day, and
  the width of the mud is invented.
- Sound (off until the Sound button): magpies at dawn, kookaburras at dawn and dusk, crows through the day, cicadas
  in the heat of the day, flying foxes at the roost, a mower in whichever backyard is being mown, rain, and thunder delayed by distance. Real
  recordings from Wikimedia Commons (the flying foxes, a Torresian crow and an Australian raven from xeno-canto, and the stadium cheer from Pixabay), fetched and prepared by `fetch_sounds.py` during the bake
  (cached; credits in `sounds/CREDITS.md` on the site), placed in 3D with the Web Audio API so they
  swell as you zoom in. The club music, the rock band at the Riverstage in the evening, the crowds at
  Suncorp Stadium and the Gabba (a murmur that roars when the home side scores), the leaf blowers, the engine of whatever you are driving (the rest of the traffic is silent) and the bells that passing cyclists and scooter
  riders ring now and then are synthesised in the browser.
  Add `?mixer` to the address for a slider per kind of sound and a "drop off" slider for how quickly sounds fade away
  from where they are made; Copy gives the numbers to paste into `MIX` and `DROP_OFF` in `app.html`.
  It also shows a sound test card: a button for each sound plays it in front of you at any hour and anywhere
  (a recording plays its next file each time; the loops run for five seconds).
- Nightlife: from 7 pm the Valley's entertainment heart (the council's "Valley heart" precinct,
  its footpaths, lanes and malls) and Boundary Street in West End fill with dancers, a few fights and,
  later, people lying on the footpath, with the windows around them flashing in colour on the beat and music you hear only when you are
  close. Invented crowds in real places.
- Buildings by kind: the bake gives every small building a use (house, flats, shop, works,
  church, school, shed; from OpenStreetMap and Overture tags, or by size) and the City Plan character
  overlay it stands in (traditional building character areas, pre-1911 sites, commercial character
  buildings). L- and T-shaped footprints become a main block and up to two wings. Queenslanders on
  stumps only in the character areas, brick and tile elsewhere, shopfronts with awnings, warehouses,
  churches and sheds, each facing the nearest street, in pastel versions of real-world colours.
- Sport and the river: the Brisbane Lions against Collingwood at the Gabba (an AFL game with
  kicks, marks, goals and behinds, and a board in goals and behinds), the State of Origin board fixed
  on legs at the end of Suncorp Stadium, dinghy regattas off three sailing clubs (South Brisbane,
  Bulimba, Chelmer) through the day, and rowing eights with coaches' tinnies at dawn between Toowong
  and St Lucia. Invented games and races at real places.
- Cranes: tower cranes at hand-picked building sites (Cross River Rail, Queen's Wharf, the
  Olympic venues, the inner suburbs), slewing, trolleying and lifting, with red lights on top.
- Backyard lawns: a striped lawn behind each house whose yard has room (stepped back until it
  meets a neighbour, a road or water), and someone mowing about one in twelve through the day, one
  hand on the mower and a tinnie in the other.
- Crows and leaf blowers: Torresian crows forage in the parks and lawns by day with the ibises
  and magpies, stopping to caw; about one house in twelve has a driveway, and through the day (as often and
  at the same hours as the mowers) someone is out on it with a leaf blower (earmuffs, tinnie, leaves into
  the street), heard from the nearest one. Invented, at real houses.
- Turkey mounds: beside about one bush tree in forty, a brush turkey rakes the leaf litter into a
  mound three or four metres across, kicking it up behind it from the rim or from on top of the heap, one
  turkey to a mound as in life. Invented and placed by rule.
- Walkers in the rain hold an umbrella in their free hand and keep sipping; cyclists and scooter
  riders sip too.
- About one cyclist in six rides a blue longtail cargo bike with two kids sitting up on the deck behind,
  inside a rail, the front one holding on round the rider's waist and the back one waving now and then; the rider
  keeps both hands on the bars and has no tinnie. Invented.
- Share e-scooters lie on their sides beside inner-city footpaths, and a few are in the river.
- Emergency vehicles: police cars, ambulances and fire engines among the traffic, lights flashing;
  they run red lights and drive faster. Generic liveries, no badges or lettering.
- Polish (see `POLISH.md`): a loading screen that draws the river while the model builds.
  Wheelie bins stand at the kerb; Queenslander verandahs and shop awnings stay inside their outlines; the
  camera rises over towers and hills instead of passing through them; no timber poles in the city centre or
  South Bank; soft pools of lamplight; lights, crowds, boats and mowers come and go a few at a time instead
  of on the hour; shadows swing from sun to moon through twilight; softer light at midday; faded shopfront
  colours; distance haze. Full stadiums at Suncorp and the Gabba with Mexican waves, now and then a bin knocked
  over with an ibis in it, and a timber plinth with a brass plaque naming the model and its maker (all invented). The clipboard button opens a guide to thirty things to find,
  ticked off as you zoom in on them and kept on the device. Each has its own distance: the camera has to be within a few hundred
  metres of the small things (250 m for a bin chicken), 900 m of most landmarks and 2.5 km of the masts on Mt Coot-tha, with the thing near the middle of the screen.
- Taking control: tap a walker (a pig in blue or a heeler among them), a car, a police car, ambulance or fire engine, a cyclist, a scooter, a dog, a koala or one of
  the ibises, brush turkeys, water dragons, magpies, kookaburras, possums and crows to follow it as it goes about
  its business (it has to be close enough to make out: within about 450 m for a walker, 1.5 km for a bus, and not far beyond what the camera is looking at; while following, drag to circle round it and pinch or scroll to zoom, and the camera stays where you leave it); press a movement key (the arrow keys or WASD, or the pad on screen; on a touch screen, the steering stick on the left or the Go and Brake pedals on the right; for what flies, push the stick up to climb and down to come down) to take it over and steer it yourself. It can go anywhere outdoors and dry, up the ramps and over the bridges;
  Space flies the magpies, kookaburras and crows over the rooftops. The bar shows its name and the controls; a blue cone hangs over whatever is being followed and turns red once it is being steered. The cross hands it back: a vehicle near a road
  rejoins the traffic (or stays parked where it was left), a walker carries on along the nearest footpath (or stands
  where it was left), a bird finds the nearest tree, and a dog or koala potters
  about where it was let go. Buses, ferries, trains and the Metro can be taken off the timetable too, and go back
  on it when let go; so can the container ships on their run. Boats (ferries, ships, kayaks, sculls, tinnies,
  paddleboards, sailing dinghies and rowing eights) keep to the water, and a small boat let go drifts where it was
  left. Trains and the Metro keep to their rails: Up and Down go and stop, and Left or Right picks the way at the
  next junction; at the end of a line they carry on along any line that does, or stop at the buffers.
  Airliners (landing, taking off, parked or climbing away over the city), the light aircraft at Archerfield and
  the helicopters fly too: Space climbs and Shift comes down, and otherwise they hold their height. A plane needs
  speed to lift off and sinks if it gets too slow; a helicopter can hover. A parked airliner taken out stays wherever
  it is let go.
- Parked planes: airliners stand at the gates on the real aprons at Brisbane Airport, nose in to the nearest terminal
  or hangar. The aprons are from OpenStreetMap; the stands are placed by rule, not the real ones, and the planes are
  invented.
- Sky and night: a sky over the model, seen when you tilt down to the horizon. Pale blue by day with a few
  clouds; at sunset a deep orange band on the horizon to the west, gold toward the sun, the clouds left by the storm
  lit orange, pink and then purple from underneath, a pink band low in the east, and the whole city tinted pink in
  the afterglow; then stars, with the Southern Cross and the Pointers at their real positions over Brisbane for the
  model's day and hour. The clouds are invented. The Story Bridge is lit maroon (it is State of Origin night) and
  the Wheel glows in slowly changing colours after dark; the roads glow less at night so the windows and street
  lights carry the scene.
- Streets and services: grey roads with white lines, street lights and timber power poles
  along the streets, real transmission lines and towers, and every bus route on the timetable.
- Bridges and junctions: roads and tracks are cut at every junction in the bake (keeping
  OpenStreetMap's `layer` tag), so cars turn wherever roads meet instead of vanishing, and turn
  around at dead ends. The app then works out every bridge's height at once: decks meet where they
  join, the higher layer passes over the lower with room for a toy train underneath, river crossings
  clear the water, and the roads and tracks leading on climb on embankments at a steady grade.
  Trains, Metro and buses take their height from the mapped line they run along, so a bus under a
  flyover stays on the street, and they vanish only in tunnels and under roofs. The heights are
  invented (OpenStreetMap says which way goes over which, not how high); the order is real.
- Mullets: every person in the model has one, under any hat or helmet. Invented, mostly.
- Koalas sit in the fork of about one eucalypt in twelve, seen close up. Placed by rule, not from sightings.
- Local legends: giants (the Nephilim of campus legend) at the university's Great Court in the small hours, a
  succulent Chinese meal on Duncan Street, a strawberry sundae at the showgrounds, a line of climbers on the
  Story Bridge, the television masts on Mt Coot-tha (positions approximate), and a few walkers who are pigs
  in blue, after the song "Pig City". Places, creatures and props only: no real person is drawn.
- Hungry Jack's in the Queen Street Mall, by the corner of Albert Street, with a knot of goths in black
  hanging about round the corner of it at every hour. The shopfront is drawn onto whichever building stands
  there and its exact spot is approximate; the goths are invented.

## Address switches

Add these to the address, for example `https://ljowen.github.io/Little-Brisbane/?detail=low`.

| Switch | What it does |
| --- | --- |
| `?detail=low` | Plain shapes instead of the little models. Much lighter. |
| `?stats` | Shows the time per frame. |
| `?touch` | The touch screen's steering stick and pedals, with a mouse too. |
| `?mixer` | A slider for each kind of sound, and a sound test card. |
| `?rain` | The storm all day. |
| `?spotting` | A panel that goes to each thing in the spotter's guide at an hour it is out, to check the list can be finished. |
| `?tiltshift=on` | The original tilt-shift blur. |
| `?trees=off`, `?houses=off`, `?yards=off`, `?terrain=off`, `?reflect=off` | Leave a part out, for testing speed. |

## Run it yourself

Needs Python 3.9 or later, and ffmpeg for the sounds.

    pip install shapely osmium numpy pillow overturemaps
    python3 fetch_pbf.py              # downloads a regional OpenStreetMap extract and reads it into data/raw/
    python3 fetch_overture.py         # optional: the houses OpenStreetMap lacks
    python3 fetch_council_trees.py    # optional, like the next three: council and Wikipedia extras
    python3 fetch_council_extras.py
    python3 fetch_art.py
    python3 fetch_heritage.py
    python3 bake.py                   # writes data/tiny_brisbane.json and prints sizes
    python3 bake_gtfs.py              # the timetable: data/tiny_transit.json
    python3 bake_flood.py             # the floods and the terrain: data/tiny_flood.json
    python3 fetch_sounds.py           # optional: the sound recordings, into sounds/
    python3 -m http.server            # then open http://localhost:8000/app.html

`preview.html` is a flat 2D viewer for the baked map, handy for checking a bake. Until you run the bake it
shows `data/test_map.json`, which is made-up test data (a straight river and random buildings), not Brisbane.

To bake on GitHub instead, fork the repository, set Settings > Pages > Source to "GitHub Actions" and run the
"Bake map" workflow from the Actions tab. Each run puts the baked files and logs on a branch called `baked`
and publishes the site.

To check a change, `node tests/smoke.js --out <folder>` loads the app in headless Chromium and photographs
every named view (it needs Playwright).

## Files

| File | Job |
| --- | --- |
| `config.py` | The box, tolerances, size budget. Change the area here. |
| `fetch_pbf.py` | Reads one regional OpenStreetMap extract (BBBike) into cached layers. Used for the big map. |
| `fetch_overture.py` | Fetches the buildings OpenStreetMap is missing from Overture Maps. |
| `fetch_council_extras.py` | Council bin collection days and dog off-leash areas. |
| `fetch_art.py` | Wikipedia's list of public art and the council's public art dataset. |
| `fetch_heritage.py` | Heritage places with coordinates from Wikipedia's Heritage of Brisbane category. |
| `fetch_council_trees.py` | Fetches the council's tree-by-tree botanic collection records. |
| `fetch_osm.py` | The older Overpass download. Still works for a small box. |
| `fetch_sounds.py` | Downloads the sound recordings and prepares them for the web (`sounds/`, with `CREDITS.md`). |
| `bake.py` | Clip, simplify, project to metres, pack as integers. Format is documented at the top. |
| `preview.html` | 2D canvas viewer for the baked file. |
| `app.html` | The 3D diorama (three.js r128 from cdnjs). |
| `bake_gtfs.py` | Turns the Translink GTFS timetable into vehicle paths and timings (`data/tiny_transit.json`). |
| `bake_flood.py` | Rasterises the council's historic flood outlines and open terrain tiles onto a 20 m grid (`data/tiny_flood.json`). |
| `build_preview.py` | Packs the app and the baked data into one HTML file in `dist/`. |
| `.github/workflows/bake.yml` | Runs fetch, bake and pack on GitHub Actions, and publishes the site. |
| `tests/test_bake.py` | Checks on made-up data. Run after changing `bake.py`. |
| `tests/test_gtfs.py` | The same for `bake_gtfs.py`. |
| `tests/check_baked.py` | Compares a bake with the last one and flags layers that went missing, emptied or shrank. The bake workflow runs it. |
| `tests/smoke.js` | Loads the app in headless Chromium with `?strict`: fails on errors or a broken or missing part (`tinyBrisbane.health()`), runs the clock through the day, and photographs every named view (`tinyBrisbane.goto()`). `node tests/smoke.js --out <folder>`. |
