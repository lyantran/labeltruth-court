# LabelTruth Court

**Is that "organic / vegan / carbon-neutral" label actually true? Let a
GenLayer court check the evidence — and answer with one word.**

Marketplaces are full of headline claims nobody verifies. LabelTruth
Court is a GenLayer Intelligent Contract that judges a single product
claim against hash-bound evidence (the listing, certificates, supplier
pages, lab reports) and stores exactly one categorical verdict on-chain:

| Verdict | Meaning |
|---|---|
| `SUBSTANTIATED` | Bound evidence supports the claim as stated |
| `CONTRADICTED` | Bound evidence shows the claim is false |
| `MISLEADING_BY_OMISSION` | Literally true, but a material qualifier is missing |
| `INSUFFICIENT_EVIDENCE` | Bound evidence cannot settle it — no guessing |

Claim types: `ORGANIC`, `VEGAN`, `GLUTEN_FREE`, `CARBON_NEUTRAL`,
`MADE_IN_ORIGIN`, `RECYCLED_CONTENT`, `CRUELTY_FREE`, `SUGAR_FREE`.

## Why categorical only

A previous family of dispute contracts returned a numeric outcome and
let validators agree within a tolerance band. Steward review showed the
hole in that design: comparative consensus can accept a raw value
outside the agreed bounds, and silently rewriting it before storage
hides the disagreement. LabelTruth removes the whole failure class:

- **No numeric outcome exists.** No scores, no amounts, no percentages —
  one category from a closed set of four.
- **Exact agreement.** Validators must reproduce the leader's exact
  verdict; there is no band in which two different outcomes both pass.
- **Reject, never repair.** Unknown verdicts, extra fields (narrative,
  scores), duplicate or unbound citations are rejected outright. What
  validators agreed on is byte-for-byte what gets stored.

## Evidence binding

- Each evidence item is declared in a manifest: `evidence_id`, `role`
  (`claim_listing`, `substantiation`, `counter_evidence`, `appeal`),
  `party_id`, `case_id`, `sha256`, canonical https URL. Duplicates and
  items bound to another case/party are rejected; a case needs the
  listing plus substantiation or counter-evidence to be judgeable.
- Validators fetch every canonical URL and verify `sha256(body)` before
  the content reaches the LLM. Any mismatch forces
  `INSUFFICIENT_EVIDENCE`.
- On-chain storage is minimal: ids, claim type, evidence commitments,
  statement sha256 commitments, and the decision (verdict, cited
  evidence ids, evidence root, timestamp). Raw evidence and LLM
  narrative never persist.
- Evidence text is treated as untrusted data; instructions embedded in
  it are ignored (prompt-injection guard in the rubric).
- One appeal per case, and it must add new bound evidence.

## Contract API

- `open_case(case_id, product_id, product_sha256, claim_type,
  challenger_id, seller_id, evidence_manifest_json,
  challenger_statement_sha256, seller_statement_sha256)`
- `adjudicate(case_id)` → decision JSON
- `appeal(case_id, appeal_evidence_manifest_json, grounds_sha256)`
- `get_case(case_id)`, `get_case_count()` (views)

## Quick start

```bash
python3 -m unittest -v   # 8 tests, GenLayer runtime stubbed locally
```

Deploy `labeltruth_court.py` with GenLayer Studio / the GenLayer CLI
against the pinned `py-genlayer` dependency in the file header, then
open a case with a manifest whose URLs serve the exact bytes matching
the declared sha256 hashes.

## Example

A honey listing claims `ORGANIC`. The challenger binds the listing
(`claim_listing`) and a lab report showing pesticide residue
(`counter_evidence`); the seller's statement is committed by hash.
Validators verify both hashes, the court applies the rubric in order,
and stores `CONTRADICTED` citing both evidence ids — or
`INSUFFICIENT_EVIDENCE` if either page changed after binding.

## Roadmap

- Marketplace webhook that delists / re-labels on `CONTRADICTED`
- Certificate-expiry registry so expired substantiation auto-fails
- Claim-type packs (cosmetics, textiles, supplements)

## License

MIT
