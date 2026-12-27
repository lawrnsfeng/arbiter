@meta kind=status date=2026-12-11 updated=2026-12-11T09:40+07:00 sample=true

# Example run: stage 2 of 4 is running

The example run is in its review stage on both arms. Disk ran low once and was freed; nothing has failed.

@status state=running label="Stage 2 of 4: review" next="Start the joint rescore when both review arms finish"

@needs
| check | Keep enough disk free on / | Each review copies the repository twice | #machine |

@stats
| Items done | 7/20 | | running | +3 vs 08:00 | 2,3,4,4,5,7 |
| Active | 2 | both review arms | |
| Need you | 1 | disk check | partial |
| Free memory | 9.1 GB | | | −2.4 GB vs 08:00 | 11.5,11,10.2,9.8,9.1 |
| Lanes open | 2 | another: no |

## Where is each stage? {#stages}

@stages
| Fetch inputs | done | every example repository | 5 min |
| Review, arm A | running | N of M items | 1 h |
| Review, arm B | running | N of M items | 1 h |
| Joint rescore | pending | one judge for both arms | |
| Report | pending | | |

## Which items are open? {#items}

| Item | Status | Phase | Gate time |
|---|---|---|---|
| [#12 Cache keys](https://example.com/12) | {run:running} | {phase:5/7 build} | 41 min {spark:30,35,38,41} |
| [#14 Retry policy](https://example.com/14) | {bad:failed} | {phase:4/7 gate} | 63 min {spark:40,52,58,63} |
| [#15 Docs](https://example.com/15) | {wait:queued} | {phase:1/7 triage} | |

### What finished before this run? {fold}

| Item | Status | Wall time | Note |
|---|---|---|---|
| [#9 Logging](https://example.com/9) | {good:done} | 38 min | merged 2026-12-09 |
| [#2 Config loader](https://example.com/2) | {good:done} | 52 min | merged 2026-12-01 |
| [#3 Lint rules](https://example.com/3) | {good:done} | 17 min | merged 2026-12-02 |
| [#4 Retry jitter](https://example.com/4) | {bad:failed} | 71 min | flaky test, reopened |
| [#5 Docs index](https://example.com/5) | {good:done} | 9 min | merged 2026-12-03 |
| [#6 Cache stats](https://example.com/6) | {good:done} | 44 min | merged 2026-12-04 |
| [#7 Log rotation](https://example.com/7) | {good:done} | 26 min | merged 2026-12-05 |
| [#8 Queue metrics](https://example.com/8) | {caution:partial} | 58 min | half merged |
| [#10 Token refresh](https://example.com/10) | {good:done} | 33 min | merged 2026-12-10 |
| [#11 CLI help](https://example.com/11) | {good:done} | 12 min | merged 2026-12-10 |
| [#13 Error codes](https://example.com/13) | {good:done} | 47 min | merged 2026-12-11 |
| [#16 Schema check](https://example.com/16) | {good:done} | 21 min | merged 2026-12-11 |

## Is the machine keeping up? {#machine}

@gauges title="Resources"
| Memory committed | 22.1 | 31.2 | GB | | | 9.1 GB free |
| segment | in use | 12.1 |
| segment | promised | 6 |
| segment | reserve | 4 |
| CPU pressure | 3.2 | 100 | % | 25 | 50 | avg10 |
| Disk used | 410 | 512 | GB | 384 | 460 | / |

Free disk fell to ==6 GB at 09:20==, under the 10 GB the reviews need; clearing the cache brought it back.

@line id=mem title="Memory over the run" unit=GB series="In use,Committed" origin=measured
| 08:00 | 9.8 | 16.2 |
| 08:20 | 10.4 | 18 |
| 08:40 | 11.9 | 20.5 | review arm B starts |
| 09:00 | 12.3 | 21.4 |
| 09:20 | 12.8 | 22.6 | cache cleared |
| 09:40 | 12.1 | 22.1 |

### Raw readings {fold}

```text
heavy-gate: MemAvailable 9300 MB · reserve 4096 MB · promised to running jobs 6144 MB
```

## What happened so far? {#log fold}

@log
| 12-11 09:31 | warn | disk | Free space fell below the safe level; a rebuildable cache was deleted |
| 12-11 08:02 | done | #9 | Merged |
