"""Input length limit for the public parsing entry points."""

MAX_INPUT_CHARS = 1_000_000


def check_input_size(raw: str, format_name: str) -> None:
    if len(raw) > MAX_INPUT_CHARS:
        raise ValueError(f"{format_name} input exceeds {MAX_INPUT_CHARS:,} characters")
