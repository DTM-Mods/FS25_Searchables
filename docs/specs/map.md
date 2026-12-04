# Map search box (MAP)
The search box at the top of the in-game map (`scripts/WheresMyStuffMapSearch.lua`, from Where's My Stuff): when it
searches, the arrows that point at the results, the list of the nearest results, and quick find. What a search finds
is in FIND, the markers in MARK.

## The box
- **MAP-001** Every screen or frame that shows a map at least 40% of the screen wide gets one box, made the first time
  that map updates; small preview maps get none. The placeholder is "Search the map..." and the searches are
  remembered under `map` (BOX-030). A box that can't be made is not tried again. The game's own update still runs.
- **MAP-002** The box is centered on the map, 110 px below its top edge.
- **MAP-003** The box hides when its map hasn't updated for 250 ms (the map was closed or another page opened) and
  shows again with the map.
- **MAP-004** A new box shows the search that is still marked (also one made with `wmsFind`), with its count and the X.

## Searching
- **MAP-010** The search runs 300 ms after the last change, so the arrows don't restart on every letter; the count
  then reads "<n> found" or "nothing found".
- **MAP-011** Enter runs a waiting search at once and centers the map on the nearest marker.
- **MAP-012** An empty box removes the markers and the count. A player without a farm (a spectator) gets no search,
  and the box removes the markers and the count too, so a player who left their farm doesn't keep its markers.

## Arrows
- **MAP-020** The nearest 40 markers get an arrow (`icon_arrow.dds`) in their kind's color (MARK-010), drawn farthest
  first so the nearest end up on top; hidden markers and markers off the map get none. They are drawn after the map;
  the game's own drawing still runs.
- **MAP-021** An arrow starts at 160 px and shrinks to 40 px in 900 ms, easing out; the n-th arrow starts (n - 1) x
  40 ms later, at most 400 ms later.
- **MAP-022** The arrow is centered on the marker with its tip 8 px above it. It bobs up by up to 4 px and back
  every 0.6 s (half of a 1.2 s wave, never below the 8 px), each arrow's wave 150 ms ahead of the one before; the bob grows with
  the shrinking, so there is none at the start and the full 4 px once shrunk.
- **MAP-023** The arrow's place on the map is computed the way the game places its own map hotspots (world position
  through the map's offsets, size and scale).
- **MAP-024** The arrows look good and are easy to spot on every map zoom. [manual]

## Results list
- **MAP-030** Under the box are the nearest 8 markers, each "<n>. <name>" with the distance from the camera at the
  right ("<n> m", from 1000 m "<x.x> km", nothing without a camera), and "+<n> more" when there are more. The rows are
  24 px with 15 px text, 6 px under the box, on a black background at 75%, each with a bar in its kind's color; names
  are white, distances and "+<n> more" gray, and the row under the mouse is highlighted with yellow text.
- **MAP-031** A left click on a row moves the map there; a second click on the same row within 400 ms also makes it
  the navigation target. Clicks on the list don't reach the map; all other clicks go to the map as usual.

## Search action and quick find
- **MAP-040** The Search action is registered with the map's own actions (and removed with them); it puts the cursor
  in the box, but not while a dialog is shown.
- **MAP-041** Quick find: the Search action while walking or driving (from the keyboard, with no menu open) opens the
  in-game menu on the map page with the cursor in the box. From a controller it does nothing, because the right
  stick has its own job outside menus. The game's own action registration still runs.
