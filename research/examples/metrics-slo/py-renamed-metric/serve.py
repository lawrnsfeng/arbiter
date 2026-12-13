"""Serve one checkout module's metrics on :8000 and keep placing orders, so Prometheus scrapes live series."""

import importlib
import sys
import time

from prometheus_client import start_http_server

mod = importlib.import_module(sys.argv[1])
start_http_server(8000)
while True:
    for paid in (True, True, True, False):
        try:
            mod.place_order(paid)
        except RuntimeError:
            pass
    time.sleep(0.5)
