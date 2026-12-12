package csvline

import "testing"

// Written from the package contract (RFC 4180), not from a recorded run.
func TestQuoteInsideQuotedFieldIsDoubled(t *testing.T) {
	got := Line([]string{`said "hi"`})
	want := "\"said \"\"hi\"\"\"\n"
	if got != want {
		t.Errorf("Line(%q) = %q, want %q", `said "hi"`, got, want)
	}
}
