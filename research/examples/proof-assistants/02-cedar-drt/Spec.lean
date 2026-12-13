/-! Executable spec for "do two half-open ranges [lo, hi) overlap?",
plus a proof that the spec means what its docstring says.
Built like Cedar's verification-guided development: prove the model, then
differential-test production code against it. -/

structure Iv where
  lo : Int
  hi : Int

/-- `x` lies in the half-open range `[lo, hi)`. -/
def Iv.mem (i : Iv) (x : Int) : Prop := i.lo ≤ x ∧ x < i.hi

/-- The executable model. -/
def overlaps (a b : Iv) : Bool := decide (max a.lo b.lo < min a.hi b.hi)

/-- The model is right: it says yes exactly when some point is in both ranges.
This also fixes the meaning of empty ranges (lo ≥ hi): they overlap nothing. -/
theorem overlaps_iff (a b : Iv) : overlaps a b = true ↔ ∃ x, a.mem x ∧ b.mem x := by
  simp only [overlaps, decide_eq_true_eq, Iv.mem]
  constructor
  · intro h; exact ⟨max a.lo b.lo, by omega⟩
  · rintro ⟨x, ⟨h1, h2⟩, h3, h4⟩; omega

#print axioms overlaps_iff

/-- Reads lines `alo ahi blo bhi` and prints `1` or `0` per line. -/
def main : IO Unit := do
  let stdin ← IO.getStdin
  let stdout ← IO.getStdout
  let mut line ← stdin.getLine
  while !line.isEmpty do
    match (line.trimAscii.toString.splitOn " ").map String.toInt? with
    | [some alo, some ahi, some blo, some bhi] =>
      stdout.putStrLn (if overlaps ⟨alo, ahi⟩ ⟨blo, bhi⟩ then "1" else "0")
    | _ => throw (IO.userError s!"bad input line: {line}")
    line ← stdin.getLine
