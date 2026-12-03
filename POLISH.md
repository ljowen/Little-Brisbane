# Polish list

A working list, kept as it was written. Some of what is marked done was simplified away again later (the
Brisbane facts on the loading screen, the plaque on tapping anything, the About text), and some of what is
marked open has since been built (possums on the wires, a link to a view). The README says what is in the
model now.

Ideas for making Little Brisbane feel finished and lovingly made: jank to fix, finish, juice, events and easter
eggs. Drawn from a read through `app.html` and about 25 screenshots (day, dusk, night, storm, phone size).

Effort: **S** = under half a day, **M** = a day or two, **L** = more. Impact is out of three stars.
Each table is ordered best value first. Anything invented gets described as invented in the About text and
the README, as usual. **Done** marks what has been built; the notes under each section say how, and what
turned up along the way.

## 1. Jank to fix first

| # | What you see | Fix | Effort | Impact | Status |
|---|---|---|---|---|---|
| 1 | Wheelie bins (and likely front steps and fence posts) on the road | Place from the kerb, not the house | S | ★★★ | **Done** |
| 2 | Tapping a bus shows "undefined 385 to …" | Add `bus: "Bus"` to `MODE` | S | ★★ | **Done** |
| 3 | Camera goes inside towers and under hills at close zoom | Push the camera out or up when it is inside a footprint or below ground | M | ★★★ | **Done** |
| 4 | A conifer growing out of a backyard pool; canopies through roofs and power lines | Test yard trees against the same house's pool, clothesline and lawn; shrink a canopy that reaches a roof | S–M | ★★ | **Done** |
| 5 | Timber power poles through South Bank Parklands; shop awnings over the carriageway | Skip poles on park paths; clip awning depth to the footpath | S | ★★ | **Done** |
| 6 | Street-lamp light is a hard-edged disc, cut in half on slopes | Soft radial falloff, tilted to the ground | S | ★★ | **Done** |
| 7 | 19 MB re-downloaded every visit (`cache: "no-store"` on all three files) | Let the browser cache and revalidate | S | ★★★ | **Done** |
| 8 | "Building the model…" on a frozen page for seconds | Staged build with a drawn loading screen (see 3.1) | M | ★★★ | **Done** |
| 9 | 7:00 pm: half the house windows and the party crowd switch on in one frame; fights at 9:30; boats and mowers on hour edges | Ramp over 20–40 model minutes; stagger per house | S | ★★ | **Done** |
| 10 | Dusk: shadows flip from sun to moon in one frame | Fade shadow strength through zero at the swap | S | ★★ | **Done** |
| 11 | Cars, walkers and birds appear inside the view; each layer ends in a visible ring | Spawn at the rim or off-screen; fade the rings by distance | M | ★★ | **Done** |
| 12 | Houses and trees swap by whole squares; trees build in one frame | Budget by milliseconds; cross-fade or scale up over 300 ms | M | ★★ | |
| 13 | Walkers through every pole (5.2 m against 5.6 m); scooters through walkers; cars stacked at red lights on short blocks | Separate the lanes; carry the queue back into the previous block | M | ★★ | |
| 14 | Riverfire keeps going if you scrub to noon; sport runs at every hour and scores never reset | Tie both to `clock.t` | S–M | ★★ | |
| 15 | Labels flicker while panning, slide under the bottom bar, and stay cream at night on a light-mode phone | Hysteresis and fade; cull against the bar; follow the model's night | M | ★★ | **Done** |
| 16 | Pinch also tilts; no inertia; Reset cuts instantly | One gesture at a time; glide; ease the camera | M | ★★★ | **Done** |
| 17 | Stutter while panning (4096² shadow pass repeated, full resolution always) | Smaller shadow map on phones; defer until the gesture ends; drop resolution when frames run long | M | ★★ | **Done** |
| 18 | Trains off their track when lanes clash; vehicles hop sideways at corners | Cap the side offset; smooth the normal | M | ★ | |

Notes on section 1:
- 1: the bins stand on the verge just back from the kerb, turned to the street and a little askew. The cream posts
  and tan boxes in the road were the Queenslanders' verandah posts and steps: the verandah roof was wound facing
  down, so it vanished from above, and the verandah reached past the mapped outline. Both fixed.
- 3: the camera rises over towers (a new index of buildings 8 m and up) and over hills in its line of sight, and
  settles back once clear. On a steep hillside at the closest zoom this gives a steep look down; pulling the camera
  in instead might suit those spots better.
- 5: no timber poles within 1.4 km of the city centre (South Bank included). The Valley keeps its poles.
- 8: the loading screen draws the river from the baked line with a CityCat on it, says what is being built and
  how much has arrived, and shows a Brisbane fact at a time.
- 9: house lights go on one by one from 4:30 pm; the Valley crowd builds from nobody at 7 pm; fights arrive from
  9:30 a few at a time; each boat, paddleboarder and mower keeps its own hours.

- 11: traffic that wanders out of range comes back at the rim of the view, wildlife finds its next tree out there
  too, and everything new grows in over half a second. Lamp pools fade toward the edge of the lit patch. Other
  layers (boats, regattas, mowers) still have hard edges to their range.
- 15: labels fade, prefer the ones already showing, use their measured width, keep clear of the controls, and turn
  dark at night.
- 16: two fingers either pinch (zoom, twist and drag about the fingers) or tilt, decided at the start; flicks glide;
  Reset glides home; the mouse wheel zooms about the pointer.
- 17: a 2048 shadow map on phones, no shadow redraws while a finger is down or the view is gliding, and the
  resolution steps down when frames run slow for a few seconds (to one pixel a point at least) and back up when
  they are quick. Not yet tried on a real phone.

## 2. Look and finish

| # | What | Effort | Impact | Status |
|---|---|---|---|---|
| 1 | **Mid-afternoon washes out.** Sunlit ground and roofs clip to white at 3 pm; big roofs are blank white slabs. Pull the exposure down and give large roofs plant, skylights or a tint. | S | ★★★ | **Done** |
| 2 | **Shop roofs are hot pink, teal and orange** against a pastel city. Bring them into the palette. | S | ★★ | **Done** |
| 3 | **Empty stadiums.** Suncorp at night has floodlights and players but bare brown stands. Add a maroon and blue crowd, a wave and a roar on a try. | M | ★★★ | **Done** |
| 4 | **Mt Coot-tha looks like a golf course**: flat lime green with a tree every 50 m. Denser, darker bush with a few grass trees. | M | ★★★ | |
| 5 | **A model on a table.** Zoomed out it is a flat tile on a gradient. Give it a timber edge, a soil cross-section and a small brass plaque. | M | ★★★ | **Done** |
| 6 | **Distance haze and a real sky**: soft horizon, a few clouds, stars and the Southern Cross when you tilt up at night. | M | ★★★ | **Done** |
| 7 | **Sunset river** is a flat salmon sheet. Add a glitter path toward the sun. | S–M | ★★ | |
| 8 | **Night roads** read as solid tan ribbons from afar. Dim them so the lit windows carry the scene. | S | ★★ | **Done** |
| 9 | **Phone layout.** The bar and cards cover about a third of the screen. Fold the secondary chips behind a "More". | M | ★★ | |
| 10 | **Share card and icon.** No preview image, description or home-screen icon. | S | ★★ | |

Notes on section 2:
- 1: around midday the light eases off; clipped pixels in the home view went from about 11% to under 1%.
- 3: spectators stand on the stadiums' own stepped terraces (from the baked building pieces), in home and away
  colours, with a Mexican wave now and then and the home crowd jumping when Queensland or the Lions score.
- 5: a timber plinth with a moulded lip and a brass plaque. Zoomed far out, the water now shows the sky instead of a
  stale reflection (it had gone black or grey).
- 6: distance haze in the sky's colour, which also hides the far edge of the view. Stars and clouds are still to do.

## 3. Juice

| # | What | Effort | Impact | Status |
|---|---|---|---|---|
| 1 | **Loading screen that draws the river**, with a rotating line of Brisbane trivia, then a slow descent into the city | M | ★★★ | **Done** |
| 2 | **Tap anything for a plaque.** Tree species are already in the data; add house kind, heritage place and bridge name. | M | ★★★ | **Done** |
| 3 | **Spotter's guide**: 20 things to find, ticked off as you find them, remembered on the device | M | ★★★ | **Done** |
| 4 | **Link to a view**: the address remembers place and time, so people can send "look at this" | S | ★★★ | |
| 5 | **Small sounds up close**: the pedestrian-crossing tick, the City Hall chime on the hour, a ferry horn | S–M | ★★ | |
| 6 | **Tap reactions**: the Wheel spins up, a magpie swoops, City Hall chimes | S | ★★ | |
| 7 | **Jacaranda and poinciana petals** drifting down and carpeting the ground under each tree | S–M | ★★★ | |
| 8 | **Storm extras**: green-tinged sky ahead of the front, a block of windows flickering at a close strike, a rainbow in the east afterwards, steam off the roads | M | ★★★ | |
| 9 | **Dawn mist** lying in the river valley and burning off by 7 | M | ★★ | |

Notes on section 3:
- 2: the plaque names the labelled place nearest the finger, else what the tap lands on: a tower and its rough
  height, a house by kind (Queenslander, brick and tile, shop, church and so on) and its character overlay, a mapped
  tree, the river, or a street, with the suburb and its bin day. The map has no street names, so streets are
  described, not named.
- 3: twenty things, each with a hint; zoom in on one near the middle of the screen to tick it off. Five move
  (a ferry, a bin chicken, a mower, the flying foxes, Riverfire); the rest are fixed places.

## 4. Events through the day

All hang off `clock.t`.

| # | When | What | Effort | Impact | Status |
|---|---|---|---|---|---|
| 1 | Morning | **The bin truck** works up bin-day streets; bins are left askew, one tipped over. Pairs with the kerb fix. | M | ★★★ | **Done** |
| 2 | All day | **Ibis** on the bins and at South Bank; **brush turkeys** raking mulch over footpaths | M | ★★★ | **Done** |
| 3 | Dusk | **Lorikeets** screaming into street trees to roost, with sound | M | ★★★ | Partly |
| 4 | 8 am–6 pm | **Wednesday market at Reddacliff Place**, which is held on Wednesdays, the model's own day | S | ★★ | |
| 5 | 3 pm | **School's out**: wide-brim hats, a crossing supervisor, flashing 40 signs, just ahead of the storm | M | ★★ | |
| 6 | Night | **Possums walking the power lines**; **curlews** frozen in car parks, wailing | S–M | ★★★ | |
| 7 | After rain | **Cane toads and geckos** under the street lights | S | ★★ | |
| 8 | Dawn | **Hot-air balloons** drifting over the western suburbs | S | ★★ | |
| 9 | Night | **Story Bridge lit maroon**, the Wheel lit, a beam sweeping from Stefan's Needle | S | ★★★ | **Done** |
| 10 | Afternoon | **Backyard cricket** with a wheelie bin for stumps; sprinklers; washing snatched off the line when the storm hits | M | ★★ | |
| 11 | Flood, back to Dry | **The Mud Army**: people in gumboots with brooms for a minute after the 2011 water goes | M | ★★★ | **Done** |
| 12 | Midday | **Paddle-wheeler** on a lunch cruise from Eagle Street | M | ★★ | |

Notes on section 4:
- 1: another session added bin trucks that work Wednesday's suburbs until noon, tipping each bin with an arm.
  This one added the knocked-over bins.
- 2: ibises forage in the parks and fly over in flocks (another session); about one house in thirty with bins
  out has a bin knocked over with an ibis's head in it. Brush turkeys were already there.
- 3: lorikeet flocks fly over (another session); roosting in street trees at dusk, with sound, is still to do.

## 5. Easter eggs

| # | What | Effort | Impact | Status |
|---|---|---|---|---|
| 1 | **Spook Hill** at Toowong Cemetery: at night, one car rolls uphill | S | ★★ | |
| 2 | **Street names**: a label noting the CBD's queens run one way and kings the other | S | ★★ | |
| 3 | **"No daylight saving: it fades the curtains"**, shown at the 4:45 am sunrise | S | ★★ | |
| 4 | **"Wednesday again"**: at the midnight wrap, the same newspaper lands on the same lawns | S | ★★ | |
| 5 | **A carpet python** asleep on a roof in the western suburbs, a possum keeping its distance | S | ★★ | |
| 6 | **Go-Between Bridge**: a label saying it is named after the band | S | ★ | |
| 7 | **The 2011 Riverwalk**: in the 2011 flood, a section of floating walkway heads downstream with a tug steering it | M | ★★★ | |
| 8 | **Hand-built landmarks** still missing: the Old Windmill, the South Bank Arbour in magenta bougainvillea, Customs House dome, the Kurilpa Bridge masts, Howard Smith Wharves | L, in pieces | ★★★ | |
| 9 | **Two blue cattle dogs** in a Red Hill yard keeping a balloon up. No names, no likeness. | S | ★★ | |

## Landmarks put right (from feedback)

- The BRISBANE sign was back to front; it now reads from the forecourt.
- The invented flood post at the Powerhouse is gone; Watermark (Richard Tipping, 2000), FLOOD half sunk in red
  letters, stands on its mapped outline instead.
- The Wheel of Brisbane stands on its mapped spot, face to the river. Streets Beach follows its mapped outline,
  with sunbathers on the sand. The Riverstage and its crowd face the mapped lawn.
- The World Turns (Michael Parekowhai) outside GOMA, shaped after a photo.
- Tennis courts and bowling greens sit on level terraces instead of sinking into slopes. Soccer pitches still
  follow the ground at their centre, so lines can dip into a steep field.
- Positions for all of these came from the OpenStreetMap extract the bake downloads (BBBike), read directly.

## Order of work

Done: the jank pass (section 1, items 1–11 and 15–17), the look pass (2.1, 2.2, 2.3, 2.5, 2.6), the bin story and the
plaques and spotter's guide.

Done since: the sky (2.6) with a Brisbane sunset, afterglow and stars with the real Southern Cross; the Story
Bridge lit maroon and the Wheel lit (4.9); dimmer night roads (2.8). The camera can now tilt right down to the
horizon to see the sky.

Next, in this order:
1. **Brisbane in the details**: jacaranda petals (3.7), storm extras (3.8), lorikeets roosting (4.3), possums on
   the wires (4.6), the hand-built landmarks (5.8).
2. **Link to a view** (3.4), so people can send each other a spot they found.
3. **The rest of the jank**: 1.12 (squares of houses and trees swapping), 1.13 (walkers through poles, queues),
   1.14 (Riverfire and sport on the clock), 1.18 (trains off their track).
