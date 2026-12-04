# Console commands (CMD)
Extras for checking and troubleshooting, with the game's developer console on: the `searchables*` commands
(`scripts/Searchables.lua`) and the `wms*` commands of Where's My Stuff (`scripts/WheresMyStuff.lua`). Their answers
are in English only.

## Searchables commands
- **CMD-001** Loading a map registers `searchablesDumpUi`, `searchablesMove`, `searchablesDumpItem` and
  `searchablesDumpList`; leaving it removes them.
- **CMD-002** `searchablesMove shop|construction|controls <dx> <dy>` moves that box by reference pixels (positive
  moves right and up) at once and answers "Offset is now <x>, <y> px. Put these values in OFFSET_X / OFFSET_Y to keep
  them."; anything else answers with its usage ("Usage: searchablesMove ...").
- **CMD-003** `searchablesDumpUi [depth]` prints the open screen's element tree, 6 levels deep by default: type, id,
  name, profile, position and size in 1920 x 1080 pixels, and "(hidden)" for hidden elements; it answers "Done.".
  Without an open screen it answers "No screen is open. Open the shop or construction screen first (the console
  works on top of it)."
- **CMD-004** `searchablesDumpItem` prints the first entry of the open shop list and its `concreteItem` and answers
  "Done."; without an open shop list it answers "Open a shop list (a category, brand, sales or owned vehicles)
  first."
- **CMD-005** `searchablesDumpList` prints every visible list on the open screen (id, profile, data source, sections,
  rows per section, the data source's fields and the first 5 rows that show text) and the fields of the screen and
  its current page, answering "Done. Send the log (Documents/My Games/FarmingSimulator2025/log.txt)."; without an open
  screen "No screen is open. Open the screen with the list first (the console works on top of it)."
- **CMD-006** `searchablesDumpList <seconds>` answers "Open the screen now. The lists are printed to the log in <n>
  seconds." and prints them that much later, from the GUI's update, which keeps running while a menu pauses the game.

## Where's My Stuff commands
- **CMD-010** Loading a map registers `wmsSummary`, `wmsList`, `wmsLeftovers`, `wmsShow`, `wmsHide`, `wmsGoto`,
  `wmsFind`, `wmsTarget` and `wmsField`; leaving it removes them and the markers.
- **CMD-011** Commands with an optional farm id use the player's farm without one. A farm id that isn't a number
  answers "Invalid farm id '<x>'", a player without a farm "No farm selected. Join a farm or pass a farm id."
- **CMD-012** `wmsSummary [farmId]` prints the farm's pallets, big bags and bales per fill type, most valuable first
  (liters x the price per liter), with the empty ones as "Empty pallets / big bags", and answers
  "Total estimated value: $<n>. Use 'wmsList <fillType>' to see where items are."; a farm without any answers
  "Farm <n> has no pallets, big bags or bales."
- **CMD-013** `wmsList <fillType> [farmId]` (a fill type's name or title in any case, or `EMPTY`) prints where each one
  is, nearest first, and answers "<n> item(s). Use 'wmsShow <NAME>' to mark them on the map."; without an argument it
  answers its usage, for nothing of that kind "Farm <n> has nothing of '<x>'. Run wmsSummary to see fill type names."
- **CMD-014** `wmsLeftovers [farmId]` lists the items lying on farmland that has a field and answers "<n> item(s) on
  fields. Use 'wmsShow LEFTOVERS' to mark them on the map.", or "Nothing left on your fields."
- **CMD-015** `wmsShow <fillType|ALL|LEFTOVERS|EMPTY> [farmId]` marks those items: "Marked <n> <what> on the map
  (filter: Other). Pallets orange, big bags blue, bales green.", then " <n> farthest left out (limit 500)." when
  capped, and " Use 'wmsHide' to clear.". With nothing to show it answers "No <what> to show." and removes the
  markers; without an argument it answers its usage.
- **CMD-016** `wmsHide` removes the markers and answers "Removed <n> map marker(s)."
- **CMD-017** `wmsGoto <fillType|ALL|LEFTOVERS|EMPTY> [farmId]` marks like `wmsShow` and makes the nearest the map
  target: "Target set: <name> at <location>."; without an argument it answers its usage. When `wmsShow` would answer
  an error (a bad farm id, no farm, nothing of that kind) or "No <what> to show.", `wmsGoto` gives that answer and
  sets no target; after an error the markers already on the map stay as they are.
- **CMD-018** `wmsTarget [n]` makes the n-th marker (1 without a number; numbered as `wmsFind` prints them) the map
  target; without markers it answers "No markers. Use wmsFind or wmsShow first.", for a number out of range
  "Pick a number from 1 to <n>."
- **CMD-019** `wmsFind <text>` (all its arguments) runs the map search, marks the results and prints them nearest
  first, answering "<n> match(es) for '<words>', marked on the map. Use 'wmsTarget <number>' to navigate to one."; with
  no match "Nothing matching '<words>'.", without text its usage. `<words>` is the text's words, lowercase, joined by
  single spaces.
- **CMD-020** `wmsField <n>` (a field's number or name) prints what the ground of the field says and answers
  "  search sees: <label>" ("(nothing)" without one); an unknown field answers "No field <n>. Usage: wmsField <field
  number>", a field without a position "Could not read field <n> (no position)".
- **CMD-021** Locations read "Field <n>" on a farmland with a field, "Farmland <n>" on one without and "Off farmland"
  elsewhere; liters, values and distances are whole numbers with thousands commas ("1,234,567").
