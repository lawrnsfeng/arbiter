"""Treat the stale flag "new-checkout" as on and let Piranha clean up the Go code in place.

Usage: python piranha_go.py <dir>
"""

import sys

from polyglot_piranha import OutgoingEdges, PiranhaArguments, Rule, RuleGraph, execute_piranha

seed = Rule(
    name="stale_flag_treated",
    query='cs flags.IsEnabled("new-checkout")',
    replace_node="*",
    replace="true",
    is_seed_rule=True,
)
args = PiranhaArguments(
    paths_to_codebase=[sys.argv[1]],
    language="go",
    rule_graph=RuleGraph(rules=[seed], edges=[OutgoingEdges("stale_flag_treated", to=["boolean_literal_cleanup"], scope="parent")]),
    dry_run=False,
)
for summary in execute_piranha(args):
    for rewrite in summary.rewrites:
        print(f"{summary.path}: rewrite by {rewrite.matched_rule}")
