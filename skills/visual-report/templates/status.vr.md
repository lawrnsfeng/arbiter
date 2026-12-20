@meta kind=status date=2026-12-11 sample=true

# Example run: stage 2 of 4 is running

The example run is in its review stage on both arms. Disk ran low once and was freed; nothing has failed.

@status state=running label="Stage 2 of 4: review" next="Start the joint rescore when both review arms finish"

@needs
| check | Keep enough disk free on / | Each review copies the repository twice |

## Where is each stage? {#stages}

@stages
| Fetch inputs | done | every example repository | 5 min |
| Review, arm A | running | N of M items | 1 h |
| Review, arm B | running | N of M items | 1 h |
| Joint rescore | pending | one judge for both arms | |
| Report | pending | | |

## What happened so far? {#log fold}

@callout level=warning title="Low disk"
| Free space fell below the safe level during one large item. A rebuildable cache was deleted; the run continued. |
