"""Deck exercise: a second input that breaks parse_range's contract, checked on both versions."""

import rangeparse
import rangeparse_fixed

for mod in (rangeparse, rangeparse_fixed):
    try:
        print(mod.__name__, "bytes=-0, size 10 ->", mod.parse_range("bytes=-0", 10))
    except ValueError as e:
        print(mod.__name__, "bytes=-0, size 10 -> ValueError:", e)
