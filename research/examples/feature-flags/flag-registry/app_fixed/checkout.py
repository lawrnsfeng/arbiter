from openfeature import api

client = api.get_client()


def checkout_flow() -> str:
    if client.get_boolean_value("new-checkout", False):
        return "new"
    return "legacy"


def search_backend() -> str:
    return "v2"
