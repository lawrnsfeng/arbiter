from receipts.render import Line, render


def test_render_receipt(snapshot):
    assert render([Line("coffee", 2, 250), Line("bagel", 1, 325)]) == snapshot


def test_render_empty(snapshot):
    assert render([]) == snapshot
