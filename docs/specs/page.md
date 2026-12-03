# The ModMux page (PAGE)
ModMux's page in the ESC menu: nine tabs over one list and a details panel, with the buttons along the bottom following
the selected line. What a tab shows and what its buttons do comes from the tab models (the other areas); this area is the
page itself.

## Adding the page
- **PAGE-001** On ModMux's first update after the mission loaded, when the game has a GUI and isn't a dedicated server,
  the page is added to the ESC menu once, right after the finances page (or at the end), with the tab icon
  `gui/modMux_tabIcon.dds`, and `[ModMux] page added to the ESC menu` is printed. When the menu can't take new pages a
  warning is logged and no page is added.
- **PAGE-002** The page shows in the ESC menu with its icon, its tab bar and its layout as drawn in
  `gui/ModMuxFrame.xml`. [manual]
- **PAGE-003** When the map is left the page is let go: a HUD scan that ends or a new verdict no longer rebuilds it.
- **PAGE-004** Every element of the page and of its list rows whose name or id starts with `mmImg_` gets the image
  `gui/modMux_ui.dds` (the whole 64 px image), each element once.

## Tabs
- **PAGE-010** The tabs, in this order: OVERVIEW, CONFLICTS, KEYS, ERRORS, LIVE, VEHICLE, PERFORMANCE, REVIEW,
  PROFILES. The page opens on OVERVIEW.
- **PAGE-011** A tab's text adds the number of things that wait on it, `<TAB> (<n>)`: CONFLICTS the pairs that need a
  look, KEYS the clashes between mods that aren't dismissed, ERRORS the error entries of mods, REVIEW the findings that
  aren't dismissed; no number when it is 0.

## Buttons and dialogs
- **PAGE-020** Button slots 1 to 6 are the inputs MENU_ACCEPT, MENU_EXTRA_1, MENU_EXTRA_2, MENU_ACTIVATE, MENU_CANCEL and
  MENU_EXTRA_3, after the back button. The selected row's buttons come first; the tab's own buttons fill the slots the
  row leaves free; they are shown in slot order.
- **PAGE-021** A pressed button runs, the tab is built again, and what it asks for is shown: a yes / no question (its
  action only on yes), a text input (with the default text, 40 characters at most, Save; without a text dialog the
  default is taken), an info box, or another tab (and view).

## The list and the details
- **PAGE-030** The list keeps the selected row (by id) when the tab is built again, else selects the first row; the
  empty text shows only when there are no rows; column heads, the line above the list and the footer come from the tab.
- **PAGE-031** The details panel wraps its lines at spaces to 60 characters (following lines indented two more, longer
  words cut), and shows 24 lines at most, the last one `...` when there is more.
- **PAGE-032** Colors of texts: green 0.47 0.70 0.06, yellow 0.91 0.69 0.13, red 0.89 0.36 0.30, gray 0.55 0.55 0.55;
  a text without a color gets its own color back.
- **PAGE-033** VEHICLE and PERFORMANCE are built again every 500 ms while shown; the tab texts are updated with every
  build of the other tabs and when a tab is opened. A HUD scan that ends while the page is open rebuilds it.
- **PAGE-034** The footer says in red that safe mode is on and why (or that the levers come back on with the next load
  once resumed), else in yellow `<n> change(s) wait for the next load. Save and restart the game to apply them.`, else
  that picks, rankings and parking apply on the next load and nothing is waiting.
