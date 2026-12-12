#!/usr/bin/env bash
# Standard library only; runs in a scratch module and writes verbatim outputs next to this script.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d /tmp/golden-go.XXXX)
cp "$HERE"/csvline.go "$HERE"/csvline_test.go "$HERE"/csvline_contract_test.go "$W"/
cd "$W" && mkdir testdata
go mod init example.com/csvline > /dev/null 2>&1
G() { go test -count=1 "$@" 2>&1 | sed -e "s#$W#<scratch>#g" -e 's/\t[0-9.]*s$//' -e 's/ ([0-9.]*s)$//'; }

go version > "$HERE/00-version.out"
G -run TestLineGolden -update > "$HERE/01-record.out"
cp testdata/lines.golden "$HERE/lines.golden"
sed -i 's/strings.ReplaceAll(f, `"`, `""`)/f/' csvline.go     # the regression: quotes no longer doubled
G -run TestLineGolden > "$HERE/02-regression-caught.out"
cp "$HERE/csvline.go" csvline.go                             # the fix
G -v > "$HERE/03-fixed.out"
sed -i 's/strings.ReplaceAll(f, `"`, `""`)/f/' csvline.go     # same bug, golden re-recorded with -update
cp testdata/lines.golden before.golden
G -run TestLineGolden -update > "$HERE/04-bug-approved.out"
diff -u before.golden testdata/lines.golden | sed 's/^\(---\|+++\) \([^\t]*\).*/\1 \2/' >> "$HERE/04-bug-approved.out"
G -v > "$HERE/05-contract-test-catches.out"
rm -rf "$W"
