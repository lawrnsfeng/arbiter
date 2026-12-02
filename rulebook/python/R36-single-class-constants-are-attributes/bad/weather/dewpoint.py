"""Dew point maths, loaded by its dotted name from a single caller."""  # expect-llm: R36


def dewpoint(temp_c: float, humidity: float) -> float:
    return temp_c - (100 - humidity) / 5
