package csvline

import (
	"flag"
	"os"
	"testing"
)

// The standard-library idiom (see go/src/cmd/gofmt/gofmt_test.go): -update rewrites the golden file.
var update = flag.Bool("update", false, "update testdata/*.golden")

func TestLineGolden(t *testing.T) {
	rows := [][]string{
		{"id", "name", "note"},
		{"1", "Ada", "plain"},
		{"2", "Lovelace, Ada", `said "hi"`},
	}
	var got string
	for _, r := range rows {
		got += Line(r)
	}
	const path = "testdata/lines.golden"
	if *update {
		if err := os.WriteFile(path, []byte(got), 0o644); err != nil {
			t.Fatal(err)
		}
	}
	want, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	if got != string(want) {
		t.Errorf("output differs from %s (run go test -update to accept)\n--- want\n%s--- got\n%s", path, want, got)
	}
}
