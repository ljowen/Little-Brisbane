# Polish list

Ideas for making Tiny Brisbane feel finished and lovingly made: jank to fix, finish, juice, events and easter
eggs. Drawn from a read through `app.html` and about 25 screenshots (day, dusk, night, storm, phone size).

Effort: **S** = under half a day, **M** = a day or two, **L** = more. Impact is out of three stars.
Each table is ordered best value first. Anything invented gets described as invented in the About text and
the README, as usual.

## 1. Jank to fix first

| # | What you see | Fix | Effort | Impact |
|---|---|---|---|---|
| 1 | Wheelie bins (and likely front steps and fence posts) on the road | Place from the kerb, not the house | S | ★★★ |
| 2 | Tapping a bus shows "undefined 385 to …" | Add `bus: "Bus"` to `MODE` | S | ★★ |
| 3 | Camera goes inside towers and under hills at close zoom | Push the camera out or up when it is inside a footprint or below ground | M | ★★★ |
| 4 | A conifer growing out of a backyard pool; canopies through roofs and power lines | Test yard trees against the same house's pool, clothesline and lawn; shrink a canopy that reaches a roof | S–M | ★★ |
| 5 | Timber power poles through South Bank Parklands; shop awnings over the carriageway | Skip poles on park paths; clip awning depth to the footpath | S | ★★ |
| 6 | Street-lamp light is a hard-edged disc, cut in half on slopes | Soft radial falloff, tilted to the ground | S | ★★ |
| 7 | 19 MB re-downloaded every visit (`cache: "no-store"` on all three files) | Let the browser cache and revalidate | S | ★★★ |
| 8 | "Building the model…" on a frozen page for seconds | Staged build with a drawn loading screen (see 3.1) | M | ★★★ |
| 9 | 7:00 pm: half the house windows and the party crowd switch on in one frame; fights at 9:30; boats and mowers on hour edges | Ramp over 20–40 model minutes; stagger per house | S | ★★ |
| 10 | Dusk: shadows flip from sun to moon in one frame | Fade shadow strength through zero at the swap | S | ★★ |
| 11 | Cars, walkers and birds appear inside the view; each layer ends in a visible ring | Spawn at the rim or off-screen; fade the rings by distance | M | ★★ |
| 12 | Houses and trees swap by whole squares; trees build in one frame | Budget by milliseconds; cross-fade or scale up over 300 ms | M | ★★ |
| 13 | Walkers through every pole (5.2 m against 5.6 m); scooters through walkers; cars stacked at red lights on short blocks | Separate the lanes; carry the queue back into the previous block | M | ★★ |
| 14 | Riverfire keeps going if you scrub to noon; sport runs at every hour and scores never reset | Tie both to `clock.t` | S–M | ★★ |
| 15 | Labels flicker while panning, slide under the bottom bar, and stay cream at night on a light-mode phone | Hysteresis and fade; cull against the bar; follow the model's night | M | ★★ |
| 16 | Pinch also tilts; no inertia; Reset cuts instantly | One gesture at a time; glide; ease the camera | M | ★★★ |
| 17 | Stutter while panning (4096² shadow pass repeated, full resolution always) | Smaller shadow map on phones; defer until the gesture ends; drop resolution when frames run long | M | ★★ |
| 18 | Trains off their track when lanes clash; vehicles hop sideways at corners | Cap the side offset; smooth the normal | M | ★ |

## 2. Look and finish

| # | What | Effort | Impact |
|---|---|---|---|
| 1 | **Mid-afternoon washes out.** Sunlit ground and roofs clip to white at 3 pm; big roofs are blank white slabs. Pull the exposure down and give large roofs plant, skylights or a tint. | S | ★★★ |
| 2 | **Shop roofs are hot pink, teal and orange** against a pastel city. Bring them into the palette. | S | ★★ |
| 3 | **Empty stadiums.** Suncorp at night has floodlights and players but bare brown stands. Add a maroon and blue crowd, a wave and a roar on a try. | M | ★★★ |
| 4 | **Mt Coot-tha looks like a golf course**: flat lime green with a tree every 50 m. Denser, darker bush with a few grass trees. | M | ★★★ |
| 5 | **A model on a table.** Zoomed out it is a flat tile on a gradient. Give it a timber edge, a soil cross-section and a small brass plaque. | M | ★★★ |
| 6 | **Distance haze and a real sky**: soft horizon, a few clouds, stars and the Southern Cross when you tilt up at night. | M | ★★★ |
| 7 | **Sunset river** is a flat salmon sheet. Add a glitter path toward the sun. | S–M | ★★ |
| 8 | **Night roads** read as solid tan ribbons from afar. Dim them so the lit windows carry the scene. | S | ★★ |
| 9 | **Phone layout.** The bar and cards cover about a third of the screen. Fold the secondary chips behind a "More". | M | ★★ |
| 10 | **Share card and icon.** No preview image, description or home-screen icon. | S | ★★ |

## 3. Juice

| # | What | Effort | Impact |
|---|---|---|---|
| 1 | **Loading screen that draws the river**, with a rotating line of Brisbane trivia, then a slow descent into the city | M | ★★★ |
| 2 | **Tap anything for a plaque.** Tree species are already in the data; add house kind, heritage place and bridge name. | M | ★★★ |
| 3 | **Spotter's guide**: 20 things to find, ticked off as you find them, remembered on the device | M | ★★★ |
| 4 | **Link to a view**: the address remembers place and time, so people can send "look at this" | S | ★★★ |
| 5 | **Small sounds up close**: the pedestrian-crossing tick, the City Hall chime on the hour, a ferry horn | S–M | ★★ |
| 6 | **Tap reactions**: the Wheel spins up, a magpie swoops, City Hall chimes | S | ★★ |
| 7 | **Jacaranda and poinciana petals** drifting down and carpeting the ground under each tree | S–M | ★★★ |
| 8 | **Storm extras**: green-tinged sky ahead of the front, a block of windows flickering at a close strike, a rainbow in the east afterwards, steam off the roads | M | ★★★ |
| 9 | **Dawn mist** lying in the river valley and burning off by 7 | M | ★★ |

## 4. Events through the day

All hang off `clock.t`.

| # | When | What | Effort | Impact |
|---|---|---|---|---|
| 1 | Morning | **The bin truck** works up bin-day streets; bins are left askew, one tipped over. Pairs with the kerb fix. | M | ★★★ |
| 2 | All day | **Ibis** on the bins and at South Bank; **brush turkeys** raking mulch over footpaths | M | ★★★ |
| 3 | Dusk | **Lorikeets** screaming into street trees to roost, with sound | M | ★★★ |
| 4 | 8 am–6 pm | **Wednesday market at Reddacliff Place**, which is held on Wednesdays, the model's own day | S | ★★ |
| 5 | 3 pm | **School's out**: wide-brim hats, a crossing supervisor, flashing 40 signs, just ahead of the storm | M | ★★ |
| 6 | Night | **Possums walking the power lines**; **curlews** frozen in car parks, wailing | S–M | ★★★ |
| 7 | After rain | **Cane toads and geckos** under the street lights | S | ★★ |
| 8 | Dawn | **Hot-air balloons** drifting over the western suburbs | S | ★★ |
| 9 | Night | **Story Bridge lit maroon**, the Wheel lit, a beam sweeping from the Skyneedle | S | ★★★ |
| 10 | Afternoon | **Backyard cricket** with a wheelie bin for stumps; sprinklers; washing snatched off the line when the storm hits | M | ★★ |
| 11 | Flood, back to Dry | **The Mud Army**: people in gumboots with brooms for a minute after the 2011 water goes | M | ★★★ |
| 12 | Midday | **Paddle-wheeler** on a lunch cruise from Eagle Street | M | ★★ |

## 5. Easter eggs

| # | What | Effort | Impact |
|---|---|---|---|
| 1 | **Spook Hill** at Toowong Cemetery: at night, one car rolls uphill | S | ★★ |
| 2 | **Street names**: a label noting the CBD's queens run one way and kings the other | S | ★★ |
| 3 | **"No daylight saving: it fades the curtains"**, shown at the 4:45 am sunrise | S | ★★ |
| 4 | **"Wednesday again"**: at the midnight wrap, the same newspaper lands on the same lawns | S | ★★ |
| 5 | **A carpet python** asleep on a roof in the western suburbs, a possum keeping its distance | S | ★★ |
| 6 | **Go-Between Bridge**: a label saying it is named after the band | S | ★ |
| 7 | **The 2011 Riverwalk**: in the 2011 flood, a section of floating walkway heads downstream with a tug steering it | M | ★★★ |
| 8 | **Hand-built landmarks** still missing: the Old Windmill, the South Bank Arbour in magenta bougainvillea, Customs House dome, the Kurilpa Bridge masts, Howard Smith Wharves | L, in pieces | ★★★ |
| 9 | **Two blue cattle dogs** in a Red Hill yard keeping a balloon up. No names, no likeness. | S | ★★ |

## Order of work

1. **A jank pass**: section 1, items 1–10.
2. **A look pass**: exposure, shop colours, stadium crowds, the table edge and haze.
3. **The bin story**: kerb fix, then the truck, then ibis.
4. **Plaques and the spotter's guide**, so the detail already there gets found.
