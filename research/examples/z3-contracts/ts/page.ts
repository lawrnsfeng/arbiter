/**
 * Slice bounds [start, end) of one page of `total` items.
 * @pre  Number.isInteger(page) && page >= 1 && Number.isInteger(size) && size >= 1 && Number.isInteger(total) && total >= 0
 * @post 0 <= start && start <= end && end <= total && end - start <= size
 */
export function pageBounds(page: number, size: number, total: number): [number, number] {
  const start = (page - 1) * size;
  const end = start + size;
  return [start, Math.min(end, total)];
}

export function pageBoundsFixed(page: number, size: number, total: number): [number, number] {
  const start = Math.min((page - 1) * size, total);
  const end = start + size;
  return [start, Math.min(end, total)];
}
