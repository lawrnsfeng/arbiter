"""Beaufort scale lookup, reached by an absolute import from one module."""  # expect: R36

LIMITS_KMH = (1, 6, 12, 20, 29, 39, 50, 62, 75, 89, 103, 118)


def force(speed_kmh: float) -> int:
    return sum(1 for limit in LIMITS_KMH if speed_kmh >= limit)
