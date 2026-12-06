"""Shared JSON decoding checks for parser candidates."""

import json


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result

def _constant(value):
    raise ValueError("Non-finite JSON constant")

def checked_decoder(*, parse_float=float, strict=True) -> json.JSONDecoder:
    return json.JSONDecoder(
        object_pairs_hook=_unique, parse_constant=_constant, parse_float=parse_float, strict=strict,
    )
