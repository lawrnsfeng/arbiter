/** The list without the item `id`. */
export function remove(items, id) {
  return items.filter((it) => it.id !== id);
}

/** The name of item `id`, or "Gone" once it is deleted. */
export function title(items, id) {
  return items.find((it) => it.id === id)?.name ?? "Gone";
}
