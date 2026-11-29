# JSON SAFE v2 oracle and acceptance

**Oracle revision** `json-safe-v2/1`

**Code baseline** `v0.2.0`, commit `16562cc8c4f26fe5f794969ceaa6278b30568691`

**Behavior** [JSON SAFE product contract v2](json-safe-v2.md)

## Test expectation changes

The old cases below moved from rejection subtests in
`test_controlled_json.py` to exact positive tests in
`test_json_safe_v2.py`. Each ID names the original input at its new location.

| New IDs | Prior rejection group | Reason for the change |
| --- | --- | --- |
| E01 | Labeled fences | A plain heading can wrap a complete object without fencing (SAFE-02). |
| E03 | Labeled fences | A prose suffix leaves the fenced object complete and introduces no structural payload (SAFE-02, SAFE-04). |
| E04 | Labeled fences | The only syntax edit is deleting a trailing comma inside the complete framed object (SAFE-02, SAFE-03). |
| A01 | Repeated array separators | One interior run and one ordinary trailing comma are independently evidenced (SAFE-03). |
| A02 | Repeated array separators | The run contains only separators, and whitespace marks a missing boundary between full numbers (SAFE-03). |
| A03 | Repeated array separators | Both the array run and the object run separate complete values or members (SAFE-03). |
| A04 | Repeated array separators | The interior run and the prose suffix can be handled together (SAFE-02, SAFE-03). |
| O01, O02 | Repeated object separators | Leading and terminal object commas alone carry no additional member when all keys and values are accounted for (SAFE-03). |
| O03 | Repeated object separators | Adjacent complete members evidence a missing boundary; another boundary contains a redundant run (SAFE-03). |
| O04, O05 | Repeated object separators | Interior object runs compose with a trailing delimiter or with a run between complete nested array values (SAFE-03). |
| O06 | Repeated object separators | Object separator repair preserves every member after detaching prose (SAFE-02, SAFE-03). |
| C01 | Key–colon comma repair | The existing colon and following full value determine the member despite an intervening comma (SAFE-03). |
| C02 | Key–colon comma repair | A run before an existing colon is punctuation between a complete key and its colon (SAFE-03). |
| C03, C04 | Key–colon comma repair | The key–colon edit composes with object-member or array-value separator repair (SAFE-03). |
| C05, C06 | Key–colon comma repair | The key–colon edit composes with a redundant leading or trailing comma in a complete object (SAFE-03). |
| C07 | Key–colon comma repair | The same member boundary is present after detaching prose (SAFE-02, SAFE-03). |
| C08 | Key–colon comma repair | The colon identifies one edit and two complete adjacent members evidence the other (SAFE-03). |

Remaining rejection subtests enforce competing values or spans, incomplete
data, unsupported edits, duplicate keys, overflow, or ambiguity. They remain
ordinary gates. Leading and repeated terminal array commas remain guarded
because they can represent missing slots. The direct `_repair_commas`
character-for-character assertions and the mocked legacy dispatch check in
`test_controlled_json.py` are implementation tests. Their current expected
results remain intact. A future implementation may replace the dispatch
assertion with equivalent public coverage when the dispatch mechanism changes.
STRICT, TOLERANT, YAML, crash recording and the native regression workflow
retain their compatibility tests.

## Qualify private dumps

1. Pin the input file SHA-256, case ID, raw-input SHA-256, operation, policy,
   parser/environment identity, and any grammar/schema fingerprint and dialect.
   Deduplicate exact input and effective options together. Preserve the original
   capture's provenance, including any known defect in its version label.
2. Reproduce the exact call offline with `llm-repair replay`. Use explicit
   operation and options, rather than accepting any successful parse. Replay is
   historical observation, independent from the v2 expected result.
3. Inventory document spans and possible structural fragments outside them.
   For each allowed transformation, record its source evidence, complete
   candidate and proof that all structured material is accounted for. Compare
   different plausible interpretations, including those yielding different
   values. A strict duplicate-aware whole-object decode is sufficient evidence
   for the body of a proven plain-heading envelope. A secondary strict decoder
   can cross-check a result but does not prove unique interpretation.
4. Record a reviewed `ACCEPT_EXPECTED` with one exact type-aware value,
   `REJECT_EXPECTED` with a concrete rule violation or unresolved ambiguity,
   or `ORACLE_REQUIRED` with the competing explanations or missing evidence.
   For a supplied schema, record all pre-filter interpretations and the reason
   each passed or failed. Verify retention and absence of coercion or defaults.
5. Keep a new private successor cohort and a case-level migration ledger.
   For every historical rejection that becomes accepted, link the old fixture
   hash, new exact oracle, evidence and rule. Keep all v1–v6 fixtures, manifests
   and receipts as historical artifacts. Historical positive and still
   normative negative cases remain mandatory in the successor comparison.
   Unresolved cases are reported separately. Do not automatically promote
   unresolved cases or every old rejection. A cohort fingerprint must bind the
   exact expectations, input bytes and constraints. Use SHA-256 over a canonical
   JSON manifest with sorted keys and compact separators. Order the case list
   by case ID and include the contract revision. The existing fixture
   format and CLI can carry schema-free promoted cases. Schema-aware fixture
   serialization and replay are future API work.
6. Freeze the qualified cohort, its source provenance and the acceptance
   commands before implementation. Keep original inputs, expected private
   values, schemas and evidence local. When review requires reference to a
   private case, share its ID/digest and rule rather than the payload.

The read-only baseline checks all v1–v6 cohorts against their historical
expectations, with v1 loaded from its nested corpus directory. That gives
7/7, 19/19, 58/58, 67/67, 107/107 and 113/113. These counts include duplicate
fixtures across versions. The v1 check includes its original known-bad case,
which now matches the frozen accepted value. A fresh contract baseline does
not reinterpret these receipts as v2 verdicts.

## Preliminary real-dump qualification

The reviewed batch has 81 unique indexed inputs. A duplicate-aware strict
decoder confirmed 72 complete, standalone objects with one plain heading
(60 new exact inputs and 12 repeats), so their candidate v2 expectation is
acceptance of the exact decoded object. Eight cases contain a strict object
before an independent fenced strict object and retain rejection. One is
empty and retains rejection. The v0.2.0 native observations are rejections
for all 81.

The separate private overlay records expected-value digests and the source
witness per case. It also identifies nine previously qualified array-string
ambiguities among the historical rejections. Five v6 rejection fixtures
require a separate case-level v2 decision about their presentation or fence
boundaries. Keep their historical expectations and defer them from any worker
cohort until that decision is recorded. The draft overlay is input to a
future independent review rather than a frozen promotion decision.

## Independent acceptance of the next experiment

- Bind approval to a tested candidate tree and a pinned v2 oracle. An assessor
  independent of implementation reviews exact outputs, input spans and data
  preservation. Both public synthetic cases and real private examples are
  required where the proposed change claims coverage.
- Before implementation, declare which RED IDs and private cases the change
  will close. On the candidate, remove their applicable strict XFAIL markers
  after verifying exact outcomes with `--runxfail`. Untargeted RED IDs stay
  visible. An unexpected failure, unexpected pass, or disappearing case is a
  review event, never a reason to loosen the oracle.
- Require full pytest and all enforced baseline positives and negatives.
  Compare historically rejected cases by the separately reviewed v2 migration
  ledger. Require zero unexplained changes and reject any duplicate key,
  ambiguous payload, dropped data or synthesized value that becomes accepted.
- Verify the native installed-package entry points and relevant Fetchgraph
  integration offline. For schema-aware work add zero, one, and multiple
  survivors, preserve schema-mismatching clean and uniquely repaired objects, and prove
  that missing values and competing spans still fail and references are never fetched. Preserve exact outcome
  provenance across replay. Full cohort counts and fingerprints must agree.
- Keep `ORACLE_REQUIRED` outside the success denominator and expose it in the
  report. Closure needs independently reproducible evidence of all claimed
  cases, including before/after terminal status and exact candidate identity.

The frozen [public baseline](json-safe-v2-baseline.json) lists the known RED
nodes. Run from the checkout with the package installed in the test
environment:

```sh
python -m pytest -q
python -m pytest -q --runxfail tests/test_json_safe_v2.py
```

The second command intentionally exits 1 on the baseline. A different RED
set from the recorded node IDs needs investigation.
