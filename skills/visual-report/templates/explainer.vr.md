@meta kind=explainer repo=arbiter date=2026-12-11 sample=true

# How an arbiter review runs

A review starts at the CLI, runs finder agents over review units, checks every candidate with evidence, and writes one report. Nothing reaches the report without passing the gates or a verifier.

## What are the parts? {#parts}

@graph id=pipeline title="arbiter review pipeline"
| group entry | Entry |
| group review | Review |
| group evidence | Evidence |
| cli | CLI | actor | entry |
| pipeline | Pipeline | service | review |
| agents | Finder agents | service | review |
| findings | Findings tally | module | review |
| gates | Gates | service | evidence |
| sandbox | Sandbox | external | evidence |
| report | Report writer | module | |
| rundir | Run directory | store | |
| cli > pipeline | diff range |
| pipeline > agents | review units |
| agents > findings | candidates |
| pipeline > gates | build, lint, test |
| gates > sandbox | commands | dashed |
| findings > report | verified findings | emphasis |
| report > rundir | report.json, report.md |

@steps id=tour diagram=pipeline
| The CLI takes a diff range | `arbiter run --base` picks the commits to review. | cli |
| The pipeline splits the change | It cuts the diff into review units and starts the gates. | pipeline |
| Finders propose candidates | Each unit gets finder passes; their candidates merge by location. | agents |
| Gates run the project's checks | Build, lint, type and test commands run in a sandbox. | gates |
| The tally keeps what holds | Candidates need evidence or verifier votes to stay. | findings |
| The report is written | One JSON and one Markdown file land in the run directory. | report |

@about diagram=pipeline
| pipeline | note | Owns the run: it cuts the diff, starts the gates and calls the finders per unit. |
| pipeline | ask | Why do the gates start before the finders finish? | Gate results are evidence the tally needs; running them in parallel saves the wait. |
| findings | note | Merges candidates by location and keeps only those with evidence or verifier votes. |
| findings | open | Should a candidate with one vote and no evidence be shown as a hint? |
| sandbox | note | Runs project commands with no network; its output is evidence, never a finding by itself. |

## How does one finding get verified? {#one-finding}

@sequence id=verify title="Each candidate through the verifier"
| actor f | Finder |
| actor t | Tally |
| actor v | Verifier |
| f > t | candidates at file:line | async |
| phase | Evidence |
| loop | each candidate |
| t > v | ask for a vote |
| v > v | read code around the line |
| alt | the code shows the problem |
| v > t | TRUE_POSITIVE + reason | return |
| else | no evidence |
| v > t | FALSE_POSITIVE + reason | return |
| end |
| end |

## Words used here {#glossary fold}

@facts
| Review unit | A slice of the diff reviewed on its own. |
| Candidate | A possible finding before verification. |
| Gate | A project command (build, lint, test) whose result counts as evidence. |
