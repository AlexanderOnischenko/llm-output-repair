"""Local, advisory grammar hints for ambiguous SAFE JSON input."""
import json
import math
from typing import Any

from ._limits import MAX_INPUT_CHARS


def check_schema(schema: dict[str, Any]) -> None:
    """Require round-trippable JSON data for deterministic capture and replay."""
    if not isinstance(schema, dict):
        raise ValueError("schema must be a JSON object")

    # Bound expansion of shared subtrees in a caller-created Python object.
    remaining = MAX_INPUT_CHARS

    def check(value):
        nonlocal remaining
        remaining -= len(value) + 1 if isinstance(value, str) else 1
        if remaining < 0:
            raise ValueError("schema exceeds the JSON hint size limit")
        if isinstance(value, dict):
            for key, item in value.items():
                if not isinstance(key, str):
                    raise ValueError("schema keys must be strings")
                check(key)
                check(item)
        elif isinstance(value, list):
            for item in value:
                check(item)
        elif isinstance(value, float):
            if not math.isfinite(value):
                raise ValueError("schema contains a non-finite number")
        elif type(value) is int:
            remaining -= len(str(value))
            if remaining < 0:
                raise ValueError("schema exceeds the JSON hint size limit")
        elif value is not None and not isinstance(value, (str, bool)):
            raise ValueError("schema must contain JSON values")

    try:
        check(schema)
    except RecursionError:
        raise ValueError("schema is cyclic or too deeply nested") from None


def _array_choice(split, joined, hint):
    """Find a length hint at the array whose string boundary changed."""
    if not isinstance(hint, dict):
        return None
    if isinstance(split, list) and isinstance(joined, list):
        if len(split) != len(joined):
            lo, hi = hint.get("minItems", 0), hint.get("maxItems")
            if type(lo) is not int or lo < 0 or (hi is not None and (type(hi) is not int or hi < lo)):
                return None
            def fits(array):
                return lo <= len(array) and (hi is None or len(array) <= hi)
            if fits(split) != fits(joined):
                return fits(split)
        elif "items" in hint and "prefixItems" not in hint:
            # Positional tuples do not have a homogeneous item schema.
            for a, b in zip(split, joined):
                choice = _array_choice(a, b, hint["items"])
                if choice is not None:
                    return choice
    elif isinstance(split, dict) and isinstance(joined, dict):
        properties = hint.get("properties")
        if isinstance(properties, dict):
            for key in split:
                if key not in properties:
                    continue
                choice = _array_choice(split[key], joined[key], properties[key])
                if choice is not None:
                    return choice
    return None


def resolve_array_strings(payload, boundary, schema, parse_candidate):
    """Try both edits on the original payload. Both must decode in full."""
    error = "Ambiguous adjacent JSON strings in array"
    if schema is None:
        raise ValueError(error)
    end, start = boundary
    # Keep both original quote characters and all intervening whitespace in
    # the one-string interpretation. In the two-string reading insert a comma.
    middle = json.dumps(payload[end - 1:start + 1])[1:-1]
    try:
        split = parse_candidate(payload[:end] + "," + payload[end:])
        joined = parse_candidate(payload[:end - 1] + middle + payload[start + 1:])
    except (ValueError, RecursionError):
        raise ValueError(error) from None
    choice = _array_choice(split, joined, schema)
    if choice is None:
        raise ValueError(error)
    return split if choice else joined
