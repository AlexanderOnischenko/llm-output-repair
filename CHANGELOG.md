# Changelog

## 0.4.1

### Fixed

- JSON TOLERANT recovers missing array closers, YAML-style markers before
  string items, backtick string closers, and hash comments in supported cases.
- JSON TOLERANT validates the full payload in recognized clipped Markdown
  fences and skips external `<think>` blocks before selecting a repair candidate.
  Literal tags in recognized JSON strings and Markdown examples retain their
  meaning even when nearby prose contains unmatched quotes.
- YAML TOLERANT repairs prose quotes and aligns overindented scalar entries
  between matching siblings. The repairs preserve literal scalar content and
  reject duplicate explicit mapping keys while allowing YAML merge overrides.

## 0.4.0

- SAFE recognizes a strict object followed by a labeled JSON fence containing
  its verbatim copy. Bare repetitions and differing or partial copies still
  produce a refusal.

- Accept a JSON Schema hint in JSON SAFE. Preserve valid objects and unique
  syntax repairs regardless of their shape. Record hints for offline replay
  and use array length hints to resolve one adjacent-string ambiguity.

## 0.3.0b1

- License the standalone library under MIT and include its provenance notice.
- Prepare the first PyPI beta as `structured-output-repair`. The import
  `llm_output_repair`, the `llm-repair` CLI and repair policy defaults stay the same.
- Apply the existing 1,000,000-character JSON input limit to the legacy JSON
  extractor and to public YAML parsing. Stop a repeated TOLERANT JSON candidate
  search when its work budget is exhausted. These cases raise `ValueError`.
- Verify wheel and source installations independently and add a tag-based
  publication workflow.

## 0.2.2

### Fixed

- JSON SAFE can combine lossless comma repairs within one object, including repeated separators, missing separators between complete values or members, and commas next to a member's colon.
- SAFE continues to reject possible missing array values, ambiguous adjacent strings, duplicate keys, and combinations of the new comma repairs with non-JSON whitespace outside strings.

## 0.2.1

### Fixed

- JSON SAFE recovers a complete object under a plain-text heading without a code fence. It also handles unambiguous surrounding prose and labeled JSON fences, including bodies that need an existing SAFE syntax repair.
- JSON SAFE accounts for surrounding text before repair and continues to reject competing payloads, incomplete structured fragments, duplicate keys and ambiguous values.
- CrashRecorder reports the installed package version. Wheel metadata and the public Python version share a single source.

## 0.2.0

### Added

- SAFE can read a single explicitly labeled JSON fence that encloses one complete object.
- SAFE can remove redundant commas between complete array elements or object members. It can also remove a single comma between a complete object key and its colon. Each repair must preserve the other tokens and pass strict decoding.
- The experiment evaluator can require the private v2 corpus by fixture count and fingerprint, then run the shared regression runner.

### Fixed

- SAFE rejects adjacent quoted array strings when inserting a comma would choose between plausible values. This is an intentional compatibility change for malformed inputs.
- SAFE rejects finite-looking numeric literals that overflow to infinity, including during fallback repairs.
- JSON repair requires no third-party JSON repair package. The existing PyYAML and Pydantic dependencies remain.

## 0.1.0

- Initial package version with JSON and YAML repair, optional crash capture, and the local replay and regression CLI.
