# Construction screen (BUILD)
The search box on the construction screen (`scripts/SearchablesConstruction.lua`): typing filters the buildings and
other items in every category and tab at once, by everything a shop item is found by (SHOP-001 to SHOP-006), with
price filters and `affordable`.

## Filtering
- **BUILD-001** The construction screen gets a box on its first update, with the placeholder "Search buildings...";
  it remembers its searches under `construction` (BOX-030). The game's own update still runs.
- **BUILD-002** After the game builds its lists (`rebuildData`, also when what is buyable changes), the full list of
  every category and tab (`items[category][tab]`) is kept aside and the screen gets the lists filtered by the box, so
  showing, selecting and buying work on what is shown. The game's own rebuild still runs.
- **BUILD-003** Typing filters every category and tab at once and reloads the item list; the count is summed over all
  tabs ("1 of 4").
- **BUILD-004** Lists the game rebuilds while a search is typed are filtered at once.
- **BUILD-005** Clearing the box (Esc) gives the screen the game's own lists back, the same tables, and removes the
  count.
- **BUILD-006** Closing the screen with a search clears it, so the next visit starts with every item.

## Where the box is
- **BUILD-010** The box is hidden until the lists are known, and while the item menu (`menuBox`) is hidden.
- **BUILD-011** It sits 8 px under the item menu, at its left edge; when that would be closer than 8 px to the bottom
  of the screen, 8 px above the menu instead, but still on screen. Without an item menu it sits 40 px from the top
  left corner.

## Actions
- **BUILD-020** When the typing ends the screen registers its menu actions again (`updateMenuState`): the ones it
  registered while typing went into the text input's context and are gone.
- **BUILD-021** The Search action is registered with the screen's menu actions and added to its `menuEvents`, so it is
  removed with them; pressing it puts the cursor in the box.

## A changed game
- **BUILD-030** When the lists are not laid out as `items[category][tab]` (a game patch), a warning is logged once
  ("Construction screen lists are not laid out as expected, construction search is off"), the lists are left alone
  and the box stays hidden.
