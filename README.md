<p align="center">
  <a href="https://github.com/DTM-Mods"><img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/dtm-header.jpg" alt="DTM Mods by PropaineX & Fennell" width="100%"></a>
</p>

<p align="center">
  <img src="docs/images/icon.png" alt="Searchables icon" width="128">
</p>

<h1 align="center">Searchables</h1>

<p align="center">
  <b>Search as you type, right on the screen, in Farming Simulator 25.</b><br>
  Shop · Construction · Map (with Where's My Stuff built in)
</p>

---

FS25 has hundreds of vehicles, tools and buildings, and finding the one you want means scrolling through category after category. Searchables puts a search box right on the shop, construction and map screens. Click it, start typing, and the list narrows down as you type. There's no hotkey to remember and no pop-up.

![Inside the Amazone brand, 4000 narrows 7 items to 1](docs/images/shop-filter.png)

<p align="center">
  <img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/features.jpg" alt="Features" width="100%">
</p>


### 🛒 Shop
- **Filter any list as you type.** Open a category or a brand and type to narrow it down.
- **Search the whole shop.** On the category, brand, pack or DLC tiles, type two or more letters and every match in the shop appears in one list. Items with your words in their name come first.
- **Searches more than names:** brand, category, DLC, mod name and mod author.
- **Every word counts:** `fendt 700`, `john deere tedder` and `macdon pack` all work.
- **Leave things out:** start a word with `-`. `-mod` hides mod items, `-trailer` hides trailers. `mod` shows only mod items.
- **Used and owned items:** `used` finds second-hand items in the sales list, and price filters use their sale price.
- **Filter by price, horsepower, working width, capacity, weight, speed and power needed**, mixed in with words. See [Spec filters](#-spec-filters) below.
- A match count shows in the box, for example `7 of 42`.

![Typing on the brand tiles searches the whole shop](docs/images/shop-global.png)

### 🐎 Spec filters
Type these in the shop search box, alone or together with words. Every filter works with `>`, `<`, `>=`, `<=`, a range (`6-9`) or an exact number.

| Filter | Examples | Finds |
|---|---|---|
| Price | `$<50k`, `price>100000`, `$100k-200k`, `$144,500` | Shop price |
| Affordable | `affordable` | Everything your farm can pay for right now |
| Horsepower | `hp>200`, `200-300hp`, `250hp`, `300ps` | Engine power |
| Working width | `width>9`, `6-9m`, `width=12` | Headers, cultivators, sprayers, mowers... |
| Capacity | `l>30000`, `l=30000`, `cap 20000-40000` | Trailers, tanks, seeders, sprayers |
| Weight | `t<10`, `t=10`, `weight 5-8` | Weight in tons |
| Speed | `kph>50`, `mph>30`, `50 km/h` | Top speed (working speed for tools) |
| Power needed | `needhp<150` | Tools your tractor can pull (PTO power) |
| Mixed | `fendt hp>300 $<400k`, `trailer l>30000 affordable` | All of them at once |

- Spaces are fine: `hp > 200`, `200 hp`, `$ 100k - 200k`, `6 - 9 m`.
- The short units `t`, `l` and `m` only filter with a comparison or a range (`t<10`, `l>30000`, `6-9m`). On their own they are part of a
  name, so `t7`, `6m` and `l 538` find the T7, the 6M and the L 538.
- Decimals work with a point or a comma: `width>4.5` or `width>4,5`.
- `k` means thousand and `m` after a price means million (`$1.5m`). `€` and `£` work the same as `$`.
- An item with several options (engines, tanks, widths) matches if **any** of them fits, so a 200–300 hp tractor shows up for `hp>280`.
- The price is the shop's base price, before options.
- In store-wide results, the first filter you typed decides the order: `hp>200` lists by horsepower, `$<50k` by price, lowest first.
- On the construction screen, price filters and `affordable` work too.

![fendt hp>300 $<400k finds 4 Fendts, including the 700 Vario](docs/images/shop-hp-price.jpg)

![seeder width>9 finds the 6 seeders wider than 9 m](docs/images/shop-width.jpg)

### 🏗️ Construction
- Type to filter the buildings in **every category and tab** at once: `house`, `silo`, `greenhouse`, `fence`, `cow`.
- **Search by product:** buildings also match their description and the products they use, make, buy, sell or store. `peas` finds every factory that uses or makes peas, and the selling points that buy them.
- Add a price: `silo $<100k`, or `affordable`.

![peas finds 37 of 1026 buildings, like the Preserved Food Factory that uses peas](docs/images/construction-peas.jpg)

<img src="docs/images/construction.png" alt="Construction screen searching house: 61 of 930 buildings" width="360">

### 🎮 Controls
- **Settings → Controls** has a search box next to the CONTROLS title, at the top right. Type an action, a section or a key: `cruise control`, `lights`, `vehicle`, `ctrl`, `f5`.
- Changing a key works as usual while the list is filtered.

### 🗺️ Map: Where's My Stuff
- Type in the box at the top of the map, or press **Ctrl+F**, to find **vehicles, bales, pallets, big bags, buildings, fields and properties**.
- **Find vehicles by license plate.** `AB-123`, `ab 123` and `ab123` all find the same truck.
- The nearest matches get a **big arrow that shrinks down onto them**, so you can spot them at a glance. The nearest 40 get arrows; the rest get a marker dot (up to 500).
- Press **Enter** to center the map on the nearest match.
- **Find fields and properties by number:** type `178` to find field or property 178. A number only matches whole numbers, so `178` won't find 1780.
- **Find an NPC farmer's land:** type their name, e.g. `huber`, to mark every field and property they still own.
- One arrow per piece of land: when field 5 and property 5 both match, only the field gets an arrow.
- **Crops and field work:** fields show their crop and what they need. Search `wheat`, `ready`, `growing`, `withered`, `harvested`, `lime`, `fertilize`, `plow`, `roll`, `weeds` or `stones`, e.g. `wheat ready` or `barley fertilize`.
- **Where to sell:** `sell wheat` marks every selling point that buys wheat, with its price per 1000 l. The best price is marked.
- **Land for sale:** `for sale` marks every property you can buy, with price and size. Add filters: `for sale $<100k ha>5`.
- **Contracts:** `contract` marks fields with a contract you can take or are working on, with type and reward. Narrow it down: `contract harvest`, `contract huber`, `contract $>10k`.
- **Filters on the map:** the shop filters work here too. `wool l>1000` finds only big wool pallets; `fendt hp>200` finds your own big Fendts.
- **Your vehicles:** vehicles show fuel, damage and dirt when they need attention. Search `fuel`, `damaged`, `dirty`, `helper`, `parked` or `leased`, or filter: `fuel<20`, `damage>50`, `dirt>50`.
- **Animals:** pens show how many animals they have and which food, water, straw or cleanliness bars are low: `cows low`.
- **Production:** production points show what they make, which inputs are missing and which outputs are full: `flour`, `missing`, `full`.
- **Stored goods:** `stored wheat` marks every storage holding wheat, with how much. `stored wheat l>10000` for the big ones.
- **Results list:** the nearest 8 matches are listed under the search box with their distance. Click one to move the map there; double-click to make it your navigation target.
- Search by fill type too: `wool`, `round bale`, `wheat`, `field 12`, `property 40`, `owned`.

![Map search for tractor: 38 found, each with an arrow, the nearest 8 listed under the box](docs/images/map-tractor.jpg)

| `sell wheat` | `wheat ready` | `for sale` |
|:---:|:---:|:---:|
| [![sell wheat lists every selling point that buys wheat, with its price](docs/images/map-sell.jpg)](docs/images/map-sell.jpg) | [![wheat ready marks the wheat fields ready to harvest](docs/images/map-wheat-ready.jpg)](docs/images/map-wheat-ready.jpg) | [![for sale lists the properties you can buy, with price and size](docs/images/map-for-sale.jpg)](docs/images/map-for-sale.jpg) |
| Every selling point that buys wheat, with its price | Wheat fields you can harvest now | Land you can buy, with price and size |

<p align="center">
  <img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/how-to-use.jpg" alt="How to use" width="100%">
</p>

| What you do | What happens |
|---|---|
| Click the search box | Start typing (menu hotkeys pause while you type) |
| Type | The list or map updates as you type |
| **Ctrl+F** while walking or driving | Open the map with the cursor in the search box |
| Click in an empty box | Your last five searches are listed: click one to run it again |
| **Enter** or click elsewhere | Stop typing and keep the search |
| **Esc**, or click the **X** at the right of the box | Clear the search |
| **Ctrl+F**, or **right stick click** on a controller | Jump into the search box on the shop, construction or map screen (opens the on-screen keyboard on Steam Deck / Big Picture) |
| Go back, switch tabs or close the screen (shop/construction) | The search clears |

## Cheat sheet

Every special word and filter in one place. Mix them with normal words, e.g. `fendt hp>300 $<400k` or `sell wheat`.

**Works everywhere (shop, construction, map)**

| Type | Does |
|---|---|
| `-word` | Leaves out matches containing the word: `-mod`, `-trailer` |
| `$<50k`, `price>100000`, `$100k-200k`, `$144,500` | Price |
| `affordable` | Only what your farm can pay for right now |

**Shop**

| Type | Does |
|---|---|
| `mod` | Only mod items (`-mod` hides them) |
| `used` | Second-hand items in the sales list |
| `hp>200`, `200-300hp`, `300ps` | Horsepower |
| `needhp<150` | Power a tool needs |
| `width>9`, `6-9m` | Working width |
| `l>30000`, `cap 20000-40000` | Capacity |
| `t<10`, `weight 5-8` | Weight |
| `kph>50`, `mph>30` | Speed |

**Map: what to find**

| Type | Marks |
|---|---|
| a name, brand or plate: `fendt`, `ab123` | Your vehicles |
| `wool`, `round bale`, `pallet`, `big bag` | Bales, pallets and big bags |
| a building name: `silo`, `cow barn` | Your buildings |
| a number: `178` | Field or property 178 |
| `owned` | Your own fields and properties |
| a farmer's name: `huber` | The land an NPC farmer still owns |

**Map: special words**

| Type | Marks |
|---|---|
| `sell wheat` | Selling points that buy wheat, with price; best price marked |
| `stored wheat` | Your storages holding wheat, with how much |
| `for sale` | Land you can buy, with price and size (`for sale $<100k ha>5`) |
| `contract` | Fields with a contract (`contract harvest`, `contract huber`, `contract $>10k`) |
| `wheat`, `ready`, `growing`, `withered`, `harvested` | Fields by crop and growth |
| `lime`, `fertilize`, `plow`, `roll`, `weeds`, `stones` | Fields that need that work |
| `fuel`, `damaged`, `dirty` | Vehicles needing attention (`fuel<20`, `damage>50`, `dirt>50`) |
| `helper`, `parked`, `leased` | Vehicles by what they're doing |
| `low` | Animal pens running low on food, water, straw or cleanliness (`cows low`) |
| `missing`, `full` | Production points missing inputs or with full outputs |
| `l>1000` | Pallets, bales and storages holding more than 1000 l (`wool l>1000`) |
| `ha>5` | Fields and properties bigger than 5 ha |

**Settings → Controls**

| Type | Shows |
|---|---|
| an action: `cruise`, `lights` | Controls with that name |
| a section: `vehicle`, `player` | Every control in that section |
| a key: `ctrl`, `f5`, `space` | Controls bound to that key |

Special words also work in your game's language, e.g. `verkaufen weizen` or `vendre blé`.

## In-game help

Everything above is also in the game: pause menu → **Help** → **Searchables**.

<p align="center">
  <img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/installation.jpg" alt="Installation" width="100%">
</p>

1. Download `FS25_DTMSearchables.zip` from the [latest release](https://github.com/DTM-Mods/FS25_Searchables/releases/latest). Don't unzip it.
2. Put it in your mods folder:
   `Documents\My Games\FarmingSimulator2025\mods`
3. Start the game and tick **Searchables** in your savegame's mod list.

> **Upgrading from `FS25_Searchables.zip`?** Searchables now comes as `FS25_DTMSearchables.zip` (ModHub already had a mod by that file name). Remove the old `FS25_Searchables.zip` so the two don't run side by side. Your settings carry over, and it never saved anything to your savegame, so if the game says the old mod is missing, that's safe to accept.

> **Upgrading from Where's My Stuff?** It's built into Searchables now. Remove `FS25_WheresMyStuff.zip` from your mods folder so the two don't run side by side. If the game warns that Where's My Stuff is missing when you load your savegame, that's safe to accept: it never saved anything to your savegame.

<p align="center">
  <img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/multiplayer.jpg" alt="Multiplayer" width="100%">
</p>

Supported. Everything runs on each player's own screen, so nobody else sees your searches or markers. Buying and placing still go through the game's normal purchase. Like any mod, everyone on the server needs it, and the game offers it for download when players join. On a dedicated server it loads without problems and simply does nothing there.

<p align="center">
  <img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/console-commands.jpg" alt="Console commands" width="100%">
</p>

You don't need these to use the mod; they're extras for checking things and troubleshooting. They only work with the game's developer console switched on:

1. **Close the game.** It rewrites its settings when it exits and would undo the change.
2. Open `Documents\My Games\FarmingSimulator2025\game.xml` in a text editor.
3. Find `<controls>false</controls>` (inside `<development>`) and change it to `<controls>true</controls>`. Save.
4. Start the game and load your savegame. Press **~** (the key left of 1) **twice**: the first press opens chat, the second opens the console.
5. Type a command and press Enter. Capitals matter: `wmsField 33`, not `wmsfield 33`.

| Command | What it does |
|---|---|
| `wmsFind <text>` | The map search, listed nearest first |
| `wmsTarget <number>` | Set one of those results as your map target |
| `wmsField <number>` | Show what the field search reads for a field (crop, growth, lime, fertilizer...) |
| `wmsSummary` | Totals of your pallets, big bags and bales per fill type |
| `wmsList <fillType>` | Every item of one fill type, and where it is |
| `wmsLeftovers` | Bales and pallets lying out on fields |
| `wmsShow <fillType\|ALL\|LEFTOVERS\|EMPTY>` | Mark items on the map |
| `wmsGoto <fillType\|ALL\|LEFTOVERS\|EMPTY>` | Mark items and target the nearest |
| `wmsHide` | Remove the map markers |
| `searchablesMove shop\|construction\|controls <dx> <dy>` | Nudge a search box by a few pixels |
| `searchablesDumpList [seconds]` | Print how the lists on the open screen are built; with seconds, waits first so you can open the screen (for troubleshooting) |
| `searchablesDumpUi` | Print the open screen's layout (for troubleshooting) |
| `searchablesDumpItem` | Print the first entry of the open shop list (for troubleshooting) |

<p align="center">
  <img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/faq.jpg" alt="FAQ" width="100%">
</p>

**Typing a letter opened another menu!**
Click into the box first. Menu hotkeys only pause while the box has a blinking cursor.

**I don't see a search box in the shop.**
It shows on the shop's item lists and on the category, brand, pack and DLC tiles. Shop pages that don't list items have no box.

**Does it work with mod vehicles and mod buildings?**
Yes. Anything in the shop or construction menu can be searched, and you can search by the mod's name or author too.

**Can I search by horsepower, price or width?**
Yes, in the shop: `hp>200`, `$100k-200k`, `width>9`, `l>30000` and more. Price filters also work on the construction screen. See [Spec filters](#-spec-filters).

**My horsepower (or width, capacity...) search missed something.**
These values come from each vehicle's own file. Searchables reads those in the background during your first minute or so in the game. A search made before then still works, but may pause briefly the first time. Mod vehicles that don't list a value can't be found by it.

<p align="center">
  <img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/for-developers.jpg" alt="For developers" width="100%">
</p>

- **Shop:** `ShopItemsFrame.setDisplayItems` is wrapped, so every list the game shows passes through the filter, including refreshes. Store-wide results are shown in the shop's own item list. Buying works exactly as it does from a category.
- **Construction:** after `ConstructionScreen:rebuildData` the full `items[category][tab]` lists are set aside, and the screen gets filtered copies.
- **Map:** `IngameMapElement.update` and `draw` are wrapped to show the box and the arrows.
- **Why everything hooks `update`:** a screen's `onOpen`, `onClose` and `onPageChange` callbacks are bound when the game loads its UI, before any mod, so hooking them does nothing. `update` is called on the screen directly.
- **Menu buttons while typing:** while a box has the cursor, menu button registration is held back and replayed when typing ends. Otherwise the buttons would land in the text input's input context and stop working.

Source layout:

```
scripts/Searchables.lua              shared matching, console commands, lifecycle
scripts/SearchablesSearchBox.lua     the search box element
scripts/SearchablesShop.lua          shop hooks
scripts/SearchablesConstruction.lua  construction hooks
scripts/WheresMyStuff*.lua           map search, scanning, markers
gui/                                 box layout and profiles
```

<p align="center">
  <img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/patch-notes.jpg" alt="Patch notes" width="100%">
</p>

Older builds and their notes are in [PATCH_NOTES.md](PATCH_NOTES.md) and on the [releases page](https://github.com/DTM-Mods/FS25_Searchables/releases).

### 1.8.2.10

- Fixed: the map help said to click a result again to make it your navigation target; it takes a double-click (within 0.4 s). The help now says so, in every language.
- Fixed: a player without a farm (a spectator, or after leaving a farm) no longer keeps the old markers and count when searching on the map; the box clears them.
- The description and the map help now say that only the nearest 40 matches get an arrow; the rest get a marker dot (up to 500).

### 1.8.2.9

- Fixed: `sell <goods>` and `stored <goods>` on the map now leave out matches with a `-word`, as everywhere else (`sell wheat -mill`, `stored wheat -grain`). `sell` also takes price filters, compared with the price per 1000 l (`sell wheat $>400`); other filters find no selling point. The best price is still marked against every buyer.
- Fixed: `wmsGoto` with something the farm doesn't have (e.g. `wmsGoto milk`) or a bad farm id now answers with the error. Before, it set the nearest marker of an earlier search as the target and answered "Target set".

### 1.8.2.8

- Fix: model names such as T7, 6M or L 538 are found by name. The short units t, l and m only act as weight, capacity and width filters with a comparison or a range (`t>7`, `l<700`, `6-9m`); `12m`, `10t` and `30000l` on their own are now search words (use `width=12`, `t=10`, `l=30000`).
- Fix: typing a number on the map finds the field, property, model or license plate with that number, and no longer things that merely show it in their label (fuel %, liters, price, hectares, animal count, contract reward).
- Numbers can be typed with a decimal comma: `width>4,5` means 4.5 and `$<1,5k` means 1,500. A comma before exactly three digits is still a thousands separator (`$144,500`).
- Fix: a search box that opens with a search already in it (the map box showing your last search) shows only the X, not the pen underneath it.
- Offline tests (`tests/test_offline.py`, 33 tests), run by every build.

### 1.8.2.7

- New title: Searchables. The description is now in all 27 game languages.
- Description in GIANTS' ModHub layout (category, price, upkeep or hotkeys at the top).
- New mod icon in the ModHub standard.

### 1.8.2.6

- Updated for the current game version: modDesc descVersion 116 (the game build of 2026-10-27; GIANTS TestRunner 0.9.24 accepts only 116).

### 1.8.2.5

- Passes the GIANTS ModHub TestRunner: errors are no longer hidden (they show in the log), the icon and map markers are compressed textures, and the mod list icon is a .dds.

### 1.8.2.4

- Searchables is now **DTM Searchables**, in `FS25_DTMSearchables.zip` (ModHub already had a mod by the old file name). Remove the old `FS25_Searchables.zip` from your mods folder so the two don't run side by side. Your settings carry over, and it never saved anything to your savegame. Nothing else changed.

### 1.8.2.3

- The author now shows as **DTM Mods, Fennell** in the mod list.

### 1.8.2.2

- A search with a field state ("wheat ready", "growing", "withered", "harvested") only looks at fields. On a map without wheat fields, "wheat ready" listed production points whose product lists happened to hold both words.

### 1.8.2.1

- New mod icon in the DTM Mods style. Nothing else changed.

<p align="center">
  <img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/credits.jpg" alt="Credits" width="100%">
</p>

Made by **Fennell**. Where's My Stuff by Fennell, now part of Searchables.

<p align="center">
  <img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/license.jpg" alt="License" width="100%">
</p>

MIT, see [LICENSE](LICENSE).

---

<p align="center">
  <a href="https://github.com/DTM-Mods"><img src="https://raw.githubusercontent.com/DTM-Mods/.github/main/assets/dtm-intro.gif" alt="DTM Mods by PropaineX & Fennell" width="420"></a><br>
  <sub>Part of <a href="https://github.com/DTM-Mods">DTM Mods</a> (Designed To Manage) by PropaineX & Fennell</sub><br><br>
  <a href="https://ko-fi.com/dtmmods"><img src="https://img.shields.io/badge/Ko--fi-support%20DTM%20Mods-1F4D3A?logo=kofi&logoColor=F4F1E8" alt="Support DTM Mods on Ko-fi"></a>
  <a href="https://www.paypal.com/donate/?business=dtmmods%40gmail.com&amp;no_recurring=0&amp;item_name=DTM+Mods&amp;currency_code=USD"><img src="https://img.shields.io/badge/PayPal-donate-1F4D3A?logo=paypal&logoColor=F4F1E8" alt="Donate to DTM Mods with PayPal"></a><br>
  <a href="https://www.youtube.com/@DTMMods"><img src="https://img.shields.io/badge/YouTube-videos-1F4D3A?logo=youtube&logoColor=F4F1E8" alt="DTM Mods on YouTube"></a>
  <a href="https://dtmmods.itch.io"><img src="https://img.shields.io/badge/itch.io-our%20mods-1F4D3A?logo=itchdotio&logoColor=F4F1E8" alt="DTM Mods on itch.io"></a>
  <a href="https://www.kingmods.net/en/profile/dtmmods"><img src="https://img.shields.io/badge/KingMods-our%20mods-1F4D3A" alt="DTM Mods on KingMods"></a>
</p>
