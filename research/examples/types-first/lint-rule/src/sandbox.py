import subprocess


def run(cmd: list[str], timeout: int) -> str:
    return subprocess.run(cmd, timeout=timeout, capture_output=True, text=True, check=True).stdout
