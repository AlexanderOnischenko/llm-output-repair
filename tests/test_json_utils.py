import json
import re
import pytest

from llm_output_repair import repair, repair_json
from llm_output_repair.extract_json import (
    extract_json_new,
    extract_bracketed_json,
    strip_comments,
    remove_think_sections,
    _fix_stray_backslashes_outside_strings,
    _has_esc_outside_strings,
    _replace_ellipsis_outside_strings,
    _prune_ellipsis_markers,
    _escape_control_chars_inside_strings,
)


def test_extract_json_recovers_missing_array_closer_before_object_end():
    source = r'{"name":"édition","lines":["one","}", "a\\b"}'
    assert json.loads(extract_json_new(source)) == {
        "name": "édition",
        "lines": ["one", "}", "a\\b"],
    }


@pytest.mark.parametrize("source", [
    '{"lines":["one"',
    '{"lines":0,"lines":["one"}',
])
def test_extract_json_array_closer_repair_preserves_rejections(source):
    with pytest.raises(json.JSONDecodeError):
        extract_json_new(source)


def test_extract_json_closes_array_before_next_key_preserving_literal_newline():
    source = '{"lines":["a\n  b","marker, \\"x\\": y", "}" , "label": "kept"}'
    assert json.loads(extract_json_new(source)) == {
        "lines": ["a\n  b", 'marker, "x": y', "}"],
        "label": "kept",
    }


@pytest.mark.parametrize("source", [
    '{"lines":[0,"label":true',
    '{"lines":[0,"label":true,"label":false}',
])
def test_extract_json_array_before_key_does_not_complete_truncation_or_collapse_keys(source):
    with pytest.raises(json.JSONDecodeError):
        extract_json_new(source)

@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ('Result:\n```json\n{"items":[1}\n```', {"items": [1]}),
        ('```\n{"items":[1}\n```', {"items": [1]}),
        ('{"outer":{"items":[1},"sibling":2}', {"outer": {"items": [1]}, "sibling": 2}),
        ('[{"items":[1}]', [{"items": [1]}]),
        ('{"items":["one\n  two"}', {"items": ["one\n  two"]}),
    ],
)
def test_tolerant_json_array_closer_uses_the_full_payload(source, expected):
    assert repair_json(source) == expected


@pytest.mark.parametrize("policy", ["strict", "safe"])
def test_json_array_closer_repair_is_tolerant_only(policy):
    with pytest.raises(ValueError):
        repair('{"items":[1}', policy=policy)


def test_extract_json_recovers_complete_object_with_one_backtick_string_closer():
    source = (
        '{"items": [\n'
        '  "one\x60,\n'
        '  "keep \x60 inside this string",\n'
        '  {"nested": true}\n'
        '], "last": 2}'
    )
    assert json.loads(extract_json_new(source)) == {
        "items": ["one", "keep \x60 inside this string", {"nested": True}],
        "last": 2,
    }


def test_extract_json_backtick_repair_preserves_rejection_of_truncated_object():
    with pytest.raises(json.JSONDecodeError):
        extract_json_new('{"items": [\n  "one\x60,\n  "next"\n')


@pytest.mark.parametrize("suffix", ["", "\n}"])
def test_extract_json_recovers_complete_object_with_hash_comments_after_strings(suffix):
    source = (
        '{"items": [\n'
        '  "keep # literal",  # comment with a dangling quote ",\n'
        '  "two"  # final item\n'
        '], "other": 3}' + suffix
    )
    assert json.loads(extract_json_new(source)) == {
        "items": ["keep # literal", "two"],
        "other": 3,
    }


def test_extract_json_hash_comments_do_not_complete_truncated_object():
    with pytest.raises(json.JSONDecodeError):
        extract_json_new('{"items": [\n  "one", # note\n  "two"\n')


def test_extract_json_removes_a_yaml_marker_before_a_quoted_array_item():
    source = '{"items": [\n  "- literal",\n  - "next",\n  -2\n], "other": true}'
    assert json.loads(extract_json_new(source)) == {
        "items": ["- literal", "next", -2],
        "other": True,
    }


def test_tolerant_json_removes_markers_from_inline_and_nested_array_items():
    source = '{"items":[- "first", {"nested":[- "second"]}, -2, "- literal"], "other":true}'
    assert repair_json(source) == {
        "items": ["first", {"nested": ["second"]}, -2, "- literal"], "other": True,
    }


@pytest.mark.parametrize("policy", ["strict", "safe"])
def test_yaml_markers_in_json_require_tolerant_policy(policy):
    with pytest.raises(ValueError):
        repair('{"items":[- "first"]}', policy=policy)


@pytest.mark.parametrize("source", [
    '{"items": [\n  "one",\n  - "two"\n',
    '{"item":\n  - "one"\n}',
    '{"items":[- "one"], - "key": 1}',
])
def test_extract_json_does_not_treat_a_yaml_marker_as_an_object_value(source):
    with pytest.raises(json.JSONDecodeError):
        extract_json_new(source)


@pytest.mark.parametrize("payload", [
    {"name": "Київ", "path": r"C:\temp", "text": 'has "quotes"'},
    [{"answer": "one\ntwo"}, {"answer": "three"}],
])
def test_extract_json_recovers_complete_payload_from_clipped_escaped_fence(payload):
    envelope = '": ' + json.dumps(payload, ensure_ascii=False) + '\n}\n```'
    clipped = json.dumps(envelope, ensure_ascii=False)[1:] + '}'
    assert json.loads(extract_json_new(clipped)) == payload


@pytest.mark.parametrize("opening", ["", "```JSON\r\n"])
def test_tolerant_json_clipped_fence_does_not_require_a_surplus_brace(opening):
    envelope = '" \t: ' + opening + '{"name":"Київ","text":"quotes and ```"}\r\n  ```'
    clipped = json.dumps(envelope, ensure_ascii=False)[1:] + ' \t}'
    assert repair_json(clipped) == {"name": "Київ", "text": "quotes and ```"}


def test_tolerant_json_repairs_the_document_inside_a_clipped_fence():
    envelope = '": {"items":[- "one", - "two"],"other":true}\n}\n```'
    clipped = json.dumps(envelope)[1:] + '}'
    assert repair_json(clipped) == {"items": ["one", "two"], "other": True}


@pytest.mark.parametrize("payload", [
    '{"one": 1} {"two": 2}',
    '{"items": [{"complete": true},',
    '{"one": 1, "one": 2}',
])
def test_escaped_fence_recovery_requires_one_complete_payload(payload):
    envelope = '": ' + payload + '\n}\n```'
    clipped = json.dumps(envelope)[1:] + '}'
    with pytest.raises(ValueError):
        repair_json(clipped)


def test_tolerant_json_preserves_the_empty_key_of_a_complete_object():
    assert repair_json('{"": {"one": 1}}') == {"": {"one": 1}}


def test_tolerant_json_backtick_repair_allows_different_indents_inside_a_fence():
    source = '```json\n{"items": [\n  "one` ,\n    "two"\n]}\n```'
    assert repair_json(source) == {"items": ["one", "two"]}


def test_tolerant_json_hash_comments_preserve_multiline_strings_and_other_values():
    source = (
        '{"items": [\n  "line one\n  # literal",\n'
        '  2, # remove this comment with "quote"\n'
        '  false # remove this too\n], "tag": "# also literal"}'
    )
    assert repair_json(source) == {
        "items": ["line one\n  # literal", 2, False], "tag": "# also literal",
    }


# ─────────────────────────────────────────────────────────────
# 0) САНИТИ-КЕЙСЫ: «чистый» JSON без мусора
# ─────────────────────────────────────────────────────────────

def test_pass_through_clean_object():
    src = '{"a":1,"b":[2,3]}'
    out = extract_json_new(src)
    assert json.loads(out) == {"a": 1, "b": [2, 3]}

def test_pass_through_clean_array():
    src = '[{"x":"y"}]'
    out = extract_json_new(src)
    assert json.loads(out) == [{"x": "y"}]

# ─────────────────────────────────────────────────────────────
# 1) ВЫДЕЛЕНИЕ ПЕРВОГО СБАЛАНСИРОВАННОГО БЛОКА (extract_bracketed_json)
# ─────────────────────────────────────────────────────────────

def test_extract_block_simple_object():
    txt = '{"a": 1, "b": [2, 3]}'
    assert extract_bracketed_json(txt) == txt

def test_extract_block_simple_array():
    arr = '[1, {"k": "value"}, 3]'
    assert extract_bracketed_json(f"XYZ {arr} ABC") == arr

def test_extract_block_prefers_first_between_array_and_object():
    txt = ' [1,2] {"a":1}'
    assert extract_bracketed_json(txt) == '[1,2]'

def test_extract_block_ignores_outside_braces_and_picks_valid():
    txt = 'x}y{z {"a":1} w'
    assert extract_bracketed_json(txt) == '{"a":1}'

def test_extract_block_multiple_pick_first_json_span():
    txt = 'foo {"a":1} bar [2,3]'
    assert extract_bracketed_json(txt) == '{"a":1}'

def test_extract_block_bom_and_ws_prefix():
    txt = '\ufeff   \n\t{"k":1}'
    assert extract_bracketed_json(txt) == '{"k":1}'

def test_extract_block_nested_arrays_and_objects():
    txt = 'pre [1, {"a":2}] post'
    assert extract_bracketed_json(txt) == '[1, {"a":2}]'

def test_extract_block_ignores_brackets_inside_strings():
    txt = '{"text": "{ not a brace }", "num": 5}'
    assert extract_bracketed_json(txt) == txt

def test_extract_block_escaped_quotes_and_backslashes_inside_string():
    txt = '{"t":"she said: \\"{ not brace }\\"","path":"C:\\\\tmp\\\\f.json"}'
    assert extract_bracketed_json(txt) == txt

def test_extract_block_unicode_and_emojis_in_string():
    txt = '{"msg": "привет 👋"}'
    assert extract_bracketed_json(txt) == txt

def test_extract_block_unbalanced_returns_none():
    txt = '{"incomplete": [1, 2"'
    assert extract_bracketed_json(txt) is None

def test_extract_block_ignores_unmatched_outer_and_captures_inner():
    txt = 'noise { junk {"a":1} trailing-without-close'
    assert extract_bracketed_json(txt) == '{"a":1}'

def test_extract_block_json_in_text_middle():
    prefix = 'Intro '
    obj = '{"x": {"y": 2}}'
    suffix = ' End'
    txt = prefix + obj + suffix
    assert extract_bracketed_json(txt) == obj

# ─────────────────────────────────────────────────────────────
# 2) КОММЕНТАРИИ И МЯГКИЕ ПРАВКИ СНАРУЖИ (strip_comments, beautify)
# ─────────────────────────────────────────────────────────────

def test_line_comments_removed_but_urls_kept():
    raw = r'''
    {
      "url": "https://api.example.com", // trailing comment
      // full line comment
      "k": 1
    }
    '''
    data = json.loads(extract_json_new(raw))
    assert data["url"] == "https://api.example.com"
    assert data["k"] == 1

def test_block_comments_removed():
    raw = r'''
    {
      /* block
         comment */
      "x": 2
    }
    '''
    data = json.loads(extract_json_new(raw))
    assert data["x"] == 2

def test_strip_comments_only_outside_strings():
    text = '"https://a/b" // cmt\n{"a":1}'
    cleaned = strip_comments(text)
    assert 'https://a/b' in cleaned
    assert '{"a":1}' in cleaned

def test_single_quoted_strings_and_unquoted_keys_fixed():
    raw = "{a: 'b', c: 1,}"
    out = json.loads(extract_json_new(raw))
    assert out == {"a": "b", "c": 1}

def test_missing_commas_between_adjacent_strings_fixed():
    raw = '["a"\n"b"\n"c"]'
    out = json.loads(extract_json_new(raw))
    assert out == ["a","b","c"]

def test_bare_identifier_in_array_is_quoted_and_preserved():
    raw = """
    {
      "diagram": [
        "line1",
        "line2"
        end
      ]
    }
    """
    out = json.loads(extract_json_new(raw))
    assert out == {"diagram": ["line1", "line2", "end"]}

def test_unmatched_outer_brackets_stripped():
    raw = '[[ {"a":1} ]]]}'
    out = json.loads(extract_json_new(raw))
    assert out == [[{"a":1}]]

def test_invalid_then_beautified_success():
    raw = '{a:1,}'  # невалидный JSON, beautify чинит
    assert '"a": 1' in extract_json_new(raw)

# ─────────────────────────────────────────────────────────────
# 3) FENCES И THINK-СЕКЦИИ
# ─────────────────────────────────────────────────────────────

def test_remove_think_sections_outside_fences_only():
    text = 'A <think>secret</think> B\n```json\n{"x":1}\n```\nC </think> D'
    cleaned = remove_think_sections(text)
    assert '<think>' not in cleaned
    assert '</think>' not in cleaned
    assert '{"x":1}' in cleaned

@pytest.mark.parametrize("example", [
    'Example: ```json\n{"draft":[1}\n```',
    '\n```json\n{"draft":[1}\n```\n',
    '\n```json\n{"draft":["</think>",1}\n```\n',
])
def test_tolerant_json_discards_thought_examples_before_fence_repair(example):
    assert repair_json(f"<think>{example}</think>\n" + '{"answer":42}') == {"answer": 42}


@pytest.mark.parametrize("separator", ["\n", " "])
def test_tolerant_json_discards_thoughts_with_unmatched_prose_quotes(separator):
    source = '<think>{"draft":1} Note: " character.</think>' + separator + '{"answer":42}'
    assert repair_json(source) == {"answer": 42}


@pytest.mark.parametrize("separator", ["\n", " "])
def test_tolerant_json_discards_thoughts_after_an_unmatched_preamble_quote(separator):
    source = 'A lone " marker. <think>{"draft":1}</think>' + separator + '{"answer":42}'
    assert repair_json(source) == {"answer": 42}


@pytest.mark.parametrize("document", [
    '{item: "<think>literal</think>"}',
    '{"item": /* note */ "<think>literal</think>"}',
    '{"item":"<think>literal</think>",}',
])
def test_tolerant_json_preserves_think_tags_through_legacy_syntax_repairs(document):
    source = '<think>discard</think>\n' + document
    assert repair_json(source) == {"item": "<think>literal</think>"}


def test_tolerant_json_preserves_think_tags_in_a_quoted_response():
    document = '{"item":"<think>literal</think>"}'
    source = '<think>discard</think>\n' + json.dumps(document)
    assert repair_json(source) == {"item": "<think>literal</think>"}


def test_tolerant_json_preserves_think_tags_in_a_clipped_quoted_response():
    envelope = '\": {"item":"<think>literal</think>"}\n}\n```'
    source = '<think>discard</think>\n' + json.dumps(envelope)[1:] + '}'
    assert repair_json(source) == {"item": "<think>literal</think>"}


def test_tolerant_json_ignores_think_terminators_inside_unfenced_json_examples():
    source = (
        '<think>{"example":"</think>"}\n'
        '```json\n{"draft":[1}\n```\n'
        '</think>\n{"answer":42}'
    )
    assert repair_json(source) == {"answer": 42}


@pytest.mark.parametrize(("example", "separator"), [
    ('{"draft":["<think>"}', "\n"),
    ('{"draft":["</think>","<think>"}', " "),
    ('{"nested":{"draft":["<think>"},"keep":true}', "\n"),
    ('{"draft":["<think>","label":true}', "\n"),
    ('{draft:"<think>"}', "\n"),
    ('{"draft":[- "<think>"]}', "\n"),
    ('{"draft":["<think>" # note\n]}', "\n"),
    ('{"draft":[\n"<think>`,\n"other"]}\n```json\n{"draft":[1}\n```', "\n"),
])
def test_tolerant_json_discards_unfenced_repairable_thought_examples(example, separator):
    source = f"<think>Example: {example}</think>{separator}" + '{"answer":42}'
    assert repair_json(source) == {"answer": 42}


def test_tolerant_json_rejects_an_unfenced_repairable_example_without_an_answer():
    source = '<think>Example: {"draft":["<think>"}</think>'
    with pytest.raises(json.JSONDecodeError):
        repair_json(source)


def test_tolerant_json_preserves_think_tags_inside_multiline_strings():
    source = '<think>discard</think>\n{"items":["one\n<think>keep</think>\ntwo"}'
    assert repair_json(source) == {"items": ["one\n<think>keep</think>\ntwo"]}


@pytest.mark.parametrize("wrap", ["{}", "```json\n{}\n```"])
def test_tolerant_json_preserves_think_tags_inside_repaired_strings(wrap):
    document = '{"items":["<think>keep</think>","</think>"}'
    source = '<think>discard me</think>\n' + wrap.format(document)
    assert repair_json(source) == {"items": ["<think>keep</think>", "</think>"]}


def test_tolerant_json_rejects_a_repairable_example_without_an_answer():
    source = '<think>\n```json\n{"draft":[1}\n```\n</think>'
    with pytest.raises(json.JSONDecodeError):
        repair_json(source)


def test_extract_from_json_fence_wins():
    text = """blah
    ```json
    { "a": 1, "b": 2 }
    ```
    tail"""
    out = extract_json_new(text)
    assert json.loads(out) == {"a": 1, "b": 2}

def test_outer_noise_clamped_by_brackets_even_with_noise():
    raw = 'header }}} {"x": {"y": 2}} tail {{{'
    out = json.loads(extract_json_new(raw))
    assert out["x"]["y"] == 2

#─────────────────────────────────────────────────────────────
#4) ЛИШНИЕ БЭКСЛЭШИ СНАРУЖИ (ядро: _fix_stray_backslashes_outside_strings, _has_esc_outside_strings)
#─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("src,expected_block", [
    (r'\" : {\"a\":1}', '": {"a":1}'),
    (r'\{ "k": 1 \}', '{ "k": 1 }'),
    (r'\[ 1, 2, 3 \]', '[ 1, 2, 3 ]'),
    (r'{ \"k\": 1 }', '{ "k": 1 }'),
])
def test_fix_stray_backslashes_outside_strings_unit(src, expected_block):
    fixed = _fix_stray_backslashes_outside_strings(src)
    if expected_block.startswith('":'):
        assert fixed.startswith('":') or fixed.startswith('" :')
    assert re.sub(r'\s+', '', fixed) == re.sub(r'\s+', '', expected_block)

def test_has_esc_outside_strings_detects_structurals_threshold():
    s = r'\{ "a": 1 \}'
    assert _has_esc_outside_strings(s) is True
    s2 = '{ "a": "\n" }' # только внутри строки — не считается
    assert _has_esc_outside_strings(s2) is False

def test_end_to_end_stray_backslashes_enable_block_detection():
    src = r'noise noise \" : {\n  \"a\": 1\n}\n tail'
    out = extract_json_new(src)
    assert json.loads(out) == {"": {"a": 1}}

#─────────────────────────────────────────────────────────────
#5) ЭЛЛИПСИСЫ
#─────────────────────────────────────────────────────────────

def test_ellipsis_replaced_outside_strings_then_pruned():
    txt = '{ "arr": [1, 2, ..., 4], "x": "literal ... inside string" }'
    replaced = _replace_ellipsis_outside_strings(txt)
    assert '"ELLIPSIS"' in replaced
    obj = json.loads(replaced)
    pruned = _prune_ellipsis_markers(obj)
    assert pruned == {"arr": [1, 2, 4], "x": "literal ... inside string"}

def test_end_to_end_ellipsis_cleaned():
    src = '{ "a": 1, "b": [ "x", ..., "y" ] }'
    out = extract_json_new(src)
    assert json.loads(out) == {"a": 1, "b": ["x", "y"]}

#─────────────────────────────────────────────────────────────
#6) УПРАВЛЯЮЩИЕ СИМВОЛЫ ВНУТРИ СТРОК
#─────────────────────────────────────────────────────────────

def test_escape_control_chars_inside_strings_preserves_newline_and_strips_trailing_ws():
    raw = '"line1\n \t "' # \n + хвост пробелов/табов после него
    fixed_inner = _escape_control_chars_inside_strings(raw)
    assert fixed_inner.endswith('"')
    content = json.loads(fixed_inner) if fixed_inner.startswith('"') else fixed_inner
    assert content.endswith('\n') and not content.endswith('\n ')

def test_extract_json_sanitizes_control_chars_in_deep_structure():
    raw = r'''{
    "status": "success",
    "matched_adrs": [{
    "adr_id": "example-id",
    "relevance": 3,
    "rationale": "Если нужно ускорить поиск… в большом объеме.
    "
    }]
    }'''
    out = extract_json_new(raw)
    data = json.loads(out)
    assert data["matched_adrs"][0]["rationale"].endswith("\n")

def test_inner_single_quotes_not_broken():
    raw = '''
    {
    "traceability_file": [
    "Requirement 'logical_view' is mapped to:"
    ]
    }
    '''
    out = extract_json_new(raw)
    data = json.loads(out)
    assert data["traceability_file"][0] == "Requirement 'logical_view' is mapped to:"

#─────────────────────────────────────────────────────────────
#7) СЛОИ unicode_escape / «JSON в строке»
#─────────────────────────────────────────────────────────────

def test_unicode_escape_is_ok():
    raw = '{"msg":"\u041f\u0440\u0438\u0432\u0435\u0442"}'
    out = json.loads(extract_json_new(raw))
    assert out["msg"] == "Привет"

@pytest.mark.parametrize("src,expected", [
    (r'"{"a":1}"', {"a": 1}),       # json-в-строке (один слой)
    (r'"{\"a\":1}"', {"a": 1}),     # два слоя экранирования (слэш перед кавычками)
    (r'"\n{"a":1}\n"', {"a": 1}),   # переносы строк вокруг
])
def test_unicode_escape_layers(src, expected):
    out = extract_json_new(src)
    assert json.loads(out) == expected

def test_single_escape_quotes_inside_strings_survive():
    raw = r'''{
      "diagram_file": [
        "G[2.2] -- sends prompt \"Merge the following two versions...\" to LLM"
      ],
      "traceability_file": []
    }'''
    out = extract_json_new(raw)
    data = json.loads(out)
    assert data["diagram_file"][0] == (
        'G[2.2] -- sends prompt "Merge the following two versions..." to LLM'
    )

def test_log_string_with_literal_newlines_unwraps_array():
    raw = ''''{\n "diagram_file": [\n "flowchart TD",\n " ext_user[Пользователь] -->|Спецификация фичи| example_step[2.1: Инициализация Example View]",\n " example_components: ✔ | Конфликты версий компонентов |",\n "rules:",\n "- Для ext_llm: legacy → использовать fallback-валидацию"\n ]\n}\n}' '''
    out = extract_json_new(raw)
    obj = json.loads(out)
    assert isinstance(obj["diagram_file"], list)
    assert obj["diagram_file"][0] == "flowchart TD"

def test_two_layer_stringified_with_fence_unwrap():
    raw = r''''": {\n "diagram_file": [\n "flowchart TD",\n " subgraph Inputs",\n ...\n ]\n }\n}\n```"}' '''
    out = extract_json_new(raw)
    data = json.loads(out)
    assert "diagram_file" in data
    assert data["diagram_file"][0] == "flowchart TD"

def test_multilayer_string_array_unwrap():
    raw = r''' '[\n    \\"graph LR\\\\n\\",\n    \\"subgraph System Context\\\\n\\",\n    \\"end\\\\n\\" ]' '''
    out = extract_json_new(raw)
    data = json.loads(out)
    assert isinstance(data, list)
    # в зависимости от пути преобразований может остаться \n или реальный перевод строки
    assert data[0] == "graph LR\n" or data[0] == "graph LR\\n"

#─────────────────────────────────────────────────────────────
#8) ИДЕМПОТЕНТНОСТЬ
#─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("src", [
'{"a":1,"b":[2,3]}',
'{ "k": "{"nested":1}" }',
'{ "a": 1, "b": ["x", "y"] }',
])
def test_idempotency(src):
    out1 = extract_json_new(src)
    out2 = extract_json_new(out1)
    assert json.loads(out1) == json.loads(out2)

#─────────────────────────────────────────────────────────────
#9) БЕЗОПАСНОСТЬ ПРАВОК: не трогаем внутри строк
#─────────────────────────────────────────────────────────────

def test_do_not_touch_brackets_inside_strings():
    src = '{"s":"[not real] {json}"}'
    out = extract_json_new(src)
    assert json.loads(out) == {"s": "[not real] {json}"}

def test_do_not_insert_commas_inside_strings():
    # внутри объекта идёт "line1" "line2" подряд — 
    # запятая добавляется СНАРУЖИ, а вторая строка потом выбрасывается
    src = '{"s":"line1"\n"line2"}'
    out = extract_json_new(src)
    obj = json.loads(out)
    assert obj["s"] == "line1"

#─────────────────────────────────────────────────────────────
#10) СЛОЖНЫЕ END-TO-END КЕЙСЫ
#─────────────────────────────────────────────────────────────

def test_conversation_case_unbalanced_and_fences_and_ellipsis():
    src = r"""
    ": {\n "diagram_file": [\n
    "flowchart TD",\n
    " subgraph Inputs",\n
    ...\n
    ]\n }\n}\n```"}'
    """
    out = extract_json_new(src)
    data = json.loads(out)
    assert "" in data
    assert "diagram_file" in data[""]
    assert data[""]["diagram_file"][0] == "flowchart TD"
    assert data[""]["diagram_file"][1].strip().startswith("subgraph")

def test_drop_unmatched_outer_brackets_safely():
    src = '}} { "a": 1 } ]'
    out = extract_json_new(src)
    assert json.loads(out) == {"a": 1}

def test_fence_inside_string_is_ignored():
    raw = r'''
    {
      "diagram_file": [
        "graph LR",
        "```mermaid",
        "A-->B",
        "```"
      ],
      "status": "ok"
    }
    '''
    out = extract_json_new(raw)
    data = json.loads(out)
    assert data["status"] == "ok"
    assert data["diagram_file"][1] == "```mermaid"

def test_skip_stray_label_block_before_valid_json():
    raw = r"""{
  "diagram_file": [
    "flowchart TD",
    "  ExampleAgent[ExampleAgent
</think>

{
  "diagram_file": [
    "flowchart TD",
    "  subgraph Example_Context [Example Context]",
    "    direction TB"
  ],
  "traceability_file": [
    "| UC1 | 2.1 | ✔ |"
  ]
}
"""
    out = extract_json_new(raw)
    data = json.loads(out)
    assert data["diagram_file"][0] == "flowchart TD"
    assert any("Example Context" in row for row in data["diagram_file"])
    assert data["traceability_file"][0].startswith("| UC1")
