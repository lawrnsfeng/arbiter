"""paginate() as added by seeded case python/01-pagination-off-by-one (the defect: `end + 1`)."""


def paginate[T](items: list[T], page: int, per_page: int) -> list[T]:
    """Return the items on 1-based `page`, with `per_page` items per page."""
    if page < 1:
        raise ValueError("page must be >= 1")
    if per_page <= 0:
        raise ValueError("per_page must be positive")
    start = (page - 1) * per_page
    end = start + per_page
    return items[start:end + 1]
