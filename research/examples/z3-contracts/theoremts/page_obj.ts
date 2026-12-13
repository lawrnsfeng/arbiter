import { requires, ensures, output, integer } from 'theoremts'

// Slice bounds [start, end) of one page of `total` items.
export function pageBounds(page: number, size: number, total: number): { start: number; end: number } {
  requires(integer(page) && page >= 1)
  requires(integer(size) && size >= 1)
  requires(integer(total) && total >= 0)
  ensures(0 <= output().start && output().start <= output().end && output().end <= total)
  const start = (page - 1) * size
  const end = start + size
  return { start, end: Math.min(end, total) }
}

export function pageBoundsFixed(page: number, size: number, total: number): { start: number; end: number } {
  requires(integer(page) && page >= 1)
  requires(integer(size) && size >= 1)
  requires(integer(total) && total >= 0)
  ensures(0 <= output().start && output().start <= output().end && output().end <= total)
  const start = Math.min((page - 1) * size, total)
  const end = start + size
  return { start, end: Math.min(end, total) }
}
