"""Report text; the unit factors it alone needed now live here."""

import calendar

from .stations import station_name

KNOTS_PER_KMH = 0.539957


def wind_line(station_id: str, speed_kmh: float) -> str:
    return f"{station_name(station_id)}: {speed_kmh * KNOTS_PER_KMH:.0f} kn"


def month_name(month: int) -> str:
    return calendar.month_name[month]
