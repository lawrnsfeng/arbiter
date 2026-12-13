def page_bounds_base(page: int, size: int, total: int) -> tuple[int, int]:
    """Base version: clamps start to total."""
    start = min((page - 1) * size, total)
    end = min(start + size, total)
    return start, end


def page_bounds_head(page: int, size: int, total: int) -> tuple[int, int]:
    """HEAD version, committed as 'refactor: simplify page_bounds, no behaviour change'."""
    start = (page - 1) * size
    return start, min(start + size, total)


def _domain(page: int, size: int, total: int) -> bool:
    return page >= 1 and size >= 1 and total >= 0


def base_in_domain(page: int, size: int, total: int) -> tuple[int, int] | None:
    return page_bounds_base(page, size, total) if _domain(page, size, total) else None


def head_in_domain(page: int, size: int, total: int) -> tuple[int, int] | None:
    return page_bounds_head(page, size, total) if _domain(page, size, total) else None
