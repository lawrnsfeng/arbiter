# How does a nightly batch stream statement lines to the bank and back?

A left-to-right activity (flow=right) with two-dimensional partitions (UML 2.5.1 §15.6.4, Fig. 15.72): lanes Shop and Bank become rows, bands Night and Morning become columns. A «stream» expansion region (§16.12.4) passes each statement line on as soon as it is ready, and the refunds export starts at 02:00 from an accept time event. A combined decision and merge (§15.3.4, Fig. 15.34) retries a rejected upload, and a combined join and fork (Fig. 15.31) waits for both files before two parallel steps.

@activity id=batch title="Nightly statement batch, left to right" flow=right
| lane shop | Shop |
| lane bank | Bank |
| band night | Night |
| band morning | Morning |
| initial start | | shop, night |
| time nightly | at 02:00 | shop, night |
| action orders | Export orders | shop, night |
| action refunds | Export refunds | shop, night |
| join files | | shop, night |
| action upload | Upload file | shop, night |
| decision sent | | shop, night |
| expansion lines | stream | bank, morning |
| pin lines-in | lines | in |
| pin lines-out | lines | out |
| action match | Match line | lines |
| final end | | shop, morning |
| action archive | Archive files | shop, morning |
| orders --> files |
| refunds --> files |
| start --> orders |
| nightly --> refunds |
| files --> upload |
| files --> archive |
| upload --> sent |
| sent --> upload | [rejected] |
| sent --> lines-in | [accepted] |
| lines-in --> match |
| match --> lines-out |
| lines-out --> end |
