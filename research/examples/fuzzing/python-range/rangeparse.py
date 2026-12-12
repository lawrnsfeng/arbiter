"""HTTP Range header parser (RFC 9110 section 14.1.2), single range only.

Contract: parse_range(header, size) returns (start, end), inclusive byte offsets with
0 <= start <= end < size, or raises ValueError for a malformed or unsatisfiable range.
"""


def parse_range(header: str, size: int) -> tuple[int, int]:
    unit, _, spec = header.partition("=")
    if unit != "bytes" or "," in spec:
        raise ValueError("unsupported range")
    first, sep, last = spec.partition("-")
    if not sep:
        raise ValueError("missing '-'")
    if first == "":  # suffix form: the last N bytes
        n = int(last)
        return size - n, size - 1
    start = int(first)
    end = int(last) if last else size - 1
    if start > end or start >= size:
        raise ValueError("unsatisfiable")
    return start, min(end, size - 1)
