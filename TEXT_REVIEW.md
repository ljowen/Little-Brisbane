# Little Brisbane: text review

Every piece of text the app shows, taken from `app.html`. Edit any line in place (or delete it, or add a note
starting `NOTE:`), then tell me and I'll diff this against the original and apply the changes.

- `{like this}` is filled in by the app; leave the braces alone unless you want the shape changed.
- *(hover)* is a tooltip; *(reader)* is read out by screen readers only and never shown.
- Place names on the map (suburbs, stations, bridges) come from OpenStreetMap and aren't listed, except the
  hand-picked landmark labels below.

---

## Page title and link previews

- Browser tab title: Little Brisbane
- Description (search results, link previews): A storybook model of Greater Brisbane, built from open data.

## Loading screen

- Heading: Little Brisbane
- Fetching the map…
- Fetching the map · {12.3} MB
- Unfolding the map…
- Laying the land and the river…
- Laying the roads…
- Building the bridges…
- Raising the city…
- Planting the trees…
- Waking everyone up…

## When something goes wrong

- Little Brisbane needs JavaScript to build the model.
- The 3D library could not be loaded. Check your connection and reload.
- This browser could not start 3D graphics.
- 3D graphics stopped. Reload the page to try again.
- No baked map found. Run bake.py first.

## Always on screen

- Header: Little Brisbane
- Corner credit: © OpenStreetMap · Translink
- Weather: {24}° · {weather}
- Weather *(hover)*: The model's weather: the same day, every day
- Weather words, through the day:
  - Clear
  - Sunny
  - Clouds building
  - Storm coming
  - Thunderstorm
  - Steamy
- Clock: {3:45} {am / pm}   (shows --:-- before it starts)
- Map *(reader)*: 3D model of Brisbane. Drag to move, pinch to zoom, twist with two fingers to turn.

## Buttons on the bar

- Play/pause *(hover)*: Pause or start the clock
- Play/pause *(reader)*: Pause the clock / Start the clock
- Clock slider *(reader)*: Time of day
- Labels *(hover)*: Labels
- Sound *(hover)*: Sound
- Spotter's guide *(hover)*: Spotter's guide
- Spotter's guide count: {3}/{29}
- Home *(hover)*: Back to the start
- Credits *(hover)*: Credits

## Steering and following (the bar, once you tap something)

- Turn left *(hover)*: Turn left (Left or A)
- Turn left *(hover, on a road or track)*: Take the left (Left or A) at the next junction
- Go *(hover)*: Go (Up or W)
- Back *(hover)*: Stop and back up (Down or S)
- Turn right *(hover)*: Turn right (Right or D)
- Turn right *(hover, on a road or track)*: Take the right (Right or D) at the next junction
- Fly *(hover)*: Fly (Space)
- Fly *(hover, while flying)*: Climb (Space)
- Come down *(hover)*: Come down (Shift)
- Let go *(hover)*: Let go (Escape)
- Let go *(hover, while following)*: Stop following (Escape)
- Key caps: A · W · S · D · Space · Shift · Esc
- Bar *(reader)*: Steering {a car} / Following {a ferry}

### Touch screens

- Pedals: Go · Brake
- Brake *(reader)*: Brake and back up
- Stick *(reader)*: Steer
- Stick *(reader, flying)*: Steer, and push up to climb or down to come down

### The name in the bar

Timetable vehicles: `Ferry {route} to {where}` · `Bus {route} to {where}` · `Metro {route} to {where}` · `Train to {where}`

Everything else is shown by its bar name; the longer name is what screen readers hear.

- Car (a car)
- Cyclist (a bike)
- Scooter (a scooter)
- Walker (someone out for a walk)
- Dog walker (someone walking the dog)
- Pig in blue (a pig in blue)
- Heeler (a heeler)
- Dog (a dog)
- Police car (a police car)
- Ambulance (an ambulance)
- Fire engine (a fire engine)
- Kayaker (a kayak)
- Rower (a single scull)
- Rowers (a rowing eight)
- Tinny (a tinny)
- Paddleboarder (a paddleboard)
- Sailor (a sailing dinghy)
- Airliner (an airliner)
- Jet (a jet)
- Light plane (a light aircraft)
- Helicopter (a sightseeing helicopter)
- Rescue helicopter (the rescue helicopter)
- Police helicopter (the police helicopter)
- Container ship (a container ship)
- Ibis (an ibis)
- Brush turkey (a brush turkey)
- Water dragon (a water dragon)
- Magpie (a magpie)
- Kookaburra (a kookaburra)
- Possum (a possum)
- Crow (a crow)
- Koala (a koala)

## Landmark labels (Labels on)

- Wheel of Brisbane
- Streets Beach
- XXXX Brewery
- Brisbane sign
- Riverstage
- King George Square
- The Gabba
- Suncorp Stadium
- Stefan's Needle
- Kangaroo Point cliffs
- Mt Coot-tha
- Hungry Jack's · Queen Street Mall

## Spotter's guide

- Heading: Spotter's guide
- Button: Close
- Card when you spot one: {name} / {3} of {29} found

The list, in order:

- The Wheel of Brisbane
- Swimmers at Streets Beach
- An elephant, upside down
- The Grand Arbour in flower
- Turtles sunning on a log
- Stefan's Needle
- The Story Bridge climb
- Climbers on the Kangaroo Point cliffs
- A Nephilim
- A succulent Chinese meal
- Goths outside Hungry Jack's
- A koala up a gum tree
- A punch-up
- A strawberry sundae
- The masts on Mt Coot-tha
- The XXXX brewery
- State of Origin
- The Lions at the Gabba
- The BRISBANE sign
- Watermark, the word FLOOD half sunk
- A ferry on the river
- A bin chicken
- A brush turkey raking up its mound
- Mower
- Golfer
- Leaf blower
- A bin truck on its round
- Flying foxes heading out
- The flood
- Riverfire

### When you've spotted everything

- Heading: Congratulations!
- Time to move to Melbourne.
- Button: Close

## Credits

- Heading: Credits
- Arrow keys or WASD steer what you tap. Slow? Add **?detail=low** to the address.
- Map © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL
- Timetable © State of Queensland ([Translink](https://translink.com.au/about-translink/open-data)), CC BY 4.0
- Flood outlines © [Brisbane City Council](https://data.brisbane.qld.gov.au/), CC BY 4.0. Peak heights from the Bureau of Meteorology
- Extra building outlines from [Overture Maps](https://overturemaps.org/) (Microsoft and Esri Community Maps footprints), ODbL
- Public art and heritage details from [Wikipedia](https://en.wikipedia.org/wiki/List_of_public_art_in_Brisbane), CC BY-SA 4.0
- Terrain from Mapzen / AWS Terrain Tiles
- Botanic collection trees © Brisbane City Council, CC BY 4.0
- Character areas, pre-1911 and commercial character buildings: City Plan 2014 overlays © Brisbane City Council, CC BY 4.0
- Sound recordings from [Wikimedia Commons](https://commons.wikimedia.org/) (public domain, CC BY and CC BY-SA) and, for the flying foxes and the crows, [xeno-canto](https://xeno-canto.org/) (Romuald Mikusek and Richard White, CC BY-NC-SA 4.0; the raven Marc Anderson, CC BY-NC-ND 4.0, unaltered), and the stadium cheer from [Pixabay](https://pixabay.com/sound-effects/people-crowd-cheering-379666/): [who made each one](sounds/CREDITS.md)
- Drawn with [three.js](https://threejs.org/)
- [Source code](https://github.com/ljowen/Tiny-Brisbane-)
- Button: Close

---

## Developer panels (only with `?mixer`, `?spotting` or `?tune` in the address)

### ?mixer

- Mixer
- Turn Sound on, then slide.
- Drop-off slider *(hover)*: How quickly sounds fade as you move away from them: 0 is not at all
- Buttons: Copy · Copied · All off · Restore
- Copy this:
- Sound test
- Each plays in front of you. A recording plays its next file each time; a loop runs for five seconds.
- {sound}: nothing to play
- (loading: it plays when it arrives)
- , 700 m off: the clap comes 2 s late
- a scooter's bell · a bike bell
- {sound} for 5 s

### ?spotting

- Spotting
- Buttons: Next · Run all · Clear
- all found

### ?tune

- Tune the speeds
- Tap a vehicle and press a movement key, or take one:
- Steering {kind} / Following {kind}, top {40} km/h
- Sliders: Top speed · Acceleration · Turning
- Buttons: Copy numbers · Reset this one
- No {kind} in view: move to where they are, or zoom out.
- Copied.
- Copy failed; they are in the console.
