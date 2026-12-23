from pathlib import Path


def path_for(root: Path, name: str) -> Path:
    return root / f"{name}.json"


def exists(root: Path, name: str) -> bool:
    return path_for(root, name).exists()


def read_raw(root: Path, name: str) -> str:
    return path_for(root, name).read_text()


def write_raw(root: Path, name: str, raw: str) -> None:
    tmp = path_for(root, name).with_suffix(".tmp")
    tmp.write_text(raw)
    tmp.replace(path_for(root, name))


def delete_raw(root: Path, name: str) -> None:
    path_for(root, name).unlink()


def index_add(root: Path, name: str) -> None:
    idx = root / "index.txt"
    names = set(idx.read_text().split()) if idx.exists() else set()
    idx.write_text("\n".join(sorted(names | {name})))


def index_remove(root: Path, name: str) -> None:
    idx = root / "index.txt"
    names = set(idx.read_text().split()) if idx.exists() else set()
    idx.write_text("\n".join(sorted(names - {name})))


def index_names(root: Path) -> list[str]:
    idx = root / "index.txt"
    return idx.read_text().split() if idx.exists() else []
