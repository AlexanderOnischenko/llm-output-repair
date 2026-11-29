"""Run in an environment where the Structured Output Repair distribution is installed."""

from llm_output_repair import parse_json, repair, repair_json

result = repair('Result:\n{"items": [1,,2,], "ok": true}')
assert result == {"items": [1, 2], "ok": True}

assert repair('[1, 2]', policy="strict") == [1, 2]
assert repair("status: ok\n", format="yaml") == {"status": "ok"}
assert repair_json('The result: {"status":"ok"}') == {"status": "ok"}

details = parse_json('{"user":"Ada",}')
assert details.value == {"user": "Ada"} and details.repaired
print(result)
