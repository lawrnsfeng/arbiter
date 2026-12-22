import json
from pathlib import Path

from arbiter import tools
from arbiter.model import ToolKind, ToolSpec

CONTRACTS = Path(__file__).parent.parent / "research" / "examples" / "contract-tests"
WT = "/run/wt"

# `oasdiff breaking ../wt-base/api/openapi.yaml api/openapi.yaml --format json`, shaped as in oasdiff's
# docs/SOURCE-LOCATOR.md: a modification carries revisionSource (head), a removal only baseSource
OASDIFF = [
    {
        "id": "request-property-type-changed",
        "text": "the request property 'age' type changed from 'integer' to 'string'",
        "level": 3,
        "operation": "POST",
        "path": "/users",
        "baseSource": {"file": "../wt-base/api/openapi.yaml", "line": 40, "column": 15},
        "revisionSource": {"file": "api/openapi.yaml", "line": 42, "column": 15},
    },
    {
        "id": "response-required-property-removed",
        "text": "removed the required property 'name' from the response with the '200' status",
        "level": 3,
        "operation": "GET",
        "path": "/users/{id}",
        "baseSource": {"file": "../wt-base/api/openapi.yaml", "line": 17, "column": 9},
    },
]


def _spec(parse: str, root: str = "") -> ToolSpec:
    s = ToolSpec(name=parse, kind=ToolKind.ANALYZER, cmd=[parse], parse=parse)
    s["root"] = root
    return s


def test_analyzer_hits_parses_oasdiff_breaking() -> None:
    hits = tools.analyzer_hits(_spec("oasdiff"), json.dumps(OASDIFF), WT)
    assert [(h["path"], h["line"], h["rule"]) for h in hits] == [
        ("api/openapi.yaml", 42, "request-property-type-changed"),
        ("api/openapi.yaml", 17, "response-required-property-removed"),
    ]
    assert "'age'" in hits[0]["msg"]
    # captured: oasdiff v1.46.0 breaking users-v1.yaml users-v2.yaml --format json (research openapi-oasdiff/), with
    # baseSource.file renamed to the path the sandboxed run sees
    real = (
        '[{"id":"response-required-property-removed","text":"removed the required property `name` from the response '
        'with the `200` status","level":3,"operation":"GET","operationId":"getUser","path":"/users/{id}",'
        '"section":"paths","baseSource":{"file":"../wt-base/users.yaml","line":21,"column":9,"endLine":21,'
        '"endColumn":29},"fingerprint":"2b07c2876a45"}]'
    )
    hits = tools.analyzer_hits(_spec("oasdiff"), real, WT)
    assert [(h["path"], h["line"], h["rule"]) for h in hits] == [
        ("users.yaml", 21, "response-required-property-removed")
    ]
    assert tools.analyzer_hits(_spec("oasdiff"), "[]", WT) == []
    assert tools.analyzer_hits(_spec("oasdiff"), "", WT) == []


def test_analyzer_hits_parses_buf_breaking_under_its_module_root() -> None:
    out = (CONTRACTS / "proto-buf" / "breaking-v2.out").read_text()
    head = "\n".join(ln for ln in out.splitlines() if ln.startswith("v2/"))  # the run without the WIRE config
    hits = tools.analyzer_hits(_spec("buf", root="proto"), head, WT)
    assert [h["line"] for h in hits] == [5, 6, 6] and {h["path"] for h in hits} == {"proto/v2/user.proto"}
    assert hits[0]["rule"] == "buf-breaking" and "changed type" in hits[0]["msg"]
    assert tools.analyzer_hits(_spec("buf"), "", WT) == []
