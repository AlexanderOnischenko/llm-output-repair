import unittest
from llm_output_repair import parse_json

def parse_proposal_json(raw, on_rejected=None):
    return parse_json(raw, on_rejected=on_rejected).value

class ProposalJsonTests(unittest.TestCase):
    def test_clean_and_trailing_prose(self):
        expected = {"text": 'цитата } [ " \\', "n": 1, "items": [1, 2]}
        import json
        raw = json.dumps(expected, ensure_ascii=False)
        self.assertEqual(parse_proposal_json(raw), expected)
        self.assertEqual(parse_proposal_json(raw + "\nГотово."), expected)

    def test_safe_decodes_a_single_labeled_json_fence(self):
        import json

        expected = {"text": 'строка ``` "a" [', "nested": [{"value": 3}]}
        body = json.dumps(expected, ensure_ascii=False)
        for heading, end_of_line in (("Response data", "\n"), ("Ответ модели", "\r\n")):
            raw = end_of_line.join((f"{heading}:", "  ```JSON ", body, "  ``` "))
            with self.subTest(heading=heading):
                result = parse_json(raw)
                self.assertEqual(result.value, expected)
                self.assertTrue(result.repaired)
                self.assertEqual(result.strategy, "safe")
                with self.assertRaises(json.JSONDecodeError):
                    parse_json(raw, policy="strict")

    def test_safe_rejects_labeled_fences_without_one_strict_object(self):
        fence = '```json\n{"value": 1}\n```'
        for raw in (
            f"Response data:\n{fence}\n{fence}",
            f"Response data:\n{fence}\nTruncated output",
            f'{{"value": 2}}\nResponse data:\n{fence}',
            f"true:\n{fence}",
            'Response data:\n{"value": 1}',
            'Response data:\n```json\n{"value": 1,}\n```',
            'Response data:\n```json\n{"value": 1, "value": 2}\n```',
            'Response data:\n```json\n{"value": NaN}\n```',
            'Response data:\n```json\n{"value": 1e400}\n```',
            'Response data:\n```json\n[{"value": 1}]\n```',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError) as raised:
                parse_proposal_json(raw)
            self.assertIs(type(raised.exception), ValueError)

    def test_comma_repair(self):
        self.assertEqual(parse_proposal_json('{"a":1,"b":[2,3,],}'), {"a":1,"b":[2,3]})
        self.assertEqual(parse_proposal_json('{,"a":1}'), {"a": 1})
        self.assertEqual(parse_proposal_json('{"a":1 "b":2}'), {"a":1,"b":2})
        self.assertEqual(
            parse_proposal_json('{"a":[{"b":"текст,]"} {"c":[true false,]},],}'),
            {"a": [{"b": "текст,]"}, {"c": [True, False]}]},
        )

    def test_repeated_array_separators_keep_every_other_character(self):
        import json
        from llm_output_repair.controlled_json import _repair_commas

        raw = '{"rows":[[-2, \t, 3],,\r\n,{"text":"keep,,me"}]}'
        repaired = '{"rows":[[-2, \t 3],\r\n{"text":"keep,,me"}]}'
        self.assertEqual(
            _repair_commas(raw, allow_surplus_comma_deletion=True), repaired
        )
        self.assertEqual(parse_proposal_json(raw), json.loads(repaired))
        with self.assertRaises(json.JSONDecodeError):
            parse_json(raw, policy="strict")

    def test_repeated_array_separators_do_not_authorize_other_edits(self):
        for raw in (
            '{"rows":[,,1]}',
            '{"rows":[1,,]}',
            '{"rows":[1,,2,]}',
            '{"rows":[1,,2 3]}',
            '{"rows":[1,,2],,"text":"item"}',
            '{"rows":[1,,2],"text":"item","text":"duplicate"}',
            '{"rows":[1,,1e400]}',
            '{"rows":[1,,2}',
            '{"rows":[1,,2]} trailing prose',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_proposal_json(raw)

    def test_repeated_object_separators_keep_every_other_character(self):
        import json
        from llm_output_repair.controlled_json import _repair_commas

        raw = '{"outer":[{"text":"keep,,me", \t,\r\n"items":[1,2],,,"flag":false}],,"last":null}'
        repaired = '{"outer":[{"text":"keep,,me", \t\r\n"items":[1,2],"flag":false}],"last":null}'
        self.assertEqual(
            _repair_commas(raw, allow_surplus_comma_deletion=True), repaired
        )
        self.assertEqual(parse_proposal_json(raw), json.loads(repaired))
        with self.assertRaises(json.JSONDecodeError):
            parse_json(raw, policy="strict")

    def test_repeated_object_separators_do_not_authorize_other_edits(self):
        for raw in (
            '{,,"x":1}',
            '{"x":1,,}',
            '{"x":1,,"y":}',
            '{"x":1,,"y":2 "z":3}',
            '{"x":1,,"y":2,}',
            '{"x":1,,"y":[2,,3]}',
            '{"x":1,,"x":2}',
            '{"x":1,,"y":1e400}',
            '{"x":1,,"y":2} trailing prose',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_proposal_json(raw)

    def test_surplus_comma_between_quoted_key_and_colon(self):
        import json
        from llm_output_repair.controlled_json import _repair_commas

        raw = r'{"out\"er" , :[{"key,:"' + "\t,\r\n" + r':"keep,:"}]}'
        repaired = r'{"out\"er"  :[{"key,:"' + "\t\r\n" + r':"keep,:"}]}'
        self.assertEqual(
            _repair_commas(raw, allow_surplus_comma_deletion=True), repaired
        )
        self.assertEqual(parse_proposal_json(raw), json.loads(repaired))
        with self.assertRaises(json.JSONDecodeError):
            parse_json(raw, policy="strict")

    def test_key_colon_comma_removal_does_not_authorize_other_edits(self):
        for raw in (
            '{"x":,1}',
            '{"x",,:1}',
            '{"x",:1,,"y":2}',
            '{"x",:[1,,2]}',
            '{,"x",:1}',
            '{"x",:1,}',
            '{"x",:}',
            '{"x",:1,"x":2}',
            '{"x",:1e400}',
            '{"x",:1} trailing prose',
            '{"x":["word",:1]}',
            '{"x":1,"y",:2 "z":3}',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_proposal_json(raw)

    def test_safe_rejects_adjacent_strings_in_arrays(self):
        import json

        for gap in ("", " ", "  ", "\t\r\n"):
            raw = r'{"nested":[{"items":["one\"two"' + gap + '"" ]}]}'
            with self.subTest(gap=gap):
                with self.assertRaisesRegex(ValueError, "Ambiguous adjacent JSON strings in array"):
                    parse_proposal_json(raw)
                with self.assertRaises(json.JSONDecodeError):
                    parse_json(raw, policy="strict")

        expected = {"nested": [{"items": ['one"two', ""]}]}
        tolerant_raw = r'{"nested":[{"items":["one\"two"' + "\t\r\n" + '"" ]}]}'
        self.assertEqual(parse_json(tolerant_raw, policy="tolerant").value, expected)
        self.assertEqual(
            parse_proposal_json(r'{"nested":[{"items":["one\"two",""]}]}'), expected
        )
        self.assertEqual(
            parse_proposal_json('{"label":"one" "nested":[1 "two"]}'),
            {"label": "one", "nested": [1, "two"]},
        )

    def test_safe_checks_adjacency_after_legacy_recovery(self):
        from unittest.mock import patch

        from llm_output_repair import controlled_json

        raw = '{"items":["one" "two"]}'
        with (
            patch.object(controlled_json, "_conservative_parse", side_effect=ValueError),
            patch.object(
                controlled_json, "extract_json_new", return_value='{"items":["one","two"]}'
            ),
        ):
            with self.assertRaisesRegex(ValueError, "Ambiguous adjacent JSON strings in array"):
                parse_proposal_json(raw)
            self.assertEqual(
                parse_json(raw, policy="tolerant").value, {"items": ["one", "two"]}
            )

    def test_safe_rejects_float_overflow_on_every_decode_path(self):
        for raw in (
            '{"x":1e400}',
            '{"x":[-1e400]}',
            '```json\n{"x":1e400}\n```',
            'Response data:\n```json\n{"x":1e400}\n```',
            '{"x":1e400}}',
            '{"x":1e400} trailing prose',
            '{"x":1e400,}',
            '{x:1e400}',
            '{"text":"two\nlines","x":1e400}',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_proposal_json(raw)

        self.assertEqual(
            parse_proposal_json('{"finite":1e308,"text":"1e400",}'),
            {"finite": 1e308, "text": "1e400"},
        )

    def test_reject_ambiguous_or_incomplete(self):
        for raw in ('{"a":1} {"a":2}', '{"a":1} trailing {"b":2}',
                    '{"a":1} [2]', '{"a":1} true', '{"a":1} 2',
                    '{"a":1', '{"a":}', '{"a":1,"a":2}',
                    '{"a":1,"a":2,}', '{"a":NaN}', '{"a":[01]}', '[]', 'not JSON'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_proposal_json(raw)


    def test_backplane_extended_repair_and_capture(self):
        import json
        raw = '{"a":"line1\nline2","b":2}'
        seen = []
        self.assertEqual(parse_proposal_json(raw, on_rejected=seen.append),
                         {"a":"line1\nline2","b":2})
        self.assertEqual(len(seen), 1)
        self.assertEqual(parse_proposal_json('{a:1,}'), {"a":1})
        self.assertEqual(parse_proposal_json('{"a":1}'), {"a":1})

    def test_backplane_does_not_salvage_by_dropping_data(self):
        for raw in ('{"a":"line1"\n"line2"}', '{"a":[1,...,2]}',
                    '{"a":"{\"nested\":1}"}', '{"a":1,"a":2,}',
                    '{"a":1} {"a":2}', '{"a":1,"b":2'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_proposal_json(raw)


    def test_cyrillic_nested_control_chars_preserve_entire_document(self):
        import json
        expected = {
            "artifact": {"role": [{"title": "Бухгалтер", "sources": [{"quote": "Нужен бухгалтер"}]}]},
            "assistant_message": "Первая\nВторая",
            "path": "C:\\tmp\\файл",
            "literal": r"\u041f",
            "n": 1e-7,
            "quote": 'Она сказала: "да".',
        }
        raw = json.dumps(expected, ensure_ascii=False)
        damaged = raw.replace(r"Первая\nВторая", "Первая\nВторая")
        self.assertNotEqual(damaged, raw)
        self.assertEqual(parse_proposal_json(damaged), expected)
        # Exercise the same library's lexical key repair on a whole document.
        damaged = damaged.replace('"artifact":', 'artifact:', 1)
        self.assertEqual(parse_proposal_json(damaged), expected)

    def test_control_repair_preserves_trailing_whitespace_and_rejects_duplicates(self):
        self.assertEqual(parse_proposal_json('{"text":"Привет\n  "}'), {"text":"Привет\n  "})
        with self.assertRaises(ValueError):
            parse_proposal_json('{"text":"Привет\n","text":"другое"}')


    def test_surplus_delimiters_and_unicode(self):
        import json
        from llm_output_repair.extract_json import _decode_transport_escapes
        expected={"title":"Бухгалтер", "text":"строка } [", "literal":r"\u0410"}
        raw=json.dumps(expected,ensure_ascii=False)
        self.assertEqual(parse_proposal_json(raw+"}"),expected)
        self.assertEqual(parse_proposal_json(raw+"}} ]"),expected)
        self.assertEqual(_decode_transport_escapes("Бухгалтер"),"Бухгалтер")
        self.assertEqual(_decode_transport_escapes(r"Бухгалтер \u0410"),"Бухгалтер А")
        for bad in (raw+"} {} ",raw+" true",raw+" [1]",'{"a":1,"a":2}}'):
            with self.assertRaises(ValueError):
                parse_proposal_json(bad)
