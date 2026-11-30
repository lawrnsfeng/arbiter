from .forecast_pb2 import AlertMessage
from .stations import station_name

PLUGINS = {"rain": "weather.plugins.rain:RainPlugin"}


def send(station_id: str, message: AlertMessage, outbox: list[str]) -> None:
    outbox.append(f"{station_name(station_id)}: {message.body}")
