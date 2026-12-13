"""Properties of paginate(), read off its docstring. IMPL=pager_buggy|pager_fixed pytest test_paginate.py"""

import importlib
import os

from hypothesis import given, settings
from hypothesis import strategies as st

paginate = importlib.import_module(os.environ["IMPL"]).paginate

ci = settings(derandomize=True, database=None)


@ci
@given(st.lists(st.integers()), st.integers(1, 10))
def test_pages_partition_the_list(items: list[int], per_page: int) -> None:
    """Round trip: the pages, concatenated in order, give back the list, and no page is over-full."""
    pages = [paginate(items, p, per_page) for p in range(1, len(items) // per_page + 2)]
    assert all(len(pg) <= per_page for pg in pages)
    assert [x for pg in pages for x in pg] == items


def test_example_from_the_patch() -> None:
    """The example test the change shipped with: it passes on both versions."""
    assert paginate([1, 2, 3], 5, 2) == []
