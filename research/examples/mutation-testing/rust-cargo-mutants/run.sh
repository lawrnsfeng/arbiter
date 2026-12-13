#!/usr/bin/env bash
# cargo-mutants --in-diff on a Rust twin of the refund case, plus one hand-written drop-guard mutant,
# first with a weak test, then with the fixed test.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export PATH=/tmp/mu-cargo/bin:$PATH   # cargo install --locked --root /tmp/mu-cargo cargo-mutants
rm -rf /tmp/mu-rs; cp -r "$here/base" /tmp/mu-rs; cd /tmp/mu-rs
g() { git -c user.email=x@y -c user.name=x "$@"; }
g init -q; g add -A; g commit -qm base
g apply "$here/change.patch"; g commit -qam change
round() {  # $1 = label
  echo "## $1"
  git diff HEAD~1 > /tmp/mu-rs.diff
  echo "\$ cargo mutants --list --in-diff"; cargo mutants --list --in-diff /tmp/mu-rs.diff
  echo "\$ cargo mutants --in-diff"; cargo mutants --no-shuffle --in-diff /tmp/mu-rs.diff --output /tmp/mu-rs-out 2>&1
  git apply "$here/M1-drop-guard.patch"
  if cargo test -q >/dev/null 2>&1; then r=SURVIVED; else r=caught; fi
  git apply -R "$here/M1-drop-guard.patch"
  echo "hand-written M1-drop-guard: $r"
}
cargo mutants --version
round "weak test: let _ = o.refund(); assert!(o.shipped)"
g apply "$here/fix-test.patch"
round "fixed test: assert!(o.refund().is_err()); assert!(o.shipped && o.paid)"
