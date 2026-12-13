package checkout

import "testing"

type fixed bool

func (f fixed) IsEnabled(string) bool { return bool(f) }

func TestCheckoutFlowFlagOn(t *testing.T) {
	if got := CheckoutFlow(fixed(true), []string{"book"}); got != "new" {
		t.Fatalf("flag on, cart with items: got %q, want %q", got, "new")
	}
}

func TestCheckoutFlowFlagOff(t *testing.T) {
	if got := CheckoutFlow(fixed(false), []string{"book"}); got != "legacy" {
		t.Fatalf("flag off, cart with items: got %q, want %q", got, "legacy")
	}
}

func TestCheckoutFlowEmptyCart(t *testing.T) {
	if got := CheckoutFlow(fixed(true), nil); got != "legacy" {
		t.Fatalf("flag on, empty cart: got %q, want %q", got, "legacy")
	}
}
