from pathlib import Path

from arbiter.eval import refactor


def test_strip_markers_drops_both_kinds_and_keeps_other_comments() -> None:
    src = "x = 1  # expect: R01\ny = 2 # expect-llm: R77\nz = 3  # keep me\n"
    assert refactor.strip_markers(src) == "x = 1\ny = 2\nz = 3  # keep me\n"


def test_parse_pytest() -> None:
    assert refactor.parse_pytest("FAILED t.py::a\n3 failed, 5 passed in 0.4s\n") == (5, 8)
    assert refactor.parse_pytest("1 passed, 2 errors in 0.1s") == (1, 3)
    assert refactor.parse_pytest("no tests ran in 0.01s") == (0, 0)


def _diff(path: str, body: str) -> str:
    return f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1,2 +1,2 @@\n{body}"


def test_assertions_lost() -> None:
    assert refactor.assertions_lost(_diff("tests/test_a.py", "-    assert f() == 1\n+    f()\n")) == 1
    assert refactor.assertions_lost(_diff("tests/test_a.py", "-    assert f() == 1\n+    assert g() == 1\n")) == 0
    assert refactor.assertions_lost(_diff("src/a.py", "-    assert x\n")) == 0


def test_old_side_spans() -> None:
    diff0 = (
        "diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n"
        "@@ -10,3 +10 @@\n-x\n-y\n-z\n+w\n@@ -20 +18 @@\n-u\n+v\n@@ -30,0 +29,2 @@\n+p\n+q\n"
        "diff --git a/new.py b/new.py\n--- /dev/null\n+++ b/new.py\n@@ -0,0 +1 @@\n+n\n"
    )
    assert refactor.old_side_spans(diff0) == {"a.py": [(10, 12), (20, 20)]}


def test_tasks_reads_the_mapping(tmp_path: Path) -> None:
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "descriptive_mapping.py").write_text(
        "file_mapping = {\n"
        "    '../tests/celery_refactor/object-mro-lookup-test.py': "
        "'../problems/descriptive_problems/celery_refactor/object-mro-lookup-task.txt',\n"
        "    '../tests/scrapy_refactor/parameterize-gunzip.py': "
        "'../problems/descriptive_problems/scrapy_refactor/parameterize-gunzip-task.txt',\n"
        "}\n"
    )
    assert refactor.tasks(tmp_path, expect=2) == [
        refactor.Task(
            "object-mro-lookup",
            "celery_refactor",
            tmp_path / "problems/descriptive_problems/celery_refactor/object-mro-lookup-task.txt",
            tmp_path / "tests/celery_refactor/object-mro-lookup-test.py",
        ),
        refactor.Task(
            "parameterize-gunzip",
            "scrapy_refactor",
            tmp_path / "problems/descriptive_problems/scrapy_refactor/parameterize-gunzip-task.txt",
            tmp_path / "tests/scrapy_refactor/parameterize-gunzip.py",
        ),
    ]


def test_labels_precision_ignores_pending() -> None:
    rows: list[dict[str, str | None]] = [
        {"id": "a", "rule": "R01", "label": "accept"},
        {"id": "b", "rule": "R01", "label": "reject"},
        {"id": "c", "rule": "R01", "label": None},
    ]
    assert refactor.score(rows) == (1, {"R01": {"n": 2, "accept": 1, "precision": 0.5}})
