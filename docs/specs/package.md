# The mod package (MOD)
What `modDesc.xml` declares, the texts, the game functions the scripts hook, what happens when a map loads and is
left, how the mod copes with a changed game or a dedicated server, the in-game help, and the numbers the README and
the help state.

## modDesc.xml
- **MOD-001** The mod is "Searchables" by "DTM Mods, Fennell" (descVersion 116), supports multiplayer, has the icon
  `icon_searchables.dds` and a description in 27 languages: en, de, fr, fc, es, ea, it, pt, br, nl, pl, cz, hu, ro,
  tr, ru, uk, da, fi, no, sv, jp, kr, cs, ct, id, vi.
- **MOD-002** The scripts load in this order: `scripts/Searchables.lua`, `scripts/SearchablesSearchBox.lua`,
  `scripts/SearchablesShop.lua`, `scripts/SearchablesConstruction.lua`, `scripts/SearchablesControls.lua`,
  `scripts/WheresMyStuffHotspot.lua`, `scripts/WheresMyStuff.lua`, `scripts/WheresMyStuffMapSearch.lua`. `Searchables`
  and `WheresMyStuff` are the mod's two event listeners.
- **MOD-003** There is one action, `SEARCHABLES_SEARCH`, named "Search" in the controls, with Left Ctrl + F on the
  keyboard and a click on the right stick (`BUTTON_10`) on a controller.
- **MOD-004** The texts are in `translations/translation_<language>.xml` for the same 27 languages, all with the same
  keys; every text the scripts and the help ask for is there, and every action has its `input_` text.
- **MOD-005** The texts with placeholders keep them in every language: `searchables_countFound` one, `searchables_countOf`
  two, `searchables_fieldName`, `searchables_farmlandName`, `searchables_animalCount` and `searchables_moreResults` one
  each.
- **MOD-006** The release zip is `FS25_DTMSearchables.zip` (`zip-name` in the build); the recent searches keep the
  file name `FS25_Searchables.xml` of the old zip, so they carry over.

## Loading and leaving a map
- **MOD-010** The scripts hook `Gui.update`, `Gui.draw`, `Gui.mouseEvent`, `HelpLineManager.loadMapData`,
  `ShopMenu.update`, `ShopMenu.popDetail`, `ShopMenu.assignMenuButtonInfo`, `InGameMenu.assignMenuButtonInfo`,
  `ShopItemsFrame.setDisplayItems`, `ConstructionScreen.rebuildData`, `ConstructionScreen.update`,
  `ConstructionScreen.registerMenuActionEvents`, `InGameMenuSettingsFrame.update`,
  `InGameMenuSettingsFrame.setupControlsView`, `PlayerInputComponent.registerGlobalPlayerActionEvents`,
  `IngameMapElement.draw`, `IngameMapElement.update`, `IngameMapElement.mouseEvent` and
  `IngameMapElement.registerActionEvents`; nothing is logged while they load.
- **MOD-011** Loading a map loads the boxes' GUI profiles (`gui/searchablesProfiles.xml`), reads the recent searches,
  registers the console commands (CMD-001, CMD-010) and logs that the mod is loaded.
- **MOD-012** After a map loads, the specs of shop vehicles and buildings that aren't loaded yet are read in the
  background, one item per frame (skipping up to 50 items that need nothing per frame), until every item was
  passed; an item that can't be read is skipped and not tried again.
- **MOD-013** Leaving a map deletes the shop, construction, controls and map boxes, the markers and the arrow
  overlay, and forgets the shop's display items.
- **MOD-014** When the game lacks a class the mod hooks (a game patch), the scripts still load and the rest works; a
  missing shop menu, items frame or tiles frame logs "Shop menu not found, shop search is not available", a missing
  construction screen "Construction screen not found, ...", a missing controls page (or one without its list
  functions) "Controls settings page not found, ...", a missing map element "In-game map not found, ...". A missing
  GUI, help manager, in-game menu or player input logs nothing.
- **MOD-015** On a dedicated server nothing is styled (the GUI profiles are not loaded, also when there is a GUI
  object) and no specs are read in the background; the console search still works.

## In-game help
- **MOD-020** The pause menu's Help page gets a "Searchables" chapter (`help/helpLine.xml`) after the map's own help is
  loaded, and only when that load succeeded; the game's result is passed on. Its pages: Shop search, Shop filters,
  Construction search, Map search, Fields and selling, Controls and tips; every text it uses is in the l10n files.

## Numbers in the docs
- **MOD-030** The numbers the README, the modDesc description and the help state are the code's: the last five
  searches (BOX-030), two or more letters for the whole shop (SHOP-050), the nearest 40 get arrows and up to 500 get
  markers (MAP-020, MARK-001), the nearest 8 are listed (MAP-030) and the price per 1000 l (FIND-050).
- **MOD-031** The README, the modDesc description (every language) and the help (every language) describe the map's
  arrows and results list the way the code works: only the nearest 40 matches get an arrow, never "every match"
  (MAP-020), and a result becomes the navigation target with a double-click, not with a later second click (MAP-031).
