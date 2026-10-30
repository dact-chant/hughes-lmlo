# Revision C — integrated website review

Generated after `npm run test:site` by `python3 -B scripts/review_chant_pages.py`.

## What changed on Hugo pages

| Previous presentation | Integrated presentation |
|---|---|
| Opaque occasion/service codes repeated for each chant | Occasion metadata once, service headings, source-derived incipits and a passage contents list |
| `|g19` as the principal summary | O sapiencia, linked by the unchanged canonical node ID |
| Folio note omitted from reading view | f. 235v, before Psalm intonation, attached to the occasion |
| Universal normalized `1 → h` pitch preview | Header final with disclosed display register; supported B-sign readings are labeled, unresolved accidentals withhold notation |
| Information/name blocks presented like chants | Separate General information and Proper-name index sections |
| Encoded capitals/enclitic coding in main text | Reading form with source spelling, separate variants/apparatus, original codes under inspection |
| Raw diagnostic passage dominates the page | Technical data and unchanged raw preview in keyboard-operable disclosure controls |

## Direct pages for review

- `/records/humberts-antiphonal/humberts-antiphonal-ch-d-1-node-00300/` (complete O-antiphon occasion).
- `/records/rhymed-offices/rhymed-offices-ch-ro-a-node-00002/` (Adalard, including a supported word-aligned pitch preview).
- Chant fragments use their existing canonical IDs, e.g. `#humberts-antiphonal-ch-d-1-node-00302`.

Top-level URLs, search-unit counts, manuscript parsing, source bytes and the unmodified font are unchanged. Original encoded search text remains indexed alongside new reading/metadata terms; no new filter or exact melodic-search engine is implied.

## Coverage and known limitations

`COVERAGE.json` identifies each record's counts and warning categories. `PAGE-SIZES.json` includes every generated chant page's uncompressed and gzip sizes. Counts indicate parser decisions, not full editorial verification.

### humberts-antiphonal

- accidentals_applied: 369
- accidentals_withheld: 715
- chant: 3233
- melisma_ambiguous_or_missing_word: 427
- melisma_match: 5623
- melisma_mismatch: 2
- melodyword_alignment_not_comparable: 16
- melodyword_match: 40726
- melodyword_truncated_or_unparsed: 3521
- occasion: 248
- pitch_preview: 1878
- proper_names: 1
- records: 248
- searchable_melody_match: 3057
- searchable_melody_mismatch: 1
- searchable_melody_not_comparable: 165
- service: 671
- withheld: 1345

Warnings (categories may overlap):

- absent_or_multiple_b_registers: 226
- accidental_apparatus_requires_review: 2
- chant_accidental_context_requires_review: 721
- cross_block_or_variant_scope: 3
- header_service_conflicts_with_parent: 273
- incomplete_source_block: 18
- inline_scope_crosses_words_or_articulations: 398
- missing_verified_final: 725
- ornament_without_preceding_pitch: 61
- qualified_accidental: 2
- qualified_extreme_pitch_requires_review: 121
- repercussion_without_preceding_pitch: 1
- service_parent_token_mismatch: 17
- sign_without_following_b_before_next_sign: 233
- syllable_without_pitch: 3
- transposed_or_unverified_modal_context: 279
- uninterpreted_closing_tag: 1
- uninterpreted_source_block: 1194
- unresolved_accidental_scope: 716
- unresolved_notation_or_clef_context: 235
- unresolved_source_marker: 1534
- unsupported_musical_material: 12
- unterminated_delimited_block: 14

### rhymed-offices

- accidentals_applied: 222
- accidentals_withheld: 805
- chant: 2852
- information: 66
- melisma_ambiguous_or_missing_word: 156
- melisma_match: 4411
- melisma_mismatch: 171
- melodyword_alignment_not_comparable: 133
- melodyword_match: 36304
- melodyword_not_comparable: 5
- melodyword_truncated_or_unparsed: 2798
- office: 70
- pitch_preview: 1861
- proper_names: 66
- records: 70
- searchable_melody_match: 2566
- searchable_melody_mismatch: 119
- searchable_melody_not_comparable: 300
- service: 311
- withheld: 1143

Warnings (categories may overlap):

- absent_or_multiple_b_registers: 102
- accidental_apparatus_requires_review: 7
- chant_accidental_context_requires_review: 899
- cross_block_or_variant_scope: 58
- header_service_conflicts_with_parent: 179
- incomplete_source_block: 23
- inline_scope_crosses_words_or_articulations: 569
- missing_verified_final: 146
- no_chantwords: 4
- ornament_without_preceding_pitch: 34
- qualified_accidental: 8
- qualified_extreme_pitch_requires_review: 113
- repercussion_without_preceding_pitch: 7
- service_parent_token_mismatch: 5
- sign_without_following_b_before_next_sign: 134
- syllable_without_pitch: 42
- transposed_or_unverified_modal_context: 215
- uninterpreted_closing_tag: 10
- uninterpreted_source_block: 629
- unknown_formatting: 8
- unresolved_accidental_scope: 825
- unresolved_notation_or_clef_context: 326
- unresolved_source_marker: 287
- unsupported_musical_material: 112
- unterminated_delimited_block: 28

## Output size

- Aggregate search-index gzip: **2,317,702 bytes** (approved budget: 2,359,296).
- Largest chant pages (HTML / gzip):

  - `rhymed-offices-ch-ro-x-node-00159`: 630,439 / 88,891 bytes
  - `rhymed-offices-ch-ro-e-node-00002`: 564,225 / 95,580 bytes
  - `rhymed-offices-ch-ro-x-node-00002`: 492,319 / 75,614 bytes
  - `rhymed-offices-ch-ro-s-node-00002`: 482,124 / 78,587 bytes
  - `rhymed-offices-ch-ro-y-node-00004`: 481,938 / 73,622 bytes

- O-antiphon page: 73,547 HTML bytes; 9,659 gzip bytes.

Compact projections omit the duplicated full musical event graph. Large chant front matter uses Hugo's JSON format rather than YAML flow objects, avoiding YAML alias limits. Gzip figures are local measurements, not proof of host compression or browser latency.

## Outstanding manual acceptance

Review desktop/mobile layout, keyboard use, font load/fallback, long-word overflow, browser console and stable fragment navigation. No automated test here replaces those browser checks. Accidental scope and unsupported annotations remain explicit limitations; their previews are withheld rather than silently repaired.
Checkpoint C and the original Checkpoint 4 remain subject to this review. Publication/rights and hosting approval remain separate release gates.
