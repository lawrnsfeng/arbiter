# Cache design

`cache/store.py` holds at most `max_entries` entries. When a put would go over that, the store evicts the
least recently used entry, and a `get` counts as a use.
