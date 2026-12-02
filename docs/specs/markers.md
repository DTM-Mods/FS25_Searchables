# Map markers (MARK)
Each result of a map search (or of `wmsShow`) gets a marker on the map (`scripts/WheresMyStuffHotspot.lua` and the
marker functions in `scripts/WheresMyStuff.lua`). Markers are only on the player's own screen.

## Markers
- **MARK-001** A search replaces the markers: one per result, nearest to the camera first, at most 500 (the farthest
  are left out; without a camera they stay unsorted). Results whose object has no scene node get none.
- **MARK-002** Removing the markers also clears the map target when it was one of them, and forgets the search.
- **MARK-003** A marker is the mod's dot (`icon_marker.dds`, 20 px), listed under the map's "Other" filter and named
  like its result.
- **MARK-004** A marker follows its object when it moves (a pallet that was picked up) and hides once the object is
  gone (sold, opened); its position is then where the object was found. Field, property and contract markers have no object: they stay put
  and stay visible.
- **MARK-005** A search remembers its words, its number of matches and when it ran (for the arrows, MAP-020, and a new
  box, MAP-004).

## Colors
- **MARK-010** Markers, arrows and list bars are colored by kind: pallet orange (1, 0.6, 0.1), big bag blue (0.25, 0.6,
  1), bale green (0.45, 0.85, 0.25), vehicle pink (1, 0.25, 0.85), building yellow (1, 0.85, 0.1), field cyan (0.3,
  0.95, 0.95), property lime (0.75, 1, 0.3), selling point red (1, 0.4, 0.4), contract purple (0.7, 0.45, 1), storage
  tan (0.85, 0.65, 0.4); anything else white. Every kind the search finds has its color.
