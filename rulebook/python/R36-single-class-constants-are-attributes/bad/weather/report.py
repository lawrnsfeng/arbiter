import importlib

import weather.beaufort

from .units import KNOTS_PER_KMH


def wind_line(speed_kmh: float) -> str:
    knots = speed_kmh * KNOTS_PER_KMH
    return f"{knots:.0f} kn, force {weather.beaufort.force(speed_kmh)}"


def dew_line(temp_c: float, humidity: float) -> str:
    maths = importlib.import_module("weather.dewpoint")
    return f"dew point {maths.dewpoint(temp_c, humidity):.1f}"
