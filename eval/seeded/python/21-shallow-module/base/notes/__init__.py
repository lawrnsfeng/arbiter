"""Notes kept as JSON files under a root directory, with an index of names."""

from pathlib import Path

from notes import codec, store


def save(root: Path, name: str, note: dict) -> None:
    store.write_raw(root, name, codec.serialize(note))
    store.index_add(root, name)


def load(root: Path, name: str) -> dict | None:
    return codec.parse(store.read_raw(root, name)) if store.exists(root, name) else None


def names(root: Path) -> list[str]:
    return store.index_names(root)
