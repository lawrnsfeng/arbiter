from typing import Tuple


class Depot: ...


class Courier: ...


class Manifest: ...


class Invoice: ...


class Carrier: ...


def _route_for(parcel_id: str) -> tuple[Depot, Courier]:  # expect: R40
    depot = Depot.nearest(parcel_id)
    return depot, Courier.on_shift(depot)


def dispatch(parcel_id: str) -> None:
    depot, courier = _route_for(parcel_id)
    courier.collect(depot)


def load_shipment(code: str) -> Tuple[Manifest, carriers.Carrier, Invoice]:  # expect: R40
    ...


async def fetch_handover(parcel) -> tuple["Depot", "Courier"]:  # expect: R40
    ...


def split_route(parcel):  # expect-llm: R40
    depot = Depot.lookup(parcel.origin)
    courier = Courier.assigned(parcel)
    return depot, courier


# split (C6): every caller uses one part of the tuple
def _station_and_reading(line: str) -> tuple[str, float]:  # expect: R40
    station, _, value = line.partition("=")
    return station.strip(), float(value)


def stations(lines: list[str]) -> set[str]:
    return {_station_and_reading(line)[0] for line in lines}


def hottest(lines: list[str]) -> float:
    readings = []
    for line in lines:
        _, value = _station_and_reading(line)
        readings.append(value)
    return max(readings)


def parcel_window(parcel) -> tuple[Depot, Courier]:  # expect: R40
    """Structured parts, but each caller keeps only one: split, not a dataclass."""
    return Depot.nearest(parcel.origin), Courier.on_shift(parcel.origin)


def depot_label(parcel) -> str:
    depot, courier = parcel_window(parcel)
    return depot.name


def size_and_weight(parcel) -> tuple[int, int]:  # expect-llm: R40
    """The two parts are computed independently; callers that need one still pay for both."""
    volume = parcel.width * parcel.height * parcel.depth
    grams = sum(item.grams for item in parcel.items)
    return volume, grams


def quote(parcel) -> int:
    volume, grams = size_and_weight(parcel)
    return volume // 1000 + grams // 500


async def fetch_manifest(code: str) -> tuple[str, int]:  # expect: R40
    """Async variant: the caller awaits it and keeps only the title."""
    record = await registry.lookup(code)
    return record.title, record.pieces


async def manifest_title(code: str) -> str:
    title, _ = await fetch_manifest(code)
    return title
