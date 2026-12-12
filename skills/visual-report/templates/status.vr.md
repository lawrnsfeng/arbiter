@meta kind=status date=2026-12-11

# Benchmark: 16 of 20 PRs reviewed in both arms

Both arms are on langflow 6044, the largest Python PR. Disk ran low and was freed; nothing has failed.

@status state=running label="16 of 20 PRs per arm" next="Rescore both arms together when the last PR finishes"

@needs
| check | Keep 10 GB free on / | Each Python review copies the repo twice |

## Where is each stage? {#stages}

@stages
| Fetch snapshots | done | 13 repositories | 6 min |
| Review, new arm | running | 16 of 20 PRs | 3 h 50 min |
| Review, old arm | running | 17 of 20 PRs | 3 h 45 min |
| Joint rescore | pending | one judge for both arms | |
| Report | pending | | |

## What happened so far? {#log fold}

@callout level=warning title="Low disk"
| Free space fell to 4.5 GB during langflow 6044. The Go build cache (8.6 GB, rebuildable) was deleted; 14 GB is free now. |
