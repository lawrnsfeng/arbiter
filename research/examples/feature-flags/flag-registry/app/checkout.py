from openfeature import api

client = api.get_client()


def checkout_flow() -> str:
    if client.get_boolean_value("new-chekout", False):
        return "new"
    return "legacy"


def search_backend() -> str:
    return "v1" if client.get_boolean_value("old-search", False) else "v2"
