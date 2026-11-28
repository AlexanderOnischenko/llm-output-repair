# Changelog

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
