from cache.store import Store


def test_put_over_max_evicts_first():
    s = Store(max_entries=1)
    s.put("a", 1)
    s.put("b", 2)
    assert s.get("a") is None and s.get("b") == 2
