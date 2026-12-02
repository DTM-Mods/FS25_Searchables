# Specs

What Searchables must do, as numbered requirements. The offline tests in `tests/` name the IDs they check
(`python tests/test_offline.py`); `spec_coverage.py` lists the requirements no test covers (DTM-Mods/.github,
`ci/README.md`, section "Specs"), and the CI build runs it with `spec-check: strict`.

New work starts here: change the spec first, then the code and the tests. A requirement that is dropped is
struck through and stays (`~~**QRY-012**~~ Retired in 1.9.0.0, replaced by QRY-031.`); its number is never used again.

| File | Area | IDs |
|------|------|-----|
| [query.md](query.md) | Search words and filters: how typed text is read, amounts, how text and values match | `QRY-` |
| [box.md](box.md) | The search box itself: layout, typing, count, clearing, focus, recent searches, menu buttons | `BOX-` |
| [shop.md](shop.md) | The shop: what an item is found by, spec values, item lists, whole-shop results | `SHOP-` |
| [construction.md](construction.md) | The construction screen: filtering every category and tab | `BUILD-` |
| [controls.md](controls.md) | Settings > Controls: filtering the controls list | `CTRL-` |
| [map.md](map.md) | The map's search box: when it searches, arrows, the results list, quick find | `MAP-` |
| [find.md](find.md) | What the map search finds: vehicles, stock, buildings, storage, selling points, fields, land, contracts | `FIND-` |
| [markers.md](markers.md) | The map markers of the results | `MARK-` |
| [console.md](console.md) | The console commands (`searchables*`, `wms*`) | `CMD-` |
| [package.md](package.md) | modDesc, texts, hooks, loading, leaving a map, the in-game help, numbers in the docs | `MOD-` |

Tags at the end of a requirement: `[manual]` only checkable in the game (no test needed), `[todo]` planned, not built.

Written in American English, like everything the player reads (color, center, liter; cover crop, not `catch crop`):
the spec check reports British spellings and terms.
