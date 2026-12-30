from users import notify


def test_notify_known_user() -> None:
    assert notify(1) == "mail sent to ada@example.com"
