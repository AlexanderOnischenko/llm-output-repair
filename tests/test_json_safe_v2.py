"""Executable requirements for JSON SAFE v2 against the v0.2.0 baseline."""

import json

import pytest

from llm_output_repair import parse_json, repair, repair_json


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        pytest.param('Response data:\n{"value": 1}', {"value": 1}, id="V2-E01"),
        pytest.param('Here is the result.\n{"text":"keep { [ :"}\nDone.', {"text": "keep { [ :"}, id="V2-E02"),
        pytest.param('Response data:\n```json\n{"value": 1}\n```\nTruncated output', {"value": 1}, id="V2-E03"),
        pytest.param('Response data:\n```json\n{"value": 1,}\n```', {"value": 1}, id="V2-E04"),
        pytest.param('Ответ модели:\r\n{"nested":[{"flag":false,"note":"сохранить"}]}', {"nested": [{"flag": False, "note": "сохранить"}]}, id="V2-E05"),
        pytest.param('{"rows":[1,,2,]}', {"rows": [1, 2]}, id="V2-A01"),
        pytest.param('{"rows":[1,,2 3]}', {"rows": [1, 2, 3]}, id="V2-A02"),
        pytest.param('{"rows":[1,,2],,"text":"item"}', {"rows": [1, 2], "text": "item"}, id="V2-A03"),
        pytest.param('{"rows":[1,,2]} trailing prose', {"rows": [1, 2]}, id="V2-A04"),
        pytest.param('{,,"x":1}', {"x": 1}, id="V2-O01"),
        pytest.param('{"x":1,,}', {"x": 1}, id="V2-O02"),
        pytest.param('{"x":1,,"y":2 "z":3}', {"x": 1, "y": 2, "z": 3}, id="V2-O03"),
        pytest.param('{"x":1,,"y":2,}', {"x": 1, "y": 2}, id="V2-O04"),
        pytest.param('{"x":1,,"y":[2,,3]}', {"x": 1, "y": [2, 3]}, id="V2-O05"),
        pytest.param('{"x":1,,"y":2} trailing prose', {"x": 1, "y": 2}, id="V2-O06"),
        pytest.param('{"x":,1}', {"x": 1}, id="V2-C01"),
        pytest.param('{"x",,:1}', {"x": 1}, id="V2-C02"),
        pytest.param('{"x",:1,,"y":2}', {"x": 1, "y": 2}, id="V2-C03"),
        pytest.param('{"x",:[1,,2]}', {"x": [1, 2]}, id="V2-C04"),
        pytest.param('{,"x",:1}', {"x": 1}, id="V2-C05"),
        pytest.param('{"x",:1,}', {"x": 1}, id="V2-C06"),
        pytest.param('{"x",:1} trailing prose', {"x": 1}, id="V2-C07"),
        pytest.param('{"x":1,"y",:2 "z":3}', {"x": 1, "y": 2, "z": 3}, id="V2-C08"),
    ],
)
def test_safe_v2_recovers_one_lossless_object(raw, expected):
    result = parse_json(raw, policy="safe")
    assert json.dumps(result.value, sort_keys=True) == json.dumps(expected, sort_keys=True)
    assert result.repaired is True
    assert result.strategy == "safe"


@pytest.mark.parametrize("entrypoint", [repair, repair_json], ids=["repair", "repair_json"])
def test_safe_v2_facades_accept_the_same_envelope(entrypoint):
    assert entrypoint('Result:\n{"x":1}', policy="safe") == {"x": 1}


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param("", id="empty"),
        pytest.param(" \r\n\t", id="whitespace"),
        pytest.param('Result:\n{"x":', id="incomplete-envelope"),
        pytest.param('Result:\n{"x":1}\n{"y":', id="incomplete-structured-tail"),
        pytest.param('Result:\n{"x":1}\n[2]', id="structured-tail"),
        pytest.param('{"x":1}\n{"x":1}', id="two-equal-documents"),
        pytest.param('{"x":1,,"x":1}', id="equal-duplicate-keys"),
        pytest.param('{"x":1,,"\\u0078":2}', id="escaped-duplicate-keys"),
        pytest.param('{"x":[1,,]}', id="possible-omitted-array-slot"),
        pytest.param('{"x":["one" "two"]}', id="two-values-or-one-string"),
        pytest.param('{"x":}', id="missing-member-value"),
        pytest.param('{"x":[1,...,2]}', id="data-placeholder"),
        pytest.param('{"x":1e400}', id="float-overflow"),
    ],
)
def test_safe_v2_rejects_incomplete_ambiguous_or_lossy_recovery(raw):
    with pytest.raises(ValueError):
        parse_json(raw, policy="safe")


def exact_items(count):
    return {
        "type": "object",
        "properties": {"x": {"type": "array", "minItems": count, "maxItems": count}},
        "required": ["x"],
    }


def test_safe_v2_schema_can_resolve_two_supported_interpretations():
    raw = '{"x":["one" "two"]}'
    assert repair_json(raw, schema=exact_items(2)) == {"x": ["one", "two"]}
    assert parse_json(raw, policy="safe", schema=exact_items(2)).value == {"x": ["one", "two"]}
    assert parse_json(raw, policy="safe", schema=exact_items(1)).value == {"x": ['one" "two']}


@pytest.mark.parametrize(
    ("raw", "schema"),
    [
        pytest.param('{"x":["one" "two"]}', {"type": "object"}, id="two-valid-candidates"),
        pytest.param('{"x":["one" "two"]}', exact_items(3), id="zero-valid-candidates"),
        pytest.param('{"x":}', {"properties": {"x": {"default": "one"}}, "required": ["x"]}, id="no-default"),
        pytest.param('{"x":1,"x":1}', {"type": "object"}, id="no-duplicate-override"),
        pytest.param('{"x":1} {"y":2}', {"required": ["x"]}, id="no-selection-between-documents"),
    ],
)
def test_safe_v2_schema_cannot_override_data_guards(raw, schema):
    with pytest.raises(ValueError):
        parse_json(raw, policy="safe", schema=schema)

@pytest.mark.parametrize("entrypoint", [repair, repair_json])
@pytest.mark.parametrize("comma", ["", ","])
def test_schema_is_advisory_after_strict_or_unique_repair(entrypoint, comma):
    hint = {"properties": {"x": {"type": "integer"}}, "required": ["absent"],
            "additionalProperties": False, "$ref": "https://example.invalid/schema"}
    assert entrypoint('{"x":"1","extra":42' + comma + '}', policy="safe", schema=hint) == {
        "x": "1", "extra": 42
    }


def test_local_hint_only_at_changed_array():
    raw = 'Result:\n{"extra":42,"rows":[{"x":["one" "two"]}]}'
    hint = {"properties": {"rows": {"items": exact_items(1)}}}
    result = parse_json(raw, schema=hint)
    assert result.strategy == "grammar"
    assert result.value == {"extra": 42, "rows": [{"x": ['one" "two']}]}


@pytest.mark.parametrize("raw", ['{"x":["a" "b" "c"]}', '{"x":["a" "b"],"x":0}'])
def test_grammar_cannot_hide_other_ambiguities_or_duplicates(raw):
    with pytest.raises(ValueError):
        repair(raw, schema=exact_items(2))


def test_grammar_composes_with_separate_unique_edits_and_preserves_escapes():
    raw = r'{"extra":[1,,2],"x":["a\tb"   "c\\d"],}'
    assert repair(raw, schema=exact_items(1)) == {"extra": [1, 2], "x": ['a\tb"   "c\\d']}
    assert repair(raw, schema=exact_items(2)) == {"extra": [1, 2], "x": ["a\tb", "c\\d"]}


def test_schema_options_require_replayable_safe_json():
    for hint in ([], {1: True}, {"bad": float("inf")}, {"bad": (1, 2)}):
        with pytest.raises(ValueError):
            repair("{}", schema=hint)
    with pytest.raises(ValueError):
        repair("{}", format="yaml", schema={})
    with pytest.raises(ValueError):
        repair_json("{}", policy="tolerant", schema={})


def test_homogeneous_items_hint_does_not_override_positional_tuple():
    hint = {"properties": {"rows": {"prefixItems": [{}], "items": exact_items(2)}}}
    with pytest.raises(ValueError):
        repair('{"rows":[{"x":["a" "b"]}]}', schema=hint)


def test_safe_accepts_verbatim_labeled_copy():
    source = '{"поле": [1.0, {"text": "\\u0041```"}]}'
    raw = f' \r\n{source}\r\n\r\n  Повтор объекта:\r\n  ```JSON\r\n{source}\r\n```\t'
    result = parse_json(raw)
    assert result.value == {"поле": [1.0, {"text": "A```"}]}
    assert type(result.value["поле"][0]) is float
    assert result.repaired and result.strategy == "safe"
    with pytest.raises(ValueError):
        parse_json(raw, policy="strict")


@pytest.mark.parametrize(
    "raw",
    [
        '{"k":1}\nCopy:\n```json\n{"k":2}\n```',
        '{"k":1}\nCopy:\n```json\n{"k":1.0}\n```',
        '{"k":1}\nCopy:\n```json\n{"k": 1}\n```',
        '{"k":1}\nCopy:\n```json\n{"k":\n```',
        '{}\n```json\n{}\n```',
        '{}\nCopy:\n```\n{}\n```',
        '{} Copy:\n```json\n{}\n```',
        '{}\nCopy:\n```json\n{}```',
        '{}\nCopy:\n```json\n{}\n```\nnull',
        '{}\nCopy:\n```json\n{}\n{}\n```',
        '{}\ntrue:\n```json\n{}\n```',
        '{}\nCopy 2:\n```json\n{}\n```',
        '{}\nCopy:\n```json\n{}\n```\u00a0',
        '{"k":1,"k":2}\nCopy:\n```json\n{"k":1,"k":2}\n```',
        '{"k":1e400}\nCopy:\n```json\n{"k":1e400}\n```',
        '{"k":1,}\nCopy:\n```json\n{"k":1,}\n```',
    ],
)
def test_safe_rejects_unproven_fenced_copy(raw):
    with pytest.raises(ValueError):
        parse_json(raw, schema={"type": "object"})


@pytest.mark.parametrize("heading", ["½", "Copy ²", "Ⅳ", "CopⅣy"])
def test_fenced_copy_rejects_unicode_numerals_in_heading(heading):
    with pytest.raises(ValueError):
        parse_json(f"{{}}\n{heading}:\n```json\n{{}}\n```")
