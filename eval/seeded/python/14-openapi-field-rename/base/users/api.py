"""POST /users handler; the wire contract is openapi.yaml."""

from typing import Any

_users: list[dict[str, Any]] = []


def create_user(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Validate a NewUser payload and return (status, User or error body)."""
    missing = [k for k in ("full_name", "email") if not payload.get(k)]
    if missing:
        return 400, {"error": f"missing: {', '.join(missing)}"}
    user = {"id": len(_users) + 1, "full_name": payload["full_name"], "email": payload["email"]}
    _users.append(user)
    return 201, user
