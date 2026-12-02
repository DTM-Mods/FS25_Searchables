# Search words and filters (QRY)
What a typed search turns into, and when a text or a value matches it. Every box (shop, construction, controls,
map) reads its text this way (`Searchables.parseQuery` and the matching functions in `scripts/Searchables.lua`);
what each screen matches it against is in its own area.

## Words
- **QRY-001** The typed text is lowercased with the game's `utf8ToLower` and split at whitespace into words; blank
  text (or no text) has no words.
- **QRY-002** A text matches when every word appears somewhere in it, in any order and any case. Words are plain
  text: `.`, `(` and other Lua pattern characters have no special meaning.
- **QRY-003** A word of two or more characters that starts with `-`, and not `-` followed by a digit or a dot, leaves
  out everything whose text contains the rest of the word (`-mod`, `-trailer`). A search of only such words keeps
  everything without them.
- **QRY-004** A search without words, filters and left-out words is empty: a list filtered by it is the game's own
  list (the same table, not a copy).

## Filters
- **QRY-010** A filter is a keyword with an amount. The keywords and what they filter: `price` and `$` (price),
  `needhp` and `reqhp` (power needed), `hp` and `ps` (horsepower), `width` and `m` (working width), `capacity`,
  `cap`, `liters` and `l` (capacity), `weight` and `t` (weight), `speed`, `km/h`, `kmh`, `kph` and `mph` (speed),
  `ha` (area), `fuel`, `damage` and `dirt` (a vehicle's condition in percent).
- **QRY-011** In front of the amount go `price`, `$`, `needhp`, `reqhp`, `hp`, `ps`, `width`, `capacity`, `cap`, `l`,
  `weight`, `t`, `speed`, `kmh`, `kph`, `mph`, `ha`, `fuel`, `damage`, `dirt`; behind it `$`, `hp`, `ps`, `m`,
  `liters`, `l`, `t`, `km/h`, `kmh`, `kph`, `mph`, `ha`. `needhp<150` is power needed (not horsepower) and
  `kmh<=40` is speed (not width).
- **QRY-012** The amount: `>`, `>=`, `<` or `<=` and a number filter above or below it (`>` and `<` leave out the
  number itself); `=` and a number, or a bare number, match exactly that number; `a-b` matches from the lower to the
  higher of the two, typed either way round (`hp300-200` is 200 to 300). A `:` right after the keyword is skipped
  (`hp:200`).
- **QRY-013** `mph` amounts are turned into km/h (x 1.609344), the unit the game stores: `mph>30` is speed over
  48.28 km/h.
- **QRY-014** The one-letter units `t`, `l` and `m` only make a filter with a comparison or a range (`t>7`, `>7t`,
  `t=7`, `7-9t`, `t7-9`, `6-9m`, `l<=700`). With a bare number they stay search words, so `t7`, `6m`, `12m`,
  `30000l`, `10t` and `t:7` find model names (the T7, the 6M). `$` and the keywords of two or more letters also
  filter with a bare number (`$250k`, `250hp`, `300ps`, `50km/h`, `30000liters`).
- **QRY-015** Spaces may be typed around comparisons, ranges and keywords: `hp > 200`, `200 hp`, `hp 200`,
  `$ 100k - 200k`, `width >= 9`, `cap 20000-40000`, `weight 5-8` and `50 km/h` read as if typed without them. A
  one-letter unit is only joined to an amount next to a comparison or a range (`> 7 t`, `5-10 t`, `t 5-10`,
  `6 - 9 m`, `l <= 700`), so in `fendt 700 l`, `claas t 560`, `l 538` and `12 m` the number stays a word.
- **QRY-016** `€` and `£` are read as `$`; a `%` right after a digit is dropped (`fuel<20%` is `fuel<20`).
- **QRY-017** `affordable`, or the word in the player's language (`searchables_affordable`), is a price filter up to
  the farm's current money (`g_currentMission:getMoney()`); without a mission it is a plain search word.
- **QRY-018** Half-typed filters are ignored instead of searched as words, so a list doesn't empty out while one is
  typed: a keyword alone (`hp`, `$`, `t`), a keyword with only a comparison (`hp>`, `width>`, `t>`) and a range
  without its end (`200-`, `t7-`). A plain number (`724`) stays a word, and so do `fuel`, `damage` and `dirt` on
  their own (they find vehicles in that condition, see FIND-011).
- **QRY-019** Words, filters and left-out words mix in any order (`fendt hp>300 $<400k`,
  `trailer l>30000 affordable`, `$<100k -silo`).

## Amounts
- **QRY-020** An amount is digits with `.` and `,`, optionally followed by `k` (thousand) or `m` (million): `50k` is
  50,000 and `1.5m` 1,500,000.
- **QRY-021** A comma followed by exactly three digits is a thousands separator (`144,500`, `1,500`); any other comma is
  a decimal comma (`4,5` is 4.5, `1,50` is 1.5, `1,2345` is 1.2345, `1,5k` is 1,500, `12,5m` is 12,500,000).
- **QRY-022** Dots followed by groups of exactly three digits are thousands separators (`144.500`, `1.234.567`); any
  other dot is a decimal point (`1.5`).
- **QRY-023** Anything else is no amount: `abc`, `12x`, `k`, `-5`, `1..2` and empty text.

## Matching values
- **QRY-030** A thing has a range of values, lowest to highest (a tractor sold with 150 to 237 hp engines); it
  matches a filter when any value of the range fits: `hp>200` and `hp>=237` find it, `hp>237` and `hp<150` don't.
- **QRY-031** A thing matches only when it matches every filter; a thing without the filtered value (a trailer for
  `hp>1`) never matches that filter.
