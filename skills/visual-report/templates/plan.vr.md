@meta kind=plan date=2026-12-20 sample=true

# Backup retention: plan waits on one cost question

The plan keeps the newest backups per user and deletes the rest nightly. One cost question and one example still need the owner.

@status state=partial label="Round 3: 1 question, 1 example open" next="Answer Q4, then confirm E3"

@needs
| decide | Q4. Keep 1 or 7 backups? | Seven backups cost about 7x the storage | #decisions |
| decide | V2. Keep the 03:00 UTC nightly sweep? | The owner model decided it (depth: richer) | #decisions |
| check | E3. No backups: nothing deleted | Unconfirmed example from the planner | #trace |

## How does it roll out? {#rollout}

@graph id=rollout-graph title="Rollout order" direction=right
| retention | Retention setting | requirement |
| sweep | Nightly sweep | requirement |
| keep | Keep N newest? | decision |
| backup | backup service | module |
| keep > retention | sets N |
| retention > sweep | must ship first |
| sweep > backup | deletes through |

## What does it touch? {#impact}

@graph id=impact-graph title="Edited and affected modules" direction=right
| backup | backup service | module | | modified |
| settings | settings store | store | | modified |
| restore | restore screen | ui |
| settings > backup | retention N |
| backup > restore | lists backups |

| Behaviour at risk | Why |
|---|---|
| `TestRestore › when two backups exist › lists the newest first` | the sweep shrinks the list |
| `TestBackup › when retention is 1 › keeps only the newest` | new rule, flips from absent |

## What was decided, and by whom? {#decisions}

| Decision | Chosen | Decided by | Rejected |
|---|---|---|---|
| Where the setting lives | per user | owner (2026-12-19) | global |
| When the sweep runs | 03:00 UTC nightly | owner model (depth: richer) | on every backup |
| Restore list order | newest first | recommendation accepted | oldest first |

## Which test proves each AC? {#trace}

@trace
| AC1 | TestBackup › when retention is 1 › keeps only the newest | check | `internal/backup/sweep.go` | `internal/backup/sweep_test.go` |
| AC2 | TestBackup › when the user has no backups › deletes nothing | check | `internal/backup/sweep.go` | `internal/backup/sweep_test.go` |

## What changed since the last round? {#round-diff fold}

- Q3 answered: the setting is per user.
- V1 kept: the restore list shows the newest first.

## What is still unknown? {#unknowns fold}

- Whether old backups on the legacy bucket count toward N.
