"""The system under test: a one-prompt classifier that routes support messages."""

from collections.abc import Callable

PROMPT = "Answer with one word, refund or other. Is this message a refund request?\n\nMessage: {text}"


def classify(text: str, call_model: Callable[[str], str]) -> str:
    """'refund' when the model says so, else 'other'; any reply but 'refund' is 'other'."""
    reply = call_model(PROMPT.format(text=text))
    return "refund" if reply.strip().lower().rstrip(".") == "refund" else "other"
