"""Consumer: the billing service reads a user from the user service."""

import requests


def greeting(base_url: str, user_id: int) -> str:
    body = requests.get(f"{base_url}/users/{user_id}", timeout=5).json()
    return f"Hello, {body['name']}"  # the only field billing depends on
