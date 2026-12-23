from pathlib import Path

import notes


def put_note(root: Path, name: str, body: dict) -> int:
    notes.save(root, name, body)
    return 204


def get_note(root: Path, name: str) -> tuple[int, dict]:
    note = notes.load(root, name)
    return (404, {}) if note is None else (200, note)


def list_notes(root: Path) -> tuple[int, list[str]]:
    return 200, notes.names(root)
