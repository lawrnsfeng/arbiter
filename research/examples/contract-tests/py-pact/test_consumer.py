"""Consumer test: records what billing needs from the user service as a pact file."""

from pathlib import Path

from pact import Pact, match

from client import greeting

PACTS = Path(__file__).parent / "pacts"


def test_greeting_reads_user_name() -> None:
    pact = Pact("billing", "users").with_specification("V4")
    (
        pact.upon_receiving("a request for user 7")
        .given("user 7 exists")
        .with_request("GET", "/users/7")
        .will_respond_with(200)
        .with_body({"id": match.int(7), "name": match.str("Ada")}, content_type="application/json")
    )
    with pact.serve() as srv:
        assert greeting(str(srv.url), 7) == "Hello, Ada"
    pact.write_file(PACTS, overwrite=True)
