"""Atheris fuzz target for parse_range. RANGE_IMPL=rangeparse_fixed selects the fixed module."""

import os
import sys

import atheris

with atheris.instrument_imports():
    impl = __import__(os.environ.get("RANGE_IMPL", "rangeparse"))


def test_one_input(data: bytes) -> None:
    fdp = atheris.FuzzedDataProvider(data)
    size = fdp.ConsumeIntInRange(1, 1000)
    header = fdp.ConsumeUnicodeNoSurrogates(32)
    try:
        start, end = impl.parse_range(header, size)
    except ValueError:
        return  # the documented rejection
    # oracle from the docstring contract, not from the code
    assert 0 <= start <= end < size, f"{header!r} size={size} -> ({start}, {end})"


if __name__ == "__main__":
    atheris.Setup(sys.argv, test_one_input)
    atheris.Fuzz()
