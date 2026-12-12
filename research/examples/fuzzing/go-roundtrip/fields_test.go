package fields

import (
	"slices"
	"testing"
)

// FuzzRoundTrip checks the package contract Split(Join(fs)) == fs on two fields.
func FuzzRoundTrip(f *testing.F) {
	f.Add("a", "b")
	f.Add("x,y", "z")
	f.Fuzz(func(t *testing.T, a, b string) {
		in := []string{a, b}
		if got := Split(Join(in)); !slices.Equal(got, in) {
			t.Fatalf("Split(Join(%q)) = %q", in, got)
		}
	})
}
