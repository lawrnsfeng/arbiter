import deal


@deal.pre(lambda page, size, total: page >= 1 and size >= 1 and total >= 0)
@deal.ensure(lambda page, size, total, result: 0 <= result[0] and result[0] <= result[1] and result[1] <= total)
def page_bounds(page: int, size: int, total: int) -> tuple:
    start = (page - 1) * size
    end = start + size
    return (start, min(end, total))


@deal.pre(lambda page, size, total: page >= 1 and size >= 1 and total >= 0)
@deal.ensure(lambda page, size, total, result: 0 <= result[0] and result[0] <= result[1] and result[1] <= total)
def page_bounds_fixed(page: int, size: int, total: int) -> tuple:
    start = min((page - 1) * size, total)
    end = start + size
    return (start, min(end, total))
