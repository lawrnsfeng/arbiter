"""Research fixture for T-77: a line-echo CLI that crashes on astral-plane input.

Planted bug: any character above U+FFFF (an emoji, for example) raises and the
process exits 1, as a program that encodes to UCS-2 would.
"""

import sys


def main() -> int:
    print("echo> ", end="", flush=True)
    for line in sys.stdin:
        text = line.rstrip("\n")
        if any(ord(ch) > 0xFFFF for ch in text):
            raise ValueError(f"cannot encode {text!r} as UCS-2")
        print(f"you said: {text}")
        print("echo> ", end="", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
