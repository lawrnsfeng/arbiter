import deal


@deal.pre(lambda page, size, total: page >= 1 and size >= 1 and total >= 0)
@deal.ensure(lambda page, size, total, result: 0 <= result <= total)
def start_chained(page: int, size: int, total: int) -> int:
    return (page - 1) * size


@deal.pre(lambda page, size, total: page >= 1 and size >= 1 and total >= 0)
@deal.ensure(lambda page, size, total, result: result[0] <= result[1])
def bounds_tuple(page: int, size: int, total: int) -> tuple:
    start = (page - 1) * size
    return (start, min(start + size, total))
