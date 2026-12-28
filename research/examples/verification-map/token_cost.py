"""Q4: tokens an agent reads for one change (README + one area file) vs the whole map, per map.

Counts with tiktoken's cl100k_base, a proxy: Claude's tokenizer differs, the ratio is what matters.
Usage: uv run --with tiktoken python token_cost.py <features-dir> [<features-dir> ...]
"""

import sys
from pathlib import Path

import tiktoken

ENC = tiktoken.get_encoding("cl100k_base")


def tokens(p: Path) -> int:
    return len(ENC.encode(p.read_text()))


for d in map(Path, sys.argv[1:]):
    readme = d / "README.md"
    areas = sorted(p for p in d.glob("*.md") if p.name != "README.md")
    per = [tokens(p) for p in areas]
    whole = tokens(readme) + sum(per)
    one = tokens(readme) + round(sum(per) / len(per))
    print(f"{d}: {len(areas)} area files; README {tokens(readme)} tokens; area files {min(per)}-{max(per)} "
          f"(mean {round(sum(per) / len(per))}); README + one mean area = {one}; whole map = {whole}; "
          f"ratio {whole / one:.1f}x")
