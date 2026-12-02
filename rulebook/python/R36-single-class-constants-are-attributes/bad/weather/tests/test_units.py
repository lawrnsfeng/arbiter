from weather.units import MPH_PER_KMH


def test_factor() -> None:
    assert round(100 * MPH_PER_KMH) == 62
