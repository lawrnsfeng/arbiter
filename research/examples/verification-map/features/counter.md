# Counter

A count with `+` and `-` buttons, a free-text Label field, and Escape to reset the count to 0.

## What exists

- counter-increment: `+` adds 1 to the count.
- counter-decrement: `-` subtracts 1; the count can go below 0.
- counter-reset: Escape, pressed anywhere on the page, sets the count to 0.
- counter-label: a text field labelled "Label"; typing in it does not change the count.

## How a user reaches it

The Counter section is at the top of the page on load; there is no route or menu.

## How to drive it

Preconditions: fresh load, count 0.

- Increment: click `button "+"` twice → `#count` reads `2`.
- Decrement: click `button "-"` once → `#count` reads `1`.
- Reset with Escape after several increments: click `button "+"` three times, focus `textbox "Label"`, press Escape →
  `#count` reads `0` and the page logs no error (`pageerror`, console).
- Reset with Escape after one increment: same with one click → `#count` reads `0`.

## What usually lies

- The count is an `<output>`; read its text, not an input value.
- Escape is handled on the document, so it works with focus in the Label field. A reset that "works" after one
  increment says nothing about three or more: drive both.
- An uncaught exception does not change the screen. Watch page errors, not only the count.

## Evidence

- The count text before and after each action.
- The page error and console-error lists after the Escape recipes (empty is the pass).
