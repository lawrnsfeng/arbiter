def base(page: int, size: int, total: int) -> tuple[int, int]:
    """
    pre: page >= 1 and size >= 1 and total >= 0
    """
    start = min((page - 1) * size, total)
    return start, min(start + size, total)


def head(page: int, size: int, total: int) -> tuple[int, int]:
    """
    pre: page >= 1 and size >= 1 and total >= 0
    """
    start = (page - 1) * size
    return start, min(start + size, total)
