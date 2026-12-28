# List and detail

A list of three items with a badge that counts them, a detail view per item, and Delete per row.

## What exists

- list-rows: rows Apple, Banana, Cherry, each with a link and a Delete button.
- list-badge: the number next to "Items" equals the number of rows.
- detail-open: an item link opens its detail view (heading = item name) at `#detail-<id>`.
- detail-back: the detail's "Back" link returns to the list at `#list`.
- list-delete: Delete removes its row and lowers the badge by exactly 1.

## How a user reaches it

- The list is below the counter on load.
- A detail opens from an item link; the address shows `#detail-<id>`.
- The list comes back by the detail's "Back" link, by the browser's Back or Forward, or by typing `#list`.

## How to drive it

Preconditions: fresh load, three rows, badge 3.

- Open: click `link "Banana"` → heading "Banana", the list is hidden, the URL ends `#detail-2`.
- Back link: click `link "Back"` → the list is visible, the URL ends `#list`, three rows, badge 3.
- Browser Back: open `link "Apple"`, then go back in history → the list is visible, three rows, badge 3.
- Delete after each return: click the first `button "Delete"` → two rows, badge 2. Repeat on a fresh load for both
  return paths.

## What usually lies

- The Back link and the browser's Back take different code paths; a pass on one says nothing about the other.
- The badge is text set by code, not computed from the rows; compare it with the row count after every Delete.
- A detail for a deleted item shows the heading "Gone", not an error.

## Evidence

- URL hash, visible view (list or detail), row count and badge text after each step.
- For Delete: row count and badge both before and after.
