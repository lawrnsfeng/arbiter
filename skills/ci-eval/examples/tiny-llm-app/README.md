# tiny-llm-app: a worked ci-eval example

A one-prompt classifier (`app.py`: is this support message a refund request?) with the ci-eval setup around it. Treat this directory as a repository root: the workflow and pipeline files sit where GitHub and GitLab read them.

| File | What it shows |
|---|---|
| `cases.jsonl` | 6 cases from support tickets and one spec clause: 2 `critical` refund requests, 2 should-not cases (`other-*`) |
| `runner.py` | calls `app.classify` for every case and rep and writes the gate's results format (`references/gates.md` §1); a reply missing from the model file is an infra `error`, never a fail |
| `fixtures/model.json` | recorded replies under which every case passes |
| `fixtures/model-worse.json` | the same replies with 3 non-critical cases regressed: a confident drop |
| `baseline/smoke.jsonl` | the stored baseline, `runner.py` on `fixtures/model.json` |
| `.github/workflows/eval-ci.yml` | `templates/github/eval-ci.yml` instantiated |
| `.gitlab-ci.yml` | `templates/gitlab/eval-ci.gitlab-ci.yml` instantiated |

The model is a `FakeModel` reading recorded replies, so everything runs offline with no key. A real runner swaps it for the provider client (`references/replay.md` describes recording those replies for T0).

## Run it

```sh
cd skills/ci-eval/examples/tiny-llm-app
python runner.py --out /tmp/a.jsonl
python runner.py --out /tmp/b.jsonl --model-file fixtures/model-worse.json
python ../../templates/gate.py compare --baseline /tmp/a.jsonl --candidate /tmp/b.jsonl
```

The gate prints `Gate (report only)`, names the three regressed cases, finds the drop confident (-50 pp, 95% CI -93.8 to -6.2 pp) and exits 0: it reports, it does not block. With `--block` and no noise file it exits 2. To block, first measure the noise on three runs of the unchanged system (`gate.py noise r1.jsonl r2.jsonl r3.jsonl --report noise.md`), then pass `--block --noise noise.md`.

Six cases give a ±44 pp noise floor (the report says so): this suite can only catch disasters. A real suite sizes cases and reps from the smallest drop worth blocking (`references/gates.md` §2).
