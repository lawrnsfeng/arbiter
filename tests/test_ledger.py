from arbiter import ledger


def test_real_ledger_is_valid_and_rendered() -> None:
    rows = ledger.load()
    assert ledger.check(rows) == []
    assert ledger.render(rows) == ledger.RENDERED.read_text()
    assert ledger.readme_with(rows, readme := ledger.README.read_text()) == readme
    assert ledger.page(rows) == ledger.PAGE.read_text()


def test_page_escapes_html_and_links_rows() -> None:
    out = ledger.page([_row(title="a <b> & `x<y`", evidence="<script>alert(1)</script>")])
    assert '<tr id="T-90"><td><a href="#T-90">T-90</a></td>' in out
    assert "a &lt;b&gt; &amp; <code>x&lt;y</code>" in out
    assert "<script>" not in out


def _row(**kw: str | None) -> dict[str, str | None]:
    base: dict[str, str | None] = {
        "id": "T-90",
        "area": "accuracy",
        "date": None,
        "title": "t",
        "status": "proposed",
        "status_note": "",
    }
    base |= {"evidence": "", "where": "", "next": ""}
    return base | kw


def test_check_reports_each_error_once() -> None:
    assert len(ledger.check([_row(), _row()])) == 1
    assert len(ledger.check([_row(status="maybe")])) == 1
    rejected = _row(area="rejected", status="dropped", source="s", what="w", why_source="y")
    errors = ledger.check([rejected])
    assert len(errors) == 1
    assert "why_dropped" in errors[0]
