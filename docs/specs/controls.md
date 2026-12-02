# Settings > Controls (CTRL)
The search box on the controls page of the settings (`scripts/SearchablesControls.lua`): typing filters the list of
controls by action name, by section or by key. The page builds its list through the game's own list functions; the
mod reads what each row says the way the game fills it, and shows only the matching rows.

## The box
- **CTRL-001** The settings page with the controls list (`InGameMenuSettingsFrame` with a `controlsList`) gets a box on
  its first update; settings pages without that list get none. The placeholder is "Search controls...", the searches
  are remembered under `controls` (BOX-030), and its menu is the in-game menu (BOX-040). The game's own update still
  runs.
- **CTRL-002** The box shows while the controls list is visible, at the right end of the list, level with the page's
  title (CONTROLS), centered in its height; without a title, 8 px above the list but on screen.

## Filtering
- **CTRL-010** A row is found by its section's title and by the texts the game fills into a list cell for it (the
  action's name and its keys), lowercase: `cruise control`, `vehicle`, `ctrl`, `f5`. Rows are read through a row cell
  of the list, never a section header cell, and each row is read once until the page rebuilds its list.
- **CTRL-011** Only words and left-out words filter (`key -lights`); spec filters alone (`hp>200`) leave the list as
  it is. Sections without a matching row are left out.
- **CTRL-012** While a search is active the page's list functions show only the matching sections and rows, and hand
  the game the original section and row to fill, so changing a key works as usual. A row the filtered list doesn't
  have fills nothing.
- **CTRL-013** Each change reloads the list; the count is "<rows shown> of <rows>" (BOX-013), and no count with an
  empty box.
- **CTRL-014** When the page rebuilds its list (a key or the device changed), the rows are read again and the search
  stays.
- **CTRL-015** Leaving the menu clears the search, the filter and the row texts.
- **CTRL-016** A list without rows is left unfiltered.
