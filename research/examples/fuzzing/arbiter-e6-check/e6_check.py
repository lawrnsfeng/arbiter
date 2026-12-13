"""Ask arbiter's own proof check which E6 runs it accepts as `confirmed`.

Three sandbox records for one fuzz command: a real counterexample (exit 1), a build
failure (exit 2, no fuzzing happened) and a clean 60 s run (exit 0).
"""

from arbiter import findings
from arbiter.model import ExecRecord, Proof, ProofResult, Rung

CMD = "go test -run=^$ -fuzz=FuzzRoundTrip -fuzztime=60s ."
RUNS = {
    "found": (1, "--- FAIL: FuzzRoundTrip\n    Failing input written to testdata/fuzz/FuzzRoundTrip/69f11b65b065570c"),
    "build-error": (2, "# example.com/fields\n./fields_test.go:12:2: undefined: Splitt\nFAIL\texample.com/fields [build failed]"),
    "clean": (0, "PASS\nok  \texample.com/fields\t60.108s"),
}


def record(exec_id: str) -> ExecRecord:
    code, out = RUNS[exec_id]
    return ExecRecord(exec_id=exec_id, cmd=CMD, argv=CMD.split(), cwd="wt", base=False, exit_code=code,
                      stdout_tail=out, stderr_tail="", duration_s=1.0, timed_out=False)


for exec_id in RUNS:
    proof = Proof(rung=Rung.E6, result=ProofResult.CONFIRMED, before={"exec_id": exec_id})
    err = findings.check_proof(proof, lambda x: record(x) if x in RUNS else None)
    print(f"{exec_id:12} exit={RUNS[exec_id][0]}  check_proof -> {err or 'accepted'}")
