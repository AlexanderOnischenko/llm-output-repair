# Architecture and compatibility

## One package, two layers

- `api.py` defines the stable, small application-facing interface: `repair`,
  `repair_json` and `repair_yaml`. It owns format/policy dispatch and input validation.
- `controlled_json.py` implements conservative JSON decoding and diagnostics
  (`parse_json`, `JsonResult`), including strict-first behavior and token checks.
- `extract_json.py` and `extract_yaml.py` are inherited heuristic engines.
  They remain importable, and their helper signatures are not migrated in this
  productization step.
- `yaml_normalizer.py` and `yaml_transport.py` preserve specialized normalization
  and transport helpers.
- `__init__.py` explicitly exports supported entry points. Tests cover their
  intended behavior, and CI builds a redistributable wheel.

No runtime import points at Backplane, a client, a private prompt or an LLM service.
Packages needed at runtime are declared in `pyproject.toml`. The base installation includes Pydantic for
`dump_yaml`. The v0.2.0 baseline checks local comma repairs against source tokens.
The [JSON SAFE v2 contract](json-safe-v2.md) defines the required behavior
independently of the current candidate generator and its edit-family limits.

## Default policy decisions

- New `repair(..., format="json")`: SAFE JSON, object-root only.
- Existing `repair_json(...)`: legacy TOLERANT, to avoid breaking users.
- New and existing YAML entry points: TOLERANT by default, no SAFE YAML claim.
- Explicit `strict`: parse without repair. JSON rejects duplicate keys and
  the nonstandard constants NaN and Infinity; YAML uses PyYAML's safe loader.

`parse_json(..., policy="safe")` is still available for callers who need a
`JsonResult` with recovery metadata. Domain validation remains caller-owned.

## Error behavior

Invalid format/policy raises `ValueError`; non-string input raises `TypeError`.
Parsing failures propagate errors from the underlying parsers.
Crash capture requires an explicit recorder or logger. Callers should not log raw exceptions or
payloads indiscriminately because some parser errors include input excerpts.

## Compatibility contract

No breaking renames or moves of existing modules in this step. In particular,
`extract_json_new` continues to return a JSON-formatted **string** rather than
a decoded object, and `extract_yaml_new` returns a decoded Python value.

Future changes should include regression tests for both layers. Only promote
repairs into SAFE when their candidate boundaries, uniqueness and data
preservation can be checked independently. An optional JSON schema hint applies only to competing syntax interpretations. Application validation remains caller-owned.

## Distribution compatibility

The PyPI beta distribution is `structured-output-repair`. The import namespace
`llm_output_repair` and the diagnostic CLI `llm-repair` remain stable.
Install the renamed distribution in a fresh environment and update any
dependency declaration that names the old Git distribution. The main parsing
APIs apply the same input length limit to JSON and YAML. The TOLERANT JSON
fallback also caps repeated suffix scans. These are input and work checks
at specific boundaries.

## Optional crash capture

Pass `recorder=CrashRecorder()` to the public entry points to capture terminal
failures in replayable form. The recorder uses a shared per-user directory and
deduplicates by operation, original input and parser options. The CLI reads
these dumps, replays the same parser call and requires an explicit expectation
before promoting a dump to a fixture.

`crash_logger.py` provides `CrashLogger` for diagnostic files, including inputs
truncated to the configured limit. The public entry points accept
`crash_logger=` for callers using that format.
