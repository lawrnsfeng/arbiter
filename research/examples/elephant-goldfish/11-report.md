Design documents checked: `docs/designs/cache.md` (design)

...
**#1 · R4 · logic · proven E4** `cache/store.py:12`: get() no longer marks the key as most recently used, so LRU eviction in put() removes an entry that was just read instead of the true least recently used entry.

<details><summary>Evidence and fix</summary>

Trigger: store = Store(max_entries=2); put('a', 1); put('b', 2); get('a'); put('c', 3). After the get, 'a' is still the least recently used entry, so put('c') evicts 'a'. A get-then-put sequence should evict 'b'.
...

```
AssertionError: b should be evicted
E       assert 2 is None
E        +  where 2 = get('b')
```


**Restore LRU recency on get** (lines 12-12)

```suggestion
        if key not in self._d:
            return None
        self._d.move_to_end(key)
        return self._d[key]
```


