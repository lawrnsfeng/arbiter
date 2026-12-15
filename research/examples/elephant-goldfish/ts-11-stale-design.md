**#2 · evolvability · docs · verified** `src/cache.ts:10`: design is stale: docs/designs/cache.md still states that a get counts as a use for LRU eviction, but the code and the commit 'perf(cache): skip the reorder on every get' now make get a plain lookup.

<details><summary>Evidence and fix</summary>

Trigger: The design document still says get counts as a use, while the code no longer does.
Sources: design:docs/designs/cache.md; docs/designs/cache.md:1
Fix: update the design (design correction)

</details>

