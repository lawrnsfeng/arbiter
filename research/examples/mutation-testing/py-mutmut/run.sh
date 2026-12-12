#!/usr/bin/env bash
# mutmut 3 on eval/seeded/python/09-clean-refund-guarded (base + change.patch).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export PATH=/tmp/mutation-testing-venv/bin:$PATH
"$here/../prepare.sh" python 09-clean-refund-guarded /tmp/mu-py09
cd /tmp/mu-py09
printf '[mutmut]\nsource_paths=shop\n' > setup.cfg   # mutmut cannot guess "shop/"
mutmut run >/dev/null 2>&1 || true                    # progress spinner only; results below
mutmut results --all true > "$here/results.out"
for i in 1 2 3 4 5; do mutmut show "shop.order.xǁOrderǁrefund__mutmut_$i"; done > "$here/refund-mutants.out"
