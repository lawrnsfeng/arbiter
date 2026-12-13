package checkout

// Flags is the flag client the service uses.
type Flags interface{ IsEnabled(key string) bool }

// CheckoutFlow picks the checkout flow; "new-checkout" is a release flag.
func CheckoutFlow(flags Flags, cart []string) string {
	if flags.IsEnabled("new-checkout") && len(cart) > 0 {
		return "new"
	} else {
		return "legacy"
	}
}
