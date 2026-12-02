---
id: R90
title: Import a name from the module that defines it
tier: ast+semantic
severity: should-fix
status: ok
refs: RefactorBench (Gautam et al., ICLR 2025), owner convention, Python docs "The import system", PEP 8 (public and internal interfaces)
---
## Rule

- Inside the project, a name is imported from the module that defines it (its `def`, `class` or assignment), not through another project module that merely re-imports it (a re-export hop). (C1, adopted from RefactorBench)
- A chain of hops is the same defect: the import names the final defining module. (C2, adopted from RefactorBench)
- Exception: a package `__init__` that defines the package's public API may re-export names, and importing them from the package is correct. (C3, adopted from RefactorBench)

## Incorrect

- `loans.py` importing `Book` from `catalog`, which only re-imports it from `models`.
- `desk.py` importing `Book` from `loans`, two hops away from `models`.
- `desk.py` importing `Loan` through a relative `from .catalog import Loan as Lending`.
- `desk.py` reaching `Book` as an attribute of the `catalog` module (model only).

## Correct

- Every module importing `Book`/`Loan` from `models`, or from the `library` package whose `__init__` declares them as its public API.
- Look-alike: `catalog` binding `Volume = Book`, so `Volume` is defined there and importing it from `catalog` is not a hop.

## Detection

`check.py` maps each scanned module to its import path (climbing directories that hold a scanned `__init__.py`) and
resolves relative imports. It reports, at the import line, every module-level `from M import X` where `M` is a
project module that is not a package `__init__`, `M` does not define `X` itself, and `M` re-imports `X` from a project
module; it follows the chain to the defining module and names it in the message (C1, C2). Package `__init__` modules
are never treated as hops (C3). Names that resolve outside the scanned project are not reported.

## LLM scan

- Report hops the detector cannot see: a name reached as a module attribute through a re-importing module
  (`import pkg.hop as hop; hop.X`), a re-import inside a function, and hops that leave the scanned file set (C1, C2).
- For each package `__init__` that re-exports names, confirm it is the package's public API (an `__all__`, a
  documented import path, or used as the import path by other packages); a re-export kept only for convenience
  inside the package is a hop (C3).
- A detector hit whose hop is a plain module listing the name in its `__all__` (a facade kept for backward
  compatibility) still stands: only a package `__init__` is exempt (C3). Say so and name the defining module.
- Do not flag a module that defines the name itself (including by assignment such as `Alias = X`), nor imports of
  third-party or standard-library names.
