# metrics-slo examples

All runs on 2026-12-12, Linux x86-64 (WSL2). Each example has a defect version and a fixed version; the defect run
fails and the fixed run passes. Outputs (`*.out`) are verbatim, with the exit code appended by the shell as `exit=N`.
Tools came from scratch locations only: venv `/tmp/metrics-slo-venv`, npm dir `/tmp/metrics-slo-ts`, Go module
`/tmp/metrics-slo-go`, Docker images. Nothing was installed into arbiter.

| Example | Language | Defect | Command | Tool and version | Output |
|---|---|---|---|---|---|
| `py-renamed-metric/` | Python | A refactor renames the failure counter `checkout_orders_failed_total` to `checkout_failures_total`; the alert `CheckoutFailuresHigh` still queries the old name and can never fire | (a) `python metric_names.py checkout_base > names-base.out`, same for `checkout_head`, then `diff names-base.out names-head.out`. (b) `python serve.py checkout_head &` plus `docker run --network host -v $PWD/prometheus.yml:/etc/prometheus/prometheus.yml:ro prom/prometheus:v3.5.0`, wait 15 s, then `docker run --network host -v $PWD:/w -w /w ghcr.io/cloudflare/pint:latest pint --no-color lint alerts.yml` (and `alerts_fixed.yml`) | Python 3.13.15, prometheus-client 0.26.0, Prometheus 3.5.0, pint 0.90.0 (image digest `sha256:deb5faf…`) | `names.diff.out`: the old sample names vanish and new ones appear. `pint-head-old-alerts.out`: `Bug: query on nonexistent series (promql/series)` for `checkout_orders_failed_total`, exit 1. `pint-head-fixed-alerts.out`: no Bug, exit 0 (one `promql/fragile` warning remains, see below) |
| `py-error-path-counter/` | Python | A new failure branch (`gateway_ok=False`) returns `False` with no log and no metric (agent A2 item 6, A8 item 7) | `REFUND_MODULE=refund_buggy python -m pytest -q -p no:cacheprovider test_refund_metric.py` (and `refund_fixed`) | Python 3.13.15, prometheus-client 0.26.0, pytest 9.2.0 | `test-buggy.out`: `assert 0.0 == (0.0 + 1)`, exit 1. `test-fixed.out`: 2 passed, exit 0 |
| `promtool-burn-rate/` | PromQL (rules) | A multiwindow burn-rate page (SRE workbook, 14.4x over 1 h and 5 m) divides `sum by (job)` by a bare `sum`; the label sets do not match, so the division returns nothing and the page never fires | `docker run --rm -v $PWD:/w -w /w --entrypoint promtool prom/prometheus:v3.5.0 check rules rules-buggy.yml`, then `... test rules test-buggy.yml` (and `-fixed`) | promtool 3.5.0 | `check-rules-buggy.out`: `SUCCESS`, exit 0 (syntax check is blind to it). `test-rules-buggy.out`: `FAILED … got:[]`, exit 1. `test-rules-fixed.out`: `SUCCESS`, exit 0; the fixed rule also stays silent on a 0.1% error rate (burn rate 1) |
| `ts-label-cardinality/` | TypeScript | The request counter uses the raw URL as the `path` label, so every user id makes a new time series | copy `*.ts` and `package.json` to a scratch dir, `npm install`, `node --test cardinality_buggy.test.ts` (and `_fixed`) | Node 24.19.0 (`node --test`, native type stripping), prom-client 15.1.3 | `test-buggy.out`: `1001 series > 10`, exit 1. `test-fixed.out`: 2 series, exit 0 |
| `go-promlint/` | Go | A histogram named `checkout_latency_milliseconds` and a counter without `_total` | copy `metrics.go`, `metrics_test.go`, `go.mod` to a scratch dir, `go mod tidy`, `go test ./...`; then replace `metrics.go` with `metrics_fixed.go.txt` and rerun | Go 1.26.5, client_golang v1.25.0 (`testutil.GatherAndLint`) | `test-buggy.out`: `use base unit "seconds" instead of "milliseconds"` and `counter metrics should have "_total" suffix`, exit 1. `test-fixed.out`: `ok`, exit 0 |

Notes:
- The pint run against the old alert also printed `No results for Prometheus uptime metric … Using dummy Prometheus
  uptime metric results with no gaps`, because the Prometheus container had just started. The `promql/fragile`
  warning (`add for option`) is pint's own advice on the example rule and is not the defect being shown.
- `go.mod` is the one `go mod tidy` wrote; `go.sum` is not kept.
