from web.handlers import get_note, list_notes, put_note


def test_put_then_get(tmp_path):
    assert put_note(tmp_path, "a", {"text": "hi"}) == 204
    assert get_note(tmp_path, "a") == (200, {"text": "hi"})
    assert list_notes(tmp_path) == (200, ["a"])


def test_missing_note_is_404(tmp_path):
    assert get_note(tmp_path, "nope") == (404, {})
