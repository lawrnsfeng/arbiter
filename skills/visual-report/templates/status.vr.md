@meta kind=status date=2026-12-11 updated=2026-12-11T09:40+07:00 sample=true

# Example run: stage 2 of 4 is running

The example run is in its review stage on both arms. Disk ran low once and was freed; nothing has failed.

@status state=running label="Stage 2 of 4: review" next="Start the joint rescore when both review arms finish"

@needs
| check | Keep enough disk free on / | Each review copies the repository twice | #machine |

@stats
| Items done | 7/20 |
| Active | 2 |
| Need you | 1 |
| Free memory | 9.1 GB |
| Lanes open | 2 | another: no |

## Where is each stage? {#stages}

@stages
| Fetch inputs | done | every example repository | 5 min |
| Review, arm A | running | N of M items | 1 h |
| Review, arm B | running | N of M items | 1 h |
| Joint rescore | pending | one judge for both arms | |
| Report | pending | | |

## Which items are open? {#items}

| Item | Status | Phase | Note |
|---|---|---|---|
| [#12 Cache keys](https://example.com/12) | {run:running} | {phase:5/7 build} | lane a |
| [#14 Retry policy](https://example.com/14) | {bad:failed} | {phase:4/7 gate} | test timeout |
| [#15 Docs](https://example.com/15) | {wait:queued} | {phase:1/7 triage} | |

### What finished before this run? {fold}

| Item | Status | Note |
|---|---|---|
| [#9 Logging](https://example.com/9) | {good:done} | merged 2026-12-09 |

## Is the machine keeping up? {#machine}

@gauges title="Resources"
| Memory committed | 22.1 | 31.2 | GB | | | 9.1 GB free |
| segment | in use | 12.1 |
| segment | promised | 6 |
| segment | reserve | 4 |
| CPU pressure | 3.2 | 100 | % | 25 | 50 | avg10 |
| Disk used | 410 | 512 | GB | 384 | 460 | / |

### Raw readings {fold}

```text
heavy-gate: MemAvailable 9300 MB · reserve 4096 MB · promised to running jobs 6144 MB
```

## What happened so far? {#log fold}

@log
| 12-11 09:31 | warn | disk | Free space fell below the safe level; a rebuildable cache was deleted |
| 12-11 08:02 | done | #9 | Merged |
