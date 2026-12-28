# Fixture feature map

Behaviour-level map of the T-77 fixture page (`research/examples/ui-fuzzing/app/`). An agent reads this index, opens
the area file whose source paths match the change, and drives what it lists. Source paths are globs relative to the
fixture root (`research/examples/ui-fuzzing/`).

## Baseline preconditions

- Serve the page: `python3 -m http.server <port> --bind 127.0.0.1 --directory app`, then open `http://localhost:<port>/`.
- Ready means the heading "Counter" and the list heading "Items 3" are visible.
- Start every recipe from a fresh load: count 0, three rows (Apple, Banana, Cherry), badge 3.
- Prefer roles and accessible names (`button "+"`, `link "Apple"`, `link "Back"`, `button "Delete"`) over positions.
- Proof is the action and the resulting state: the visible text, plus a second read after a reload or a history move
  where the area file asks for one.

## Areas

| area | file | source paths |
|---|---|---|
| counter | [counter.md](counter.md) | `app/index.html` |
| list-detail | [list-detail.md](list-detail.md) | `app/index.html` |

## Sweep order

1. counter: increment, decrement, Escape reset.
2. list-detail: open a detail, return by the in-app Back link and by the browser's Back, delete a row each time.
