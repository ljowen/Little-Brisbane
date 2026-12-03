# Little Brisbane

A pocket-sized storybook model of Greater Brisbane, built from open data, that runs in a browser (a phone will do).

**See it: https://ljowen.github.io/Little-Brisbane/**

![Little Brisbane: the city and the river](share.jpg)

It is a work of art, not a digital twin: a snapshot of the city from open data, living the same Wednesday in
early November over and over. The streets, buildings, river and timetable are real; the people, animals, cars
and events are invented.

Drag to move, pinch or scroll to zoom, scrub the clock, and tap anything that moves to follow or drive it.
If it is slow, add `?detail=low` to the address.

[What is in the model, and how to run it yourself](DETAILS.md)

## Licence

The code is under the [MIT licence](LICENSE). The map data, timetable, sounds and other material it draws on keep
the licences listed in the credits below.

## Credits

- Map data (c) OpenStreetMap contributors, licensed under the ODbL. Regional extract by BBBike.org.
- Timetable data (c) State of Queensland (Translink), licensed under CC BY 4.0.
- Sound recordings from Wikimedia Commons (public domain, CC BY 3.0, CC BY-SA 3.0 and 4.0) and xeno-canto (the flying foxes, XC1072072 by Romuald Mikusek, and a Torresian crow, XC939646 by Richard White, both CC BY-NC-SA 4.0; an Australian raven, XC595979 by Marc Anderson, CC BY-NC-ND 4.0, used unaltered), and the stadium cheer from Pixabay ([People crowd cheering](https://pixabay.com/sound-effects/people-crowd-cheering-379666/), Pixabay Content License); see `fetch_sounds.py` or `sounds/CREDITS.md` on the site for each file and author.
- City Plan 2014 character overlays (c) Brisbane City Council, licensed under CC BY 4.0.
- Flood outlines (c) Brisbane City Council, licensed under CC BY 4.0. Peak heights from the Bureau of Meteorology.
- Extra building outlines from Overture Maps Foundation (Microsoft, Esri Community Maps), ODbL.
- Public art and heritage details from Wikipedia, CC BY-SA 4.0.
- Terrain from Mapzen / AWS Terrain Tiles.
- Botanic collection trees (c) Brisbane City Council, licensed under CC BY 4.0.
- Drawn with [three.js](https://threejs.org/) (MIT).
