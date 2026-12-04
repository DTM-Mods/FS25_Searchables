# What the map search finds (FIND)
What a search on the map (and `wmsFind`) finds, how each result is named and what it is found by
(`scripts/WheresMyStuff.lua`). Results are the player's farm's things plus public places; each gets a marker (MARK).

## The search
- **FIND-001** The map search reads its text like every box (QRY) and finds nothing without words or filters, also
  with only left-out words.
- **FIND-002** A search looks at the farm's vehicles, stock, buildings, fields and properties. Contracts are only
  searched with the word for them (FIND-080), selling points with `sell` (FIND-050), storage with `stored`
  (FIND-040), and a field-state word searches fields only (FIND-063).
- **FIND-003** Every result is also found by the words of its kind and the kind's name in the player's language:
  pallet; big bag, bigbag; bale; vehicle; building; field; property, farmland, land, plot; sell, selling point;
  contract, mission; stored, storage, silo.
- **FIND-004** A word that is only digits matches a whole number in a result's own name, category and extra words:
  `178` finds field 178, not 1780 or 2178, and `17` finds neither. Numbers the mod adds to a label don't count (fuel
  and damage percent, liters, price, hectares, animal count, contract reward); a result made without its own name
  is matched by its name.
- **FIND-005** Filters work on the map: price on land (its price) and contracts (the reward), `ha` on fields,
  properties and contracts (the field's size), capacity (`l`) on pallets, big bags, bales and storage (the fill level),
  `fuel`, `damage` and `dirt` on vehicles; other filters use the shop values of a vehicle's or building's shop item
  (`fendt hp>200`). A result without the value doesn't match.
- **FIND-006** One arrow per piece of land: a property is left out when a field on it matched too; properties without
  a matching field stay.
- **FIND-007** Parts of the game that are missing (no vehicles, items, placeables, storage system, missions, camera or
  field state) leave out what they would find, without an error.

## Vehicles
- **FIND-010** Every vehicle of the player's farm, except pallets, big bags and shop previews, named by its full name
  (or its type name); found by name, shop category, type name and license plate, as written and without spaces,
  dashes and underscores (`AB-123`, `ab-123`, `ab123`). Other farms' vehicles are not found.
- **FIND-011** Fuel (diesel, electric charge or methane, the first one the vehicle uses) under 20% shows
  "fuel <n>%" and is found by `fuel` and `low`; damage of 30% or more shows "damage <n>%" (`damaged`, `damage`,
  `repair`); dirt of 50% or more shows "dirty" (`dirty`, `wash`).
- **FIND-012** A vehicle a helper drives shows "helper working" (`helper`, `ai`, `worker`, `working`); otherwise a
  vehicle with its engine off that nobody drives is found by `parked` and `idle` (not shown on it). A leased vehicle
  shows "leased" (`leased`, `lease`). Each is also found by its word in the player's language.
- **FIND-013** The label follows the name in brackets, its parts joined with ", ":
  "Fendt 724 Vario (fuel 10%, damage 50%)".
- **FIND-014** `fuel<20`, `damage>50` and `dirt>50` filter vehicles by that percentage.

## Stock
- **FIND-020** The farm's pallets (also tree sapling pallets), big bags and bales lying around. Bales kept hidden inside
  a storage, bales that don't need saving, shop previews and other farms' items are left out.
- **FIND-021** Each is named "<fill type> (<kind>) - <liters> L" ("Empty (Pallet)" when empty) and found by its fill
  type's title and name, its kind, and `round` or `square` for bales.

## Buildings
- **FIND-030** The farm's buildings and the public ones (selling points), found by name, shop category, type and
  status; other farms' buildings are not found.
- **FIND-031** Animal pens show "<n> animals"; their food, water, straw and other bars under 20% (over 80% for bars
  where full is bad, like dirt) show as "low: <bars>" and are found by `low`, `needs care` and the bars' names.
- **FIND-032** Production points show "makes <outputs>", "missing <inputs>" for inputs below what one run needs, and
  "full <outputs>" for outputs at 95% of their capacity or more; they are found by `makes`, `production`, what they
  make and need, `missing` and `full`. The parts of a building's label are joined with "; ".

## Stored goods
- **FIND-040** `stored <goods>` (also `storage`, or the word in the player's language) lists the farm's storages
  holding more than 0.5 l of the goods named by the other words (everything stored when there are none), each as
  "<storage>: <goods> <liters> l"; capacity filters work on the amount (`stored wheat l>10000`); left-out words leave
  out storages whose entry contains them (`stored wheat -grain`). Goods are found like for selling (FIND-052).

## Where to sell
- **FIND-050** `sell <goods>` (or the word in the player's language) lists the selling points the game's price list
  shows (not hidden ones, not a farm's own unloading points) that buy the goods named by the other words for more
  than 0: "<station>: <goods> <price> / 1000 l". Left-out words leave out offers whose entry contains them
  (`sell wheat -mill`); price filters compare the price per 1000 l (`sell wheat $>400`), and other filters find no
  offer, as a selling point has no such value. "(best price)" (FIND-051) still compares every buyer.
- **FIND-051** The best price for each kind of goods is marked "(best price)".
- **FIND-052** Goods are found by their title and name; goods the price list doesn't show don't count. A search that
  contains "for sale" (or its translation) is never a selling search.

## Fields
- **FIND-060** Every field with a position, named "Field <n>" (or its own name when that isn't a number); the farm's
  own fields have the category "Owned field" and are found by `owned` and `mine`, other fields by the name of the NPC
  farmer who still owns the land.
- **FIND-061** The ground at the field's center tells the crop and its state, shown on the marker: withered,
  harvested, ready to harvest (between the crop's first and last harvest state) or growing; and the work to do:
  needs lime, needs fertilizer, needs plowing, weeds, stones, needs rolling. Each is found by English words
  (`ready`/`harvest`, `growing`, `withered`, `harvested`/`stubble`, `lime`, `fertilize`/`fertilizer`, `plow` (also
  `plough`), `weeds`, `stones`, `roll`/`roller`), the crop by its name and title, and every label in the player's
  language.
- **FIND-062** Lime, plowing, weeds and stones only count when the game's settings ask for them.
- **FIND-063** A field-state word (`ready`, `growing`, `withered`, `harvested`, `stubble`, or the one-word translation
  of one of those states) searches fields only.
- **FIND-064** A field's ground is read again after 5 seconds, not for every letter typed.

## Properties
- **FIND-070** Every property the farmlands screen shows, named "Property <n>" unless it has a name that isn't a
  number. The farm's own are found by `owned` and `mine`; others by the NPC farmer who owns them (only while no farm
  does). One nobody owns is found by `for sale` and `buy` and shows "(for sale, <price>, <x.x> ha)".

## Contracts
- **FIND-080** With `contract` or `contracts` (or the word in the player's language): the field contracts that can be
  taken and the ones the farm is working on, each "<title>: <field> (<reward>, available|active)", found by
  available or active, the NPC and the contract type. Contracts are not in a search without that word.
