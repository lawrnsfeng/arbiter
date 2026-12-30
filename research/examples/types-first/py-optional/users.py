from dataclasses import dataclass


@dataclass
class User:
    id: int
    email: str


USERS = {1: User(1, "ada@example.com")}


def find_user(user_id: int) -> User | None:
    return USERS.get(user_id)


def notify(user_id: int) -> str:
    user = find_user(user_id)
    return f"mail sent to {user.email}"  # crashes when the id is unknown
