---
id: R36
title: Constants used by exactly one class are attributes of that class, modules used by one module are merged
tier: ast+semantic
severity: should-fix
status: ok
refs: https://refactoring.com/catalog/moveField.html, https://peps.python.org/pep-0008/#constants, RefactorBench (Gautam et al., ICLR 2025), https://refactoring.com/catalog/inlineClass.html, https://refactoring.com/catalog/moveFunction.html
---
## Rule

- A module-level constant used by exactly one class is declared as a class attribute of that class instead. (C1)
- Class-scoped constants carry no leading underscore: the class is the namespace. (C2)
- The same applies one level up: a module whose contents are imported by exactly one other module of the project (and
  by nothing else, tests excepted) is merged into that module. (C3, adopted from RefactorBench)
- Exceptions to C3: modules that are public API (re-exported by the package `__init__`, listed in `__all__` of a public
  package, or a documented import path), plugin or entry-point modules named in the project's entry points,
  migrations, and generated code. (C4, adopted from RefactorBench)

## Incorrect

- `bad/weather/gusts.py`: a private and a public module constant each read only inside one class; two class constants
  with a leading underscore.
- `bad/weather/units.py`: imported only by `report.py` through a relative import (a test importing it does not count).
- `bad/weather/beaufort.py`: imported only by `report.py` through an absolute `import weather.beaufort`.
- `bad/weather/dewpoint.py`: loaded only by `report.py` through `importlib.import_module("weather.dewpoint")` (model
  only: the detector treats dotted names in strings as possible entry points).

## Correct

- `good/weather/gusts.py`: constants declared inside their class, without underscore; look-alikes: a constant read by
  two classes, one read by a class and a module function, one read only at module level, one used in a class
  decorator, a name imported from another module, and a cached adapter built from the class that reads it.
- `good/weather/report.py`: the unit factor it alone needed lives in it.
- Look-alikes for C3/C4: `stations.py` imported by two modules; `public.py` re-exported by the package `__init__`;
  generated `forecast_pb2.py`; a migration imported only by the next migration; a plugin module imported by one module
  but named by its dotted path in an entry-point map; three views whose only importer is the route table (a registry);
  a project `calendar.py` that `report.py`'s `import calendar` (the standard library) must not count as importing.

## Detection

Reports a module-level `UPPER_CASE` constant (with or without leading underscore) whose every read in its module sits
inside the body of one top-level class (bases and decorators excluded), with at least one read, and whose name no
other scanned module imports or accesses as an attribute (C1). A constant whose value names the class that reads it
(e.g. a module-level `TypeAdapter(TheClass)` cache) is skipped, since it cannot be built inside that class. Reports
every `_UPPER_CASE` constant assigned in a class body (C2).

Module merge (C3), at line 1 of the module: resolves every `import a.b` and `from a.b import c` to a scanned module.
Absolute imports resolve only when their first name is a top-level package or module of the scanned project (counted
from the outermost scanned directory with an `__init__.py`) and not a standard-library name, so `import calendar`
never credits a project `calendar.py`; relative imports resolve by path. It counts importers
other than the module itself and other than tests (`tests/`, `test/`, `testutils/` directories, `test_*.py`,
`conftest.py`). Reports a module with exactly one importer, unless (C4): the importer is a package `__init__.py`
(public re-export); the module is a package `__init__.py`, `__main__.py`, `setup.py`, a test, under a `migrations`
directory, a `*_pb2.py` file, or says "generated" / "do not edit" in its first five lines; or its dotted name appears in
any string of the scanned code (dynamic imports, entry-point maps, settings). A module whose single importer is also the
single importer of more than two other modules is skipped too: that importer is a registry (URL map, settings, plugin
table), and merging into it builds a god-module; the model judges those.

## LLM scan

- For modules skipped because their only importer is a registry gathering many modules, flag only small helper
  modules that belong inside that registry's own logic (C3); leave views, endpoints and plugins it merely registers.
- For modules the detector skipped because their dotted name appears in a string, decide whether that string is a
  real entry point or plugin registration (keep the module) or just a dynamic import from the one caller (merge, C3).
- Flag modules imported by exactly one other module through mechanisms the detector cannot resolve (star imports,
  imports through a re-export hop, `__import__`), and check C4 exceptions it cannot see: entry points declared in
  `pyproject.toml`, import paths named in documentation.
- Do not flag public-API modules, plugin/entry-point modules, migrations, generated code, or modules whose only
  importer outside tests is the package `__init__`.
