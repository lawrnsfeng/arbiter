def page_bounds(page: int, size: int, total: int) -> tuple[int, int]:
    """Slice bounds [start, end) of one page of `total` items.

    pre: page >= 1
    pre: size >= 1
    pre: total >= 0
    post: 0 <= __return__[0] <= __return__[1] <= total
    post: __return__[1] - __return__[0] <= size
    """
    start = min((page - 1) * size, total)
    end = start + size
    return start, min(end, total)
