USERS = {1: {"id": 1, "email": "ada@example.com"}}


def find_user(user_id):
    return USERS.get(user_id)


def notify(user_id):
    user = find_user(user_id)
    return f"mail sent to {user['email']}"  # same bug, no annotations
