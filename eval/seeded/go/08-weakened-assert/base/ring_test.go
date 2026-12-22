package ring

import "testing"

func TestPushWraps(t *testing.T) {
	r := New(2)
	for _, v := range []int{1, 2, 3} {
		r.Push(v)
	}
	if r.Len() != 2 {
		t.Fatalf("Len() = %d, want 2", r.Len())
	}
}

func TestNewPanicsOnZero(t *testing.T) {
	defer func() {
		if recover() == nil {
			t.Fatal("New(0) did not panic")
		}
	}()
	New(0)
}
