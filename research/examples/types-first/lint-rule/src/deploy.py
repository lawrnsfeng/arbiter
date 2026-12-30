import subprocess

import sandbox


def tag(version: str) -> None:
    subprocess.run(["git", "tag", version], check=True)


def push() -> None:
    sandbox.run(["git", "push", "--tags"], timeout=60)
