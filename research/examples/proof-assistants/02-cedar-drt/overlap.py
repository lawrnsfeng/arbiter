"""Production code under test: three successive versions of one function.

Ranges are half-open (lo, hi) pairs meaning [lo, hi).
"""


def overlaps_v1(a: tuple[int, int], b: tuple[int, int]) -> bool:
    # bug: compares as if the ranges were closed [lo, hi]
    return a[0] <= b[1] and b[0] <= a[1]


def overlaps_v2(a: tuple[int, int], b: tuple[int, int]) -> bool:
    # the "obvious" fix: strict comparisons; still wrong for empty ranges
    return a[0] < b[1] and b[0] < a[1]


def overlaps_v3(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return max(a[0], b[0]) < min(a[1], b[1])
