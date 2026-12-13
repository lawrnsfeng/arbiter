"""List golden/snapshot files a diff changes together with production code, and print their hunks.

Usage: python golden_cochange.py <repo> <base> <head>
A golden that changes in the same diff as the code it records is a claim that the new output is right; a reviewer
must check that claim against a contract, because the test run alone cannot (the test was regenerated to pass).
"""

import re
import subprocess
import sys

# shortcut: path patterns only; inline snapshots (toMatchInlineSnapshot, insta inline) need a hunk scan of test files
GOLDEN = re.compile(r"(^|/)(__snapshots__/|testdata/.*\.golden$)|\.(snap|ambr|golden)$|\.approved\.[^/]+$")
TEST = re.compile(r"(^|/)(tests?/|__tests__/)|(^|/)test_[^/]*\.py$|_test\.(py|go)$|\.(test|spec)\.[cm]?[jt]sx?$")


def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=True).stdout


def main(repo: str, base: str, head: str) -> int:
    changed = git(repo, "diff", "--name-only", f"{base}..{head}").split()
    golden = [p for p in changed if GOLDEN.search(p)]
    code = [p for p in changed if not GOLDEN.search(p) and not TEST.search(p)]
    print(f"changed: {len(changed)} files; production code: {code or 'none'}; golden: {golden or 'none'}")
    if not golden:
        print("verdict: no golden changed; the existing goldens are the oracle for this diff")
        return 0
    if not code:
        print("verdict: golden changed without production code (serializer, test input or tool upgrade); check why")
        return 1
    print("verdict: CO-CHANGE - the diff rewrites the oracle that would judge it; each hunk below is a behaviour claim")
    for p in golden:
        hunk = git(repo, "diff", "-U0", f"{base}..{head}", "--", p)
        print(f"--- {p}")
        print("\n".join(ln for ln in hunk.splitlines() if ln[:1] in "+-" and not ln.startswith(("+++", "---"))))
    return 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
