from users.api import create_user


def test_create_user():
    status, body = create_user({"full_name": "Ada Lovelace", "email": "ada@example.com"})
    assert status == 201
    assert body["full_name"] == "Ada Lovelace"


def test_create_user_missing_email():
    status, body = create_user({"full_name": "Ada Lovelace"})
    assert status == 400
    assert body == {"error": "missing: email"}
