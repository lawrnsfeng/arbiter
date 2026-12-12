"""Does arbiter's A8 trigger fire on added flag-evaluation lines? Run from the arbiter repo root."""

from arbiter.triggers import A8_LINE, A8_PATH

ADDED = {
    "src/pricing.py": 'if client.get_boolean_value("new-coupon-rules", False):',
    "src/payments.ts": 'return (await client.getBooleanValue(FLAG, true)) ? "new" : "legacy";',
    "src/checkout.go": 'if flags.IsEnabled("new-checkout") && len(cart) > 0 {',
    "src/invoiceEmailer.js": "if( featureDecisions.includeOrderCancellationInEmail() ){",  # Hodgson's decision-object style
    "src/settings.py": 'NEW_CHECKOUT = os.environ.get("NEW_CHECKOUT", "0") == "1"',
    "config/flags.yaml": "new-checkout: {kind: release, expires: 2027-01-31}",
}
for path, line in ADDED.items():
    fired = bool(A8_PATH.search(path) or A8_LINE.search(line))
    print(f"A8 {'fires' if fired else 'silent'}: {path}: {line}")
