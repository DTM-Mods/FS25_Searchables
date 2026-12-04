<p align="center">
  <img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/patch-notes.jpg" alt="Patch notes" width="100%">
</p>

## 1.8.2.10

- Fixed: the map help said to click a result again to make it your navigation target; it takes a double-click (within 0.4 s). The help now says so, in every language.
- Fixed: a player without a farm (a spectator, or after leaving a farm) no longer keeps the old markers and count when searching on the map; the box clears them.
- The description and the map help now say that only the nearest 40 matches get an arrow; the rest get a marker dot (up to 500).

## 1.8.2.9

- Fixed: `sell <goods>` and `stored <goods>` on the map now leave out matches with a `-word`, as everywhere else (`sell wheat -mill`, `stored wheat -grain`). `sell` also takes price filters, compared with the price per 1000 l (`sell wheat $>400`); other filters find no selling point. The best price is still marked against every buyer.
- Fixed: `wmsGoto` with something the farm doesn't have (e.g. `wmsGoto milk`) or a bad farm id now answers with the error. Before, it set the nearest marker of an earlier search as the target and answered "Target set".

## 1.8.2.8

- Fix: model names such as T7, 6M or L 538 are found by name. The short units t, l and m only act as weight, capacity and width filters with a comparison or a range (`t>7`, `l<700`, `6-9m`); `12m`, `10t` and `30000l` on their own are now search words (use `width=12`, `t=10`, `l=30000`).
- Fix: typing a number on the map finds the field, property, model or license plate with that number, and no longer things that merely show it in their label (fuel %, liters, price, hectares, animal count, contract reward).
- Numbers can be typed with a decimal comma: `width>4,5` means 4.5 and `$<1,5k` means 1,500. A comma before exactly three digits is still a thousands separator (`$144,500`).
- Fix: a search box that opens with a search already in it (the map box showing your last search) shows only the X, not the pen underneath it.
- Offline tests (`tests/test_offline.py`, 33 tests), run by every build.

## 1.8.2.7

- New title: Searchables. The description is now in all 27 game languages.
- Description in GIANTS' ModHub layout (category, price, upkeep or hotkeys at the top).
- New mod icon in the ModHub standard.

## 1.8.2.6

- Updated for the current game version: modDesc descVersion 116 (the game build of 2026-10-27; GIANTS TestRunner 0.9.24 accepts only 116).

## 1.8.2.5

- Passes the GIANTS ModHub TestRunner: errors are no longer hidden (they show in the log), the icon and map markers are compressed textures, and the mod list icon is a .dds.

## 1.8.2.4

- Searchables is now **DTM Searchables**, in `FS25_DTMSearchables.zip` (ModHub already had a mod by the old file name). Remove the old `FS25_Searchables.zip` from your mods folder so the two don't run side by side. Your settings carry over, and it never saved anything to your savegame. Nothing else changed.

## 1.8.2.3

- The author now shows as **DTM Mods, Fennell** in the mod list.

## 1.8.2.2

- A search with a field state ("wheat ready", "growing", "withered", "harvested") only looks at fields. On a map without wheat fields, "wheat ready" listed production points whose product lists happened to hold both words.

## 1.8.2.1

- New mod icon in the DTM Mods style. Nothing else changed.
