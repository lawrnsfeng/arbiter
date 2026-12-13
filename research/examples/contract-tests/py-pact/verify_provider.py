"""Provider verification: replay a consumer's pact (default: billing's) against one provider version."""

import os
import sys
import threading
from pathlib import Path

from pact import Verifier

from provider import serve

version = sys.argv[1]
pact_file = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).parent / "pacts" / "billing-users.json"
os.environ["PROVIDER_VERSION"] = version
server = serve(0)  # any free port
url = f"http://127.0.0.1:{server.server_port}"
threading.Thread(target=server.serve_forever, daemon=True).start()
verifier = (
    Verifier("users", host="127.0.0.1")
    .add_transport(url=url)
    .state_handler(f"{url}/_pact/state", body=True)
    .add_source(pact_file)
)
try:
    verifier.verify()
    print(f"provider {version}: pact verified")
except Exception as e:  # verify() raises on any failed interaction
    print(f"provider {version}: VERIFICATION FAILED\n{e}")
    sys.exit(1)
finally:
    server.shutdown()
