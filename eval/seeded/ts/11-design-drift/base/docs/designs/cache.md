# Cache design

`src/cache.ts` holds at most `maxEntries` entries. When a put would go over that, the store evicts the
least recently used entry, and a `get` counts as a use.
