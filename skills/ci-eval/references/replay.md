# Record and replay of model traffic (T0)

Source keys `[Rn]` resolve in `research/research-ci-evals.md` §5. Evidence tags as in `suite.md`.

A fake model tests the runner and graders; it does not test the prompts, parsing and plumbing of the real pipeline end to end. Record real replies once, commit them, and replay them in T0: the full pipeline then runs on every change with no model call, no key and no cost. [Observed: goose cassettes (`testprovider.rs` `new_recording` / `new_replaying`), Aider `--replay`]

## 1. The key

- Key each recorded reply on the request, not on call order: `sha256(role + "\0" + normalised prompt)`. Agents and units that run in parallel or in a varying order still find their reply. [Observed: goose cassettes keyed by an input hash]
- **Normalise before hashing** whatever changes from run to run but does not change the meaning: absolute run and checkout paths (replace them with `<CWD>`, `<RUN>`), temporary directory names, timestamps, random ids. Find them by diffing the prompts of two recordings of the same case. [Design choice]
- Store one file per key: `{"role": ..., "reply": ...}`. Keep the recording beside the expected score it produced. [Design choice]

## 2. The miss policy

- **A replay miss fails the test.** It never falls back to a real model call: a T0 job has no key, and a silent live call would make T0 cost money and flap. The error names the role and the key prefix, so the changed prompt is easy to find. [Design choice]
- A miss after a prompt change is expected: re-record (§3) in the same change. [Design choice]

## 3. Re-recording

- Re-record when the model, a prompt or brief, or the request shape changes, and when a T0 replay misses because of such a change. Record with the default models, once, by hand or in a scheduled job that holds the key. [Observed: goose re-records cassettes on provider changes]
- Commit the recording and the score it produced together; the replay test asserts the replayed score equals the recorded one (ignoring wall time). [Observed: Aider re-scores recorded responses with no model call]
- A recording is a single frozen sample per input: never use it for a noise measurement or a gated comparison (`pipeline.md` §2). [Design choice]
