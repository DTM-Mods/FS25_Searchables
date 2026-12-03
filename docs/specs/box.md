# The search box (BOX)
The text box every screen gets (`scripts/SearchablesSearchBox.lua`, laid out by `gui/searchBox.xml` and
`gui/searchablesProfiles.xml`): how it is made, how typing in it works, its count, clearing, focus, the recent
searches under it, and why menu buttons wait while it is typed in.

## The box
- **BOX-001** A box is loaded from `gui/searchBox.xml` into the screen's view (the view the game loaded for that
  screen's class, else the screen's first element) as its last child, so it is drawn on top and gets the mouse
  first; the game's own elements stay where they are. The screen is the text input's target.
- **BOX-002** When the screen has no view, the layout file can't be loaded, or the layout has no `searchablesInput`, an
  error is logged ("has no view", "Could not load", "could not be created"), no box is made and nothing is left behind
  in the view.
- **BOX-003** The layout: a text input of 320 x 31 px with 16 px text, at most 40 characters, no profanity filter, and
  a click outside ending the typing like Enter (`enterWhenClickOutside`). Its icon box holds a pen and an X
  (`gui.cross`); a placeholder and a count text sit on the box. Every `searchables*` profile the layout uses is in
  `gui/searchablesProfiles.xml`, and every id the script looks up is in the layout.
- **BOX-004** The box's size includes the icon box that sticks out 31 px on its right.
- **BOX-005** Deleting a box removes it from the view; deleting it again, or after the game deleted the screen, does
  nothing.

## Typing
- **BOX-010** The placeholder shows while the box is empty and not being typed in.
- **BOX-011** The owner is told about every change of the text once; the text is checked on every update, so pasted
  text (which raises no callback) counts too.
- **BOX-012** The pen shows in an empty box and the X once there is text, never both, also when a box has text on its
  very first update.
- **BOX-013** The count reads "<n> of <total>", "<n> found" without a total or when everything is shown,
  "nothing found" for 0, and nothing when cleared.
- **BOX-014** Esc empties the box and tells the owner. A left click on the X of a box with text empties it on mouse up
  (mouse down on it only takes the click); that click doesn't reach the game. Other clicks go to the game.
- **BOX-015** Enter stops typing and keeps the text, and hands it to the owner after telling it about any change (the
  map searches at once, MAP-011).
- **BOX-016** An owner can empty the box quietly, without being told, when it resets its own state (leaving a page).

## Focus
- **BOX-020** The Search action puts the cursor in a visible box and opens the on-screen keyboard where the platform
  has one (Steam Deck, Big Picture); a hidden box takes no focus.
- **BOX-021** Hiding a box stops the typing.
- **BOX-022** When an owner had to let go of the input to change pages, the box picks typing up again without the
  short key delay (no typed key gets lost); a fresh start keeps the delay, so the key of the hotkey that opened it
  isn't typed.

## Recent searches
- **BOX-030** Each box with a recent key (`shop`, `construction`, `controls`, `map`) remembers its last 5 searches,
  newest first. A search typed again moves to the top (compared in any case), the text is trimmed, and blank
  searches are not kept.
- **BOX-031** A search is remembered when the typing ends.
- **BOX-032** The searches are saved to `modSettings/FS25_Searchables.xml` in the player's profile
  (`searchables.recent(i)` with `box` and `text`) on every change, and read back when a map loads, at most 5 per box.
- **BOX-033** While an empty, visible box is typed in, its recent searches are listed under it (6 px gap, 24 px rows,
  15 px text) on a black background at 80%: "Recent searches" in gray, then the searches in white; the row under the
  mouse is highlighted and its text yellow. The list is drawn after the whole screen; the game's own drawing still
  runs. Nothing is listed while not typing, once there is text, or without a recent key.
- **BOX-034** A left click on a recent search types it into the box and runs it; the box keeps the cursor and the
  click doesn't reach the game.
- **BOX-035** The recent list sits neatly under the box and over the screen behind it. [manual]

## Menu buttons while typing
- **BOX-040** While a box of the shop menu or the in-game menu is typed in, that menu's registration of its bottom
  buttons (`assignMenuButtonInfo`) waits: it would land in the text input's input context, which is thrown away when
  typing ends. When typing ends after a held registration, the buttons of the current page are registered
  (`updateButtonsPanel`) once; typing that ends with nothing held registers nothing. Other menus are not held back.
- **BOX-041** An owner can be told when typing ends (the construction screen re-registers its actions, BUILD-020).
- **BOX-042** While a box has the cursor, typed letters don't trigger the menu's hotkeys. [manual]
