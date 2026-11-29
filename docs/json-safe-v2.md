# JSON SAFE product contract v2

**Target behavior.** Package v0.2.0 is the implementation baseline. Tests mark
requirements that still need implementation. This contract version is
independent of the package version.

## Normative rules

| Rule | Required behavior |
| --- | --- |
| SAFE-01 | Recover one JSON object deterministically and locally, without inference. An already valid object passes through unchanged when it satisfies supplied constraints. SAFE remains object-root only. |
| SAFE-02 | A complete object can occur under a plain text heading without a code fence or in a fenced block. Remove surrounding text when its role as presentation is clear and the rest of the input contains no competing structural payload. Apply this rule before or together with supported syntax repairs. |
| SAFE-03 | Recover malformed syntax when the complete input admits exactly one lossless interpretation under the supported transformations and supplied constraints. Preserve all evidenced keys, values, nesting, array order, string contents and JSON types. |
| SAFE-04 | Reject competing document spans, duplicate keys after decoding (including escaped spellings and repeated equal values), non-finite numbers, unsupported data edits, empty input and unaccounted structural fragments. Reject incomplete data, including missing keys or values, unclosed structures and placeholders for missing values. |
| SAFE-05 | Compare all admissible interpretations. Reject when none remain or when different lossless interpretations remain. Use supported grammar or schema constraints when supplied. Their role is to exclude candidates. They never authorize data insertion, coercion, field deletion or selection of one competing document at the cost of another. |
| SAFE-06 | A parser comparison, invariant, schema match or parse success alone does not supply evidence that an edit preserves all source data. On incomplete candidate enumeration or bounded-search exhaustion, fail closed. Existing public JSON entry points share SAFE behavior when invoked in SAFE mode. |

A **competing structural payload** includes a second JSON value, even where
it decodes identically or is a scalar or array that SAFE could not return as
the root. It also includes a fragment indicating another value was started,
such as an object with its opening key and colon. Whitespace, a text heading,
ordinary explanatory prose, and an unambiguous fence can serve as presentation.
Interpret quotes and escape sequences before recognizing structure. Punctuation
inside the selected object's strings remains data. A JSON literal used as a
standalone apparent heading, such as `true:`, has a potential structural role.
The supported plain-text heading rule excludes it. A prose suffix such as
“Truncated output” can be presentation when the input contains a complete
object and no unfinished structured fragment.

### Supported edits and limits

The table defines the v2 scope for qualification. Several edits can compose
when each has a source witness and enumerating all admissible combinations
still gives a unique result. An implementation's one-edit-family limit is
not a qualification rule.

| Source evidence | Admissible transformation and boundary |
| --- | --- |
| A single object with proven presentation text or fencing | Remove the presentation. Account for the entire original input, including text after the object. |
| Complete members or array values with separator errors | Insert a missing separator at an evidenced token boundary or remove surplus separators. Keep all adjacent keys and values. Adjacent unquoted literal tokens without a separating boundary remain unsupported. |
| Surplus commas at object edges or on either side of a member's existing colon | Remove punctuation only when quoted keys, colon, and complete values determine the member structure. A boundary comma run can be removed when all members are complete. A leading array comma or repeated terminal array commas can indicate missing positions and must be rejected. An ordinary single trailing delimiter after a complete value can be removed. |
| Complete bare key or recoverable string escaping with its source material present | Quote a bare key or escape literal control characters when doing so preserves the decoded key or string. If quote boundaries could instead yield different values, retain both interpretations for ambiguity checks. |
| An exact complete object followed only by surplus closing delimiters | Discard the unmatched closing punctuation when it introduces no second value or competing interpretation. Do not add a missing delimiter to an incomplete object. |

Candidate equality is type-aware and recursive. Compare object members by
decoded key and value, arrays in order and strings by decoded content. Treat
multiple edit paths that preserve the same value **and account for the same
payload** as one interpretation. Compare boundaries and preservation evidence
before deduplicating values. Never use edit count, discovery order or a schema
score to break ties.

## Optional schema-aware repair

**Proposed API**, keyword-only on the existing entry points:

```python
parse_json(raw, *, policy="safe", schema=None, ...) -> JsonResult
repair(raw, *, format="json", policy=None, schema=None, ...) -> object
repair_json(raw, *, policy="tolerant", schema=None, ...) -> object
```

Existing defaults, return shapes and diagnostic parameters remain. A
non-None `schema` is allowed only for JSON SAFE, so callers of `repair_json`
must explicitly opt into SAFE when using it. `schema=None` preserves the
schema-free v2 behavior. The initial schema format is an in-memory mapping
in the [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12)
dialect. Document the supported validation vocabulary before shipping.
Unsupported dialects or validation features, invalid schemas and references
that require external resolution fail with `ValueError`. Validation is
deterministic, local and non-mutating. No network resolution, defaults,
coercion, pruning or synthesis. A future explicitly supported grammar has
the same filtering contract and must identify its dialect and version. This
proposal does not define a grammar parameter.

Validate every admissible candidate, including a clean input. Return only
when precisely one value survives. Invalid schema options, zero surviving
candidates or multiple surviving candidates raise `ValueError`. A schema
cannot override duplicate keys, missing data or competing document spans.

## Examples

| Input or situation | Expected |
| --- | --- |
| `Result:\n{"x":1}` or prose around a complete single object | Accept `{"x":1}`. |
| Labeled JSON fence containing `{"x":1,}` | Accept `{"x":1}`. |
| `{"x":[1,,2],,"y":false}` | Accept `{"x":[1,2],"y":false}`. |
| `{"x":["one" "two"]}` without constraints | Reject. Separator insertion gives two strings, while escaping the internal quotes gives one string containing both. |
| Same input with an exact array length of two or one | Select the corresponding lossless interpretation, provided both are supported and all other constraints pass. |
| `{"x":1} [2]` or two identical objects | Reject competing payloads. |
| `{"x":1,"x":1}`, `{"x":}`, `{"x":[1,...,2]}`, `{"x":1e400}`, or empty input | Reject even if a schema would accept a value obtained by dropping or inventing data. |

This contract concerns JSON SAFE. It leaves STRICT, legacy TOLERANT and YAML
defaults in place. The [oracle and acceptance protocol](json-safe-v2-oracle.md)
records which baseline test expectations change.
