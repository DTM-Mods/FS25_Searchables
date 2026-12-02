# Shop (SHOP)
The search box on the shop screen (`scripts/SearchablesShop.lua`) and what shop items are found by
(`scripts/Searchables.lua`). On an item list typing filters that list; on the tile pages it searches the whole shop
and shows the results in the shop's own item list, so buying works as from a category.

## What a shop item is found by
- **SHOP-001** A shop item's search text: its name, raw brand name and DLC title, the title of its brand, the title
  of each of its shop categories (`categoryNames`, or `categoryName`; a category the shop doesn't know counts by its
  name) and, for construction items, the titles of their construction category and tab.
- **SHOP-002** Buildings (placeables) also have their description lines (`functions`) and the titles of the products
  in their specs: production inputs and outputs, what their selling and buying stations take, animal food and object
  storage (`prodPointInputFillTypes`, `prodPointOutputFillTypes`, `sellingStationFillTypes`,
  `buyingStationFillTypes`, `animalFoodFillTypes`, `objectStorageFillTypes`), given as `{NAME = true}`, names, fill
  type indices or fill types. `peas` finds every factory that uses or makes peas. Vehicles have no description text.
- **SHOP-003** Mod items also have the word `mod` and the mod's title and author, so `mod` finds mod items and `-mod`
  hides them.
- **SHOP-004** The text is built once per item and kept; a building whose specs aren't read yet (its products are
  unknown) is built again on each use until they are.
- **SHOP-005** A list entry is found by its shop item (`entry.storeItem`, or the entry itself when it has an XML file,
  a name and a species). An entry without one is found by its own `name`, `title` and `displayName` and never matches
  a spec filter. Something that isn't a table has no text.
- **SHOP-006** A used item in a shop list (a `concreteItem` with an age or operating time) also has the word `used`
  and the word in the player's language; new items don't. A price filter uses an entry's own price
  (`concreteItem.price`) when it has one; the other filters use the shop item's values.

## Spec values
- **SHOP-010** The price is the shop item's base price. Only vehicles have the other values: buildings and hand tools
  only match price filters.
- **SHOP-011** Horsepower, weight and capacity come from the shop's own spec functions (`power`, `weight`,
  `capacity`), asked for every value, lowest and highest; a capacity of 0 or an endless one counts as none.
- **SHOP-012** The working width is the specs' `workingWidth`, from its `minWidth` (if any) to its `width`. The speed is
  the top speed (`maxSpeed`), or for tools without an engine the working speed limit (`speedLimit`), in km/h.
- **SHOP-013** Power needed is read in kW (the values per configuration, else `base` to `maxPower`) and turned into hp
  like the shop shows it (`g_i18n:getPower`); 0 counts as none.
- **SHOP-014** A vehicle whose specs aren't loaded yet has them read from its file on first use. Each value is read
  once per item, also when it can't be read, so a broken mod's vehicle isn't read again on every search.

## Searching the whole shop
- **SHOP-020** The whole-shop search finds only what the shop itself lists: vehicles and hand tools shown in the store,
  unlocked, and not part of a bundle. Buildings are not in it.
- **SHOP-021** Without a filter, items with every word in their name come first, then the rest, each in name order.
  With a filter, all are in the order of the first filter's value (an item's highest value), lowest first,
  then by name: `hp>200` lists by horsepower, `$<50k` by price.
- **SHOP-022** The shop's display item of each found item is made once and reused while typing, until the map is left.

## The box
- **SHOP-030** The shop menu gets a box on its first update, with the placeholder "Search the shop..."; it remembers
  its searches under `shop` (BOX-030). The game's own update still runs.
- **SHOP-031** The box shows on item lists (the menu's item details page or any `ShopItemsFrame`) and on the tile pages
  (`ShopCategoriesFrame`: categories, brands, packs, DLC); it is hidden on every other page.
- **SHOP-032** It sits 12 px under the Balance panel (profile `fs25_shopMoneyBoxBg`, or `fs25_shopMoneySlotsBoxBg` for
  the variant with slots) at its left edge. Without a visible Balance panel it sits at the right end of the bottom
  button bar, centered in its height; without that, 40 px from the bottom right corner. A missing panel is looked
  for at most twice a second.

## Item lists
- **SHOP-040** Every list the game hands the items frame (`ShopItemsFrame.setDisplayItems`) is filtered by the box
  before it is shown, and the other arguments pass through. With nothing typed the game's own list is shown.
- **SHOP-041** A filtered list the game hands back (a refresh) is filtered from the full list it came from, not from
  the filtered one.
- **SHOP-042** Typing filters the open list again, with the arguments the game gave last.
- **SHOP-043** The menu's own reference to the shown list (`currentDisplayItems`) points at what is shown, so selecting
  and buying work on it.
- **SHOP-044** The box counts what is shown of the full list (BOX-013); with nothing typed there is no count.
- **SHOP-045** A call without a list is passed on untouched.

## Whole-shop results
- **SHOP-050** On a tile page, typing a filter, or words of 2 or more characters (spaces between words count), opens
  the results on top of the tile page in the shop's own item list: category `SEARCHABLES`, title
  "Search results: <text>", the vehicle details, and the selection at the top. One letter doesn't search.
- **SHOP-051** The results follow the typing on the same page (it opens once); going under 2 characters closes them and
  keeps the text.
- **SHOP-052** The box keeps the cursor across these page changes (BOX-022).
- **SHOP-053** Going back from a list or from the results, or switching to another tab, clears the search and the count.
- **SHOP-054** Buying from the results works exactly as from a category. [manual]

## Search action
- **SHOP-060** The Search action is registered each time the menu assigns its buttons, with its text hidden, and added
  to the menu's `customButtonEvents` so it is removed with them; while the box is typed in it waits like the buttons
  (BOX-040). Pressing it puts the cursor in the box.
