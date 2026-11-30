"""Route table: the only importer of every view, a registry rather than a merge target."""

from .views import daily, hourly, radar

ROUTES = {"/daily": daily.page, "/hourly": hourly.page, "/radar": radar.page}
