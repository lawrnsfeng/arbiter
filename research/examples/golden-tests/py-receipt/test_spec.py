from receipt import build


def test_line_total_rounds_half_up() -> None:
    # from the module contract, not from a recorded run: 3 x 0.335 = 1.005, half up -> 1.01
    r = build([("tea", 3, "0.335")])
    assert r["lines"] == ["tea 3 x 0.335 = 1.01"]
    assert r["total"] == "1.01"
