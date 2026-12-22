import json


def parse(raw: str) -> dict:
    return json.loads(raw)


def serialize(note: dict) -> str:
    return json.dumps(note, indent=2, sort_keys=True)
