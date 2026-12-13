"""Fixed copy of rangeparse.py: the suffix form is clamped and a zero-length suffix is rejected."""


def parse_range(header: str, size: int) -> tuple[int, int]:
    unit, _, spec = header.partition("=")
    if unit != "bytes" or "," in spec:
        raise ValueError("unsupported range")
    first, sep, last = spec.partition("-")
    if not sep:
        raise ValueError("missing '-'")
    if first == "":  # suffix form: the last N bytes; RFC 9110: a longer suffix means the whole body
        n = int(last)
        if n <= 0:
            raise ValueError("unsatisfiable")
        return max(size - n, 0), size - 1
    start = int(first)
    end = int(last) if last else size - 1
    if start > end or start >= size:
        raise ValueError("unsatisfiable")
    return start, min(end, size - 1)
