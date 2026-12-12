"""The same seed rule on Python and TypeScript snippets: does Piranha's built-in cleanup cascade run?"""

from polyglot_piranha import OutgoingEdges, PiranhaArguments, Rule, RuleGraph, execute_piranha

SNIPPETS = {
    "python": ("flags.is_enabled(\"new-checkout\")", "True",
               "def flow(flags, cart):\n    if flags.is_enabled(\"new-checkout\") and cart:\n        return \"new\"\n    return \"legacy\"\n"),
    "typescript": ("flags.isEnabled(\"new-checkout\")", "true",
                   "function flow(flags, cart) {\n  if (flags.isEnabled(\"new-checkout\") && cart.length > 0) {\n    return \"new\";\n  } else {\n    return \"legacy\";\n  }\n}\n"),
}
for language, (call, literal, code) in SNIPPETS.items():
    seed = Rule(name="stale_flag_treated", query=f"cs {call}", replace_node="*", replace=literal, is_seed_rule=True)
    args = PiranhaArguments(
        code_snippet=code,
        language=language,
        rule_graph=RuleGraph(rules=[seed], edges=[OutgoingEdges("stale_flag_treated", to=["boolean_literal_cleanup"], scope="parent")]),
    )
    out = execute_piranha(args)
    print(f"== {language}: rules applied {[r.matched_rule for s in out for r in s.rewrites]}")
    print(out[0].content if out else code)
