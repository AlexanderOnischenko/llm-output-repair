"""Executable requirements for JSON SAFE v2 against the v0.2.0 baseline."""

import json

import pytest

from llm_output_repair import parse_json, repair, repair_json


def pending(case_id, raw, expected):
    return pytest.param(
        raw,
        expected,
        id=case_id,
        marks=pytest.mark.xfail(
            strict=True, raises=ValueError, reason=f"SAFE v2 {case_id} is pending"
        ),
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        pytest.param('Response data:\n{"value": 1}', {"value": 1}, id="V2-E01"),
        pytest.param('Here is the result.\n{"text":"keep { [ :"}\nDone.', {"text": "keep { [ :"}, id="V2-E02"),
        pytest.param('Response data:\n```json\n{"value": 1}\n```\nTruncated output', {"value": 1}, id="V2-E03"),
        pytest.param('Response data:\n```json\n{"value": 1,}\n```', {"value": 1}, id="V2-E04"),
        pytest.param('Ответ модели:\r\n{"nested":[{"flag":false,"note":"сохранить"}]}', {"nested": [{"flag": False, "note": "сохранить"}]}, id="V2-E05"),
        pending("V2-A01", '{"rows":[1,,2,]}', {"rows": [1, 2]}),
        pending("V2-A02", '{"rows":[1,,2 3]}', {"rows": [1, 2, 3]}),
        pending("V2-A03", '{"rows":[1,,2],,"text":"item"}', {"rows": [1, 2], "text": "item"}),
        pytest.param('{"rows":[1,,2]} trailing prose', {"rows": [1, 2]}, id="V2-A04"),
        pending("V2-O01", '{,,"x":1}', {"x": 1}),
        pending("V2-O02", '{"x":1,,}', {"x": 1}),
        pending("V2-O03", '{"x":1,,"y":2 "z":3}', {"x": 1, "y": 2, "z": 3}),
        pending("V2-O04", '{"x":1,,"y":2,}', {"x": 1, "y": 2}),
        pending("V2-O05", '{"x":1,,"y":[2,,3]}', {"x": 1, "y": [2, 3]}),
        pytest.param('{"x":1,,"y":2} trailing prose', {"x": 1, "y": 2}, id="V2-O06"),
        pending("V2-C01", '{"x":,1}', {"x": 1}),
        pending("V2-C02", '{"x",,:1}', {"x": 1}),
        pending("V2-C03", '{"x",:1,,"y":2}', {"x": 1, "y": 2}),
        pending("V2-C04", '{"x",:[1,,2]}', {"x": [1, 2]}),
        pending("V2-C05", '{,"x",:1}', {"x": 1}),
        pending("V2-C06", '{"x",:1,}', {"x": 1}),
        pytest.param('{"x",:1} trailing prose', {"x": 1}, id="V2-C07"),
        pending("V2-C08", '{"x":1,"y",:2 "z":3}', {"x": 1, "y": 2, "z": 3}),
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


schema_pending = pytest.mark.xfail(
    strict=True, raises=TypeError, reason="SAFE v2 schema API is pending"
)


@schema_pending
def test_safe_v2_schema_can_resolve_two_supported_interpretations():
    raw = '{"x":["one" "two"]}'
    assert parse_json(raw, policy="safe", schema=exact_items(2)).value == {"x": ["one", "two"]}
    assert parse_json(raw, policy="safe", schema=exact_items(1)).value == {"x": ['one" "two']}


@pytest.mark.parametrize(
    ("raw", "schema"),
    [
        pytest.param('{"x":["one" "two"]}', {"type": "object"}, id="two-valid-candidates"),
        pytest.param('{"x":["one" "two"]}', exact_items(3), id="zero-valid-candidates"),
        pytest.param('{"x":["one"]}', exact_items(2), id="valid-json-still-checked"),
        pytest.param('{"x":}', {"properties": {"x": {"default": "one"}}, "required": ["x"]}, id="no-default"),
        pytest.param('{"x":"1"}', {"properties": {"x": {"type": "integer"}}}, id="no-coercion"),
        pytest.param('{"x":1,"x":1}', {"type": "object"}, id="no-duplicate-override"),
        pytest.param('{"x":1} {"y":2}', {"required": ["x"]}, id="no-selection-between-documents"),
        pytest.param('{"x":1}', {"$ref": "https://example.invalid/schema"}, id="no-remote-ref"),
    ],
)
@schema_pending
def test_safe_v2_schema_cannot_override_data_guards(raw, schema):
    with pytest.raises(ValueError):
        parse_json(raw, policy="safe", schema=schema)
