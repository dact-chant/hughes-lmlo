# Andrew Hughes LMLO searchable website — plan

## Goal

Build a static, publicly hostable website that makes Andrew Hughes' *Late Medieval Liturgical Offices* (LMLO) material searchable and browsable. Use Hugo to generate the site and FlexSearch as the principal in-browser search engine. Keep the original disk files as the source of truth; make extraction and conversion repeatable, traceable, and non-destructive.

Work starts with `source-disks/` only. `texts-disks/` is deliberately deferred: it has not been investigated as part of this plan, and its formats and relationship to the source data must be audited separately before it is included.

**Working rule:** each checkpoint below is a stop-and-review point. Do not move to the next phase until the user has reviewed the stated evidence and accepted the checkpoint.

## What the source-disk investigation found

- The repository README says the disk contents are provided with permission from the Pontifical Institute for Medieval Studies (PIMS), and links to an Internet Archive copy of the disks. It does not state a specific license for a new website; confirm attribution and online redistribution expectations before publication.
- `source-disks/--README.1ST` (12 March 1996), `INST2.HLP`, `CHECK.LST`, `CH-READ.ME`, and `CHNTSRCH.DOC` describe installation, contents, encoding, and the DOS search utilities. The manuals caution that some encodings and analytical markings are inconsistent and should not be treated as editorially definitive.
- `source-disks/LMLO2/MSS-DATA/` contains nine compressed manuscript-data partitions (`.34S`) and the `MSS-0000.ASC` name/index file. The handbook's `SOURCES.ASC` describes roughly 3,000 sources, explains why their original order is significant, and identifies such fields as town/library/siglum, manuscript number, liturgical-book type, inventory completeness, and contents.
- `source-disks/CHANTS/HUMBERTS.ANT/CH-D-ALL.ZIP` expands to 14 files for Humbert's Antiphonal. `source-disks/CHANTS/RHYMED.OFF/ROCHANTS.ZIP` expands to 16 files of rhymed offices. The `CHANTS/LONGWRDS/` archives provide four supplementary long-word/melisma files; their role should be confirmed before deciding whether to expose them as records.
- The sample chant data has a hierarchy of file, occasion/office, service, and genre markers (`|F_`, `|.`, `|g`); distinct lines carry text (`/`), chant words (`\`), melody words (`\.`), melismas (`\#`), and searchable melody (`\``). Repertoire, manuscript, liturgical date, mode/final, and source references can appear in the surrounding metadata. The compressed chapter 9 (`LMLO2/BOOK/CHAP-2-9.ZIP`) documents this structure.
- The manuscript samples likewise contain explicit record markers and annotations. The data is not clean modern UTF-8: decompressed samples include DOS-era control/formatting bytes and text whose byte-to-character mapping needs to be determined and documented. Preserve original bytes and raw text; do not silently discard unknown markers or normalize the source in place.
- `CHNTSRCH.DOC` documents text and chantword search, including case-sensitive string matching, season and repertoire limits, and searching within space-delimited words. The README describes KLIC as an exact-string search with wildcard support. These manuals are useful behavioral references, not a requirement to recreate the old interface.
- A read-only integrity test passed for all 46 ZIP archives under `source-disks/`. A sample was inspected from the manuscript partitions, both chant collections, the source handlist, and the chant-format chapter. No archives were extracted into or changed within the disk directories.
- DOS programs are present in `source-disks/LMLO2/PROGRAMS/`, but the data and format documentation are independently inspectable. Reverse engineering is therefore a contingency, not a prerequisite. Consider DOSBox or Ghidra only if a concrete format/search question cannot be settled from the manuals and representative files.

## Product scope for the first release

### Include

1. Browse and search manuscript/source records from the LMLO2 manuscript data.
2. Browse and search the two principal chant collections: Humbert's Antiphonal and the rhymed offices.
3. Display useful hierarchical context (source/manuscript, season or occasion, service, genre) and retain the original notation/encoding alongside any human-readable presentation.
4. Provide filters supported by the source, such as collection, manuscript or siglum, season/occasion, repertoire, and service/genre when those fields can be extracted reliably.
5. Show attribution, source file/member, and a stable record reference so that a result can be checked against the disk data and relevant handbook guidance.
6. Present readable chant entries with documented occasion/service/genre metadata, separate editorial apparatus, and word-aligned musical information. Volpiano pitch rendering is now in scope, subject to the interpretation and verification requirements below.

### Defer

- The data in `texts-disks/` and cross-searching it with source-disk material.
- Reproducing the DOS installer, WordPerfect interface, or DOS utilities.
- Full facsimile engraving, reconstructed manuscript neume shapes, and performance/playback claims. Volpiano pitch display has been requested and prototyped, but its musical interpretation requires correction before acceptance.
- User accounts, editing, a database server, or other dynamic back-end services.
- Treating every notation marker as semantically normalized; preserve uncertain or irregular source readings faithfully.

## Proposed implementation

Keep all new application and pipeline code under `site/`. The disk directories remain outside Hugo's served content, so a site build cannot accidentally publish the original ZIPs or DOS executables.

```text
site/
  hugo.toml                 Hugo configuration and base URL
  content/                  authored pages and help/about material
  layouts/                  Hugo templates for browse, record, and search pages
  assets/                   styles and browser-side search UI
  scripts/                  repeatable archive extraction and parsing
  data/                     canonical generated JSON (or a documented build output)
  package.json              pinned FlexSearch/build dependencies
```

The exact generated-data location and whether derived JSON is committed should be decided when the first parser slice exists. Either way, the same command must rebuild it from the unchanged `source-disks/` inputs, with a report of archive members, record counts, warnings, and failures.

### Data pipeline and record model

- Read ZIP members without modifying the originals. Record each input archive, member name, checksum, and source location in the conversion report.
- Determine byte encodings and the role of control/formatting bytes from the manuals and byte-level samples. Preserve raw bytes or a reversible raw-text representation as well as decoded display text. Escape all rendered text.
- Parse records into explicit, versioned JSON structures. Prefer one searchable record per manuscript entry and one per meaningful chant unit (office/occasion or service/genre as the source structure permits), linked to its parent and retaining original order. Keep both structured fields and the complete source transcription; do not use a lossy flat-text-only conversion.
- Make IDs deterministic from stable source identifiers and archive/member location; record ambiguous IDs and duplicates for review rather than merging them automatically.
- Keep parser tests against small, checked-in fixtures derived from representative source excerpts. Add regression fixtures for unusual characters, wrapped lines, absent fields, duplicate-looking sigla, and special chant markers.

### Hugo and search

- Hugo produces all browse and detail pages as static files. Data pages should link back to the source collection and provide canonical, shareable URLs.
- FlexSearch is the primary browser search engine. Build a static JSON payload from the canonical records and load the appropriate index on the search page; no search server or runtime database is required.
- Index distinct fields rather than one undifferentiated blob: manuscript names, sigla, library/place, shelfmarks, contents, chant text, occasion, and source annotations. Provide collection and metadata filters and useful snippets.
- Preserve original punctuation and notation in display data. Build separate, explicitly documented search-normalization fields so ordinary prose can be searched conveniently without corrupting symbols or source text.
- Test FlexSearch tokenization against punctuation-heavy codes and chant pitches. Implement a deliberate exact/special-string query path for musical strings where normal tokenization would lose meaning; FlexSearch remains the main index/retrieval engine. Match KLIC/CHNTSRCH behavior only where useful and explain any differences in the site's search help.
- Measure the full index and first-load cost before choosing index partitioning or lazy loading. Set a payload/performance budget at the data-model checkpoint based on the real corpus and target devices.

## Roadmap and acceptance checkpoints

### Phase 0 — approve scope and publication conditions

Confirm that the first public milestone is source data only, approve the proposed record types and search expectations, and resolve the attribution/redistribution question with the appropriate rights holder or project owner. Decide the initial hosting target (or keep the build hosting-neutral) and acceptable browser/index size targets.

**Checkpoint 0 — scope acceptance (pause).** Acceptance: user agrees to the source-only first release, deferred text disks, what counts as a searchable record, publication/attribution path, and the first-release non-goals.

### Phase 1 — format audit and representative parser proof

Inventory the 46 source ZIPs and their members; compare archive inventories with `CHECK.LST` and the handlists. Inspect byte-level examples from each data family, including at least one complete manuscript entry, one Humbert occasion, and one rhymed office. Document character decoding, control markers, hierarchy, line wrapping, source order, and fields that cannot yet be interpreted. Create a small read-only extractor and emit a human-reviewable sample JSON file plus an audit report. Do not run or decompile the DOS programs unless this work reveals a specific unresolved question.

**Checkpoint 1 — format/parser acceptance (pause).** Acceptance tests:

- All ZIPs are readable and every expected member is accounted for; failures or mismatches against `CHECK.LST` are reported, never silently skipped.
- Sample JSON retains the full source text and order, has a source pointer for every record, and clearly distinguishes confirmed fields from uncertain ones.
- Reviewers can verify representative manuscript, text, chant, and pitch data against the original member. Unknown bytes/markers survive round-trip tests.
- Any parser assumption that changes meaning or discards source information is surfaced for approval.

### Phase 2 — canonical model and complete source-disk conversion

Implement the deterministic pipeline for all manuscript partitions and both principal chant collections. Add a completeness report (input-to-output counts, unparsed regions, duplicate IDs, encoding substitutions, warnings, and source links). Keep long-word/melisma supplements available for validation; expose them as searchable records only if their role is understood and approved. Establish canonical field names and the special-character search normalization rules.

**Checkpoint 2 — corpus/model acceptance (pause).** Acceptance tests:

- Repeated runs produce identical structured output and report results.
- Every source member and record is either parsed or explicitly listed as unparsed/unsupported; there are no silent drops.
- Record totals and sample record fields reconcile with source handlists and manual inspection. The audit report explains known exceptions and duplicates.
- Users approve the record granularity, fields, display-vs-search normalization, and the measured search-index size budget before UI integration.

### Phase 3 — Hugo/FlexSearch vertical slice

Create the Hugo project in `site/`, with a responsive home/browse experience, collection selection, record detail template, and a working FlexSearch page using the representative dataset. Implement text search, metadata filters, result snippets, stable links, and an accessible no-results/error state. Add search help for punctuation and chant-string queries. Build and serve locally with Hugo; do not require a production service.

**Checkpoint 3 — prototype acceptance (pause).** Acceptance tests:

- The representative records can be browsed and linked between parent/child levels without losing source references.
- Known sample queries find the expected manuscript and chant fixtures, including plain-text, siglum/code, and notation-heavy queries; false positives and normalization behavior are reviewed.
- Search filters combine correctly, result snippets are escaped, and original encoded material remains available on detail pages.
- Keyboard-only interaction, narrow-screen layout, browser console, and direct loading of a record URL pass the agreed smoke checks.

### Phase 4 — complete corpus integration and research QA

Generate the full static collection and search indexes. Inspect representative records across all partitions, unusual files and seasons, and long/irregular chant encodings. Validate stable IDs, ordering, citations, links, escaping, accessibility, and performance on a clean production build. Add regression tests for any accepted parser corrections. Publish a data/encoding note explaining what the site preserves, transforms, or cannot interpret.

**Checkpoint 4 — full-corpus acceptance (pause).** Acceptance tests:

- Every source archive member has an explicit disposition in the build report; no source data changed during the build.
- Search results and counts are reproducible, and a reviewer can trace a result from UI to canonical JSON to the exact archive/member and source passage.
- Known-query checks cover manuscripts, offices, metadata, text, and symbolic chant searches; no unresolved high-impact parsing issue remains.
- The complete site build meets the accepted index/page-size and interaction budgets on representative desktop and mobile browsers.

### Phase 5 — release preparation and publication

Set Hugo's production `baseURL`, verify static-host routing and direct links, include PIMS/author attribution and appropriate source/rights information, and run the final accessibility, link, security/escaping, and clean-build checks. Choose a static host only after publication permission and ownership are clear.

**Checkpoint 5 — release acceptance (pause).** Acceptance: the owner approves the public attribution/rights statement, hosting target, visible known limitations, and final smoke-test results. Deploy only after this approval.

### Phase 6 — separate texts-disk project (later)

After the source-disk release has been accepted, audit `texts-disks/` from its own README/help files, archive inventory, and representative payloads. Determine whether its structure shares stable IDs or cross-references with source-disk records, then propose a separate schema extension and acceptance checkpoint. Do not assume the chant/manuscript parser applies to those files.

## Chant-parser revision — review and work plan (29 October 2026)

### Current status and priority

The static site and loss-preserving corpus exist, with a first manuscript parser and a preliminary chant display in `site/scripts/parse_chant_records.py`. The chant projection currently separates some encoded layers, but does not adequately interpret headers, inherited metadata, editorial apparatus, or musical events. Automated build success is not evidence of interpretive correctness: Checkpoint 4 remains open, and the chant corrections below are prerequisites for its acceptance.

At the start of this revision, `npm run test:source` passes 27 tests and `npm run test:site` passes 10 search queries and six Hugo-output checks. These are regression baselines, not approval of the current musical output. The search-index budgets remain **1.5 MiB gzip per collection and 2.25 MiB aggregate**. Publication rights/attribution and manual browser review remain outstanding.

This work concerns the two existing chant collections, initially proved against the Humbert O-antiphon passage. Do not expand into `texts-disks/`, redesign the manuscript parser, change source archives, or promote the LONGWRDS supplements into independent records. The unheaded library-reference block must remain explicitly uninterpreted as a manuscript.

### Documentation-led corrections

- **Recover the documented hierarchy.** `CHAP-2-9.ZIP!CHAP-9.V2`, §§900–902, describes file/season → office or occasion → service → genre/item. The WordCruncher marker levels are not themselves a complete semantic model. In particular, `|g1` and `|g2` can introduce general information and proper-name indexes; they are not automatically chants. Preserve the existing canonical spans and IDs while adding semantic roles.
- **Separate formatting from reading content.** `CHAP-2-2.ZIP!CHAP-2.V2`, §208, documents guillemet-delimited formatting: `MDBO` is bold, `MDNM` resumes normal type, and other commands control tabs, headers, and pages. Remove or interpret recognized formatting in the reading projection only. Keep exact bytes and the existing escaped diagnostic preview unchanged. Unknown bytes/glyphs, including the isolated `▌`, require an explicit unresolved annotation rather than silent deletion.
- **Parse header metadata rather than repeat it.** `CHAP-8.V2`, §§804–805, explicitly defines mode/final formulas: `.2d` means **mode 2, final D**. The previous blanket statement that these complete entries contain no final pitch is incorrect. Pitch digits alone are relative; a documented header can supply a final pitch name. It does not by itself determine a unique modern display octave, original clef, or performance frequency.
- **Handle accidentals as positioned events.** `CHAP-8.V2`, §§816–817, describes `<` as an accidental at its encoded position, normally B-flat, including occurrences between words and signature-like usage. It is not generally an instruction to flatten the preceding numeric pitch. The current per-note interpretation and insertion of a Unicode `♭` into a Volpiano string must be replaced or withheld until justified. Preserve position and distinguish resolved interpretation from unknown accidental scope.
- **Parse logical blocks, not just physical lines.** `CHAP-8.V2`, §§813, 826–833, documents syllables, long-chantword continuations, comments/apparatus, variants, and ancillary indexes. Respect these delimiters across wraps, and distinguish numbered stanzas and indexing-control backslashes from musical phrase boundaries.
- **Keep literary and editorial features distinct.** Final-letter capitalization and initial-letter capitalization have documented structural uses (§§823–824); `+que` marks an enclitic (§813). Produce readable text without silently modernizing spelling, inventing punctuation, or treating every capital as a conventional proper-name capital. Preserve the encoded forms and record any interpreted boundaries separately.

Primary references are in `source-disks/LMLO2/BOOK/`: `CHAP-2-2.ZIP!CHAP-2.V2`, `CHAP-2-8.ZIP!CHAP-8.V2`, `CHAP-2-9.ZIP!CHAP-9.V2`, `QRG2.ZIP!QRG.V2`, `HLISTS2.ZIP!HLIST.V2`, and `APPNDCS2.ZIP!APP-7-13.ASC` / `LIT-YEAR.ASC`. `source-disks/CHNTSRCH.DOC` supplements the search behavior. Interpretations must cite the relevant section or entry; labels inferred from liturgical context must be distinguishable from explicit source fields.

### Proposed semantic model and presentation

Retain the canonical byte-preserving corpus as the source layer. Add a versioned interpretation layer with:

- **Occasion/office:** source code, readable label and its evidence, season context, liturgical/calendar codes, qualifiers such as ferial, folio references, and opening notes.
- **Service:** source code, expanded service name, locally stated versus inherited metadata, and ordered children.
- **Chant/item:** stable existing ID or stable fragment link, readable incipit, source-order position, service/genre/reference components, mode, final pitch name, and qualifications/uncertainties. Keep the literal full header available for inspection.
- **Text and apparatus:** separate main text, variant readings and their tags, editorial notes, stanza/repetenda/line-ending annotations, and links to affected words where unambiguous. Do not assume that every `/(...)` suffix is a variant or attach a note to a word on conjecture alone.
- **Music:** chantwords with syllable-group codes and ordered pitch/annotation events; parsed melodywords and their syllable counts; melismas with word, syllable ordinal, and reported pitch count; searchable-melody header and segments. Ancillary indexes are source-supplied derivatives, not independent reconstructions of missing notes.
- **Provenance and coverage:** source byte/line spans, documented versus inferred status, raw code, unresolved tokens, and validation warnings. Account for occasion/service preambles and non-chant information blocks as well as chant bodies.

The default page should show the readable occasion heading and folio once, services as sections, and chants by incipit with concise metadata. Main text and notes should be readable without opening technical encoding panels. Put encoded headers, ancillary indexes, diagnostic markers, and the unchanged source preview in clearly labeled inspection sections. Do not change existing top-level URLs/search units during the first parser slice; use stable chant anchors before considering a separately reviewed change in search granularity.

### Revision A — fixtures, evidence, and semantic structure

1. Establish byte-level fixtures from the exact canonical source spans, beginning with member `CH-D-1.40`, SHA-256 `c22aa045486a68db48ed09419d7a64f96c1edf0aff2642cd044261a5df15515f`, occasion `humberts-antiphonal-ch-d-1-node-00300`, lines 1461–1511 inclusive. Include the complete occasion, not just its first three chants.
2. Document the grammar and expected interpretation with handbook references; inspect contrasting Humbert services and rhymed-office information/name blocks. Include wraps, stanzas, inline comments, variants, long-word continuations, and unknown-marker cases.
3. Implement recognized formatting handling, logical-block parsing, semantic node roles, and source-linked occasion/service metadata. Preserve unknown tokens and report unconsumed regions. Do not rewrite canonical offsets or source bytes.
4. Parse chant headers and build structured text/apparatus fields; distinguish explicit values from inherited and context-derived labels. Add tests for `.2d`, ferial, folio `235v`, the “modern” variant, and the syllabification note. Avoid unsupported expansion of `Os`, `Oa`, `Or`, or calendar codes.

**Checkpoint A — structure acceptance (pause).** Present sample structured output and a readable outline of the complete O-antiphon occasion. Acceptance: the folio note is no longer omitted; the seven chants retain source order; service/genre/mode/final are intelligible; information/name blocks are not mislabeled as chants; recognized formatting does not leak into reading fields; and every interpreted or unresolved element has traceable evidence. Raw previews and source bytes must be unchanged. Review this slice before proceeding to musical interpretation.

### Revision B — musical grammar and verified rendering

1. Replace the per-character rendering shortcut with source-positioned musical events. Cover relative pitches, repeated pitches (`=`), syllable/neume separators, articulations, incises, plicas, quilismas, clef changes, accidentals, and qualified/extreme pitches. Verify the third-below-final symbol against bytes and examples instead of treating it as an arbitrary separator.
2. Reassemble documented long-chantword continuations and preserve inline apparatus. Parse melodyword counts and melisma links; compare with the main transcription where comparable. Report mismatches instead of silently repairing source-derived indexes, including truncated melodywords.
3. Derive pitch names from a verified mode/final header when available. Choose and disclose a modern display octave separately. For missing or ambiguous final context, withhold rendering or offer an explicitly separate normalized contour. Do not use a universal diatonic `1 → h` mapping as though it preserves each mode's interval structure.
4. Resolve accidental identity, placement, and scope only where evidence supports them. Encode supported accidentals using verified Volpiano characters; never substitute a generic Unicode sign inside the notation string. If unresolved, explain the limitation and avoid a misleading complete score.
5. Render supported word-aligned material with accessible text/code equivalents and explicit distinctions among encoded pitch names, display-octave choices, normalized contours, and unresolved source notation. Preserve neume boundaries where documented without claiming to reconstruct all manuscript shapes.
6. Keep the original Volpiano Basic font unmodified/unconverted, preserve author credit and embedding-license documentation, and do not offer the font as a download.

**Checkpoint B — musical acceptance (pause).** Review hand-checked examples for O Sapientia, O Adonai, O Radix Jesse, a transposed-mode chant, and ambiguous accidental/continuation cases. Tests must verify musical events and resulting pitches, not merely that a string starts with `1---`. Existing inaccurate previews must be corrected or withheld with a reason. Check text/word alignment and actual font rendering in a browser.

### Revision C — website integration, search, and corpus QA

1. Integrate the accepted model into `site/scripts/build_site_data.py`, `site/layouts/records/single.html`, and `site/static/css/site.css`. Replace code-first summaries and duplicated opaque context with readable hierarchy; keep original source inspection available.
2. Improve labels, snippets, and search projection from verified structured fields without corrupting notation. Keep original-text search behavior available; test ordinary Latin, incipits, services, genre/mode fields, and punctuation-heavy notation. Any new filtering or individual-chant search units require explicit scope review.
3. Run corpus-wide coverage and discrepancy reports, separated by collection and semantic block type. Count unparsed blocks/events, unresolved codes, metadata conflicts, and withheld renderings; do not claim complete interpretation from record counts alone.
4. Run `npm run test:source`, `npm run test:site`, and index-size measurements. Add source round-trip, deterministic-output, schema/provenance, unknown-marker, hierarchy, musical-event, and generated-page regression tests. Keep generated projections compact enough for Hugo and measure large detail pages as well as search payloads.
5. Review the O-antiphon page and representative rhymed offices on desktop/mobile, with keyboard interaction, readable apparatus, font loading, overflow, escaped raw previews, and stable direct links. Update site interpretation/limitations notes to retract the earlier final-pitch claim.

**Checkpoint C — integrated parser acceptance (pause).** Present before/after examples, coverage/warning reports, test results, search sizes, and remaining uncertainties. Acceptance requires a genuinely readable hierarchy, no silent source loss, no unexplained control-marker leakage into the reading view, and no unsupported musical claims. Only then reassess the original Checkpoint 4; publication remains separately gated by Checkpoint 5.

### Revision A implementation status — ready for Checkpoint A review

- Added `site/scripts/parse_chant_structure.py`: an independent, versioned semantic model with cleaned headers, mode/final fields, parent context, folio/calendar metadata, typed logical blocks, literal unknowns, and original byte/line provenance. The existing Hugo display is not switched to this model yet; that integration remains in Revision C.
- Added byte-pinned complete O-antiphon and Adalard source-backed fixtures, synthetic edge-case byte tests, and documented grammar/evidence in `site/scripts/fixtures/CHANT-STRUCTURE.md`.
- `python3 -B scripts/review_chant_structure.py` (from `site/`) produces `site/reports/chant-revision-a/REVIEW.md` and `samples.json`. The review includes all seven O antiphons and a contrasting information/name-block hierarchy. Corpus-wide coverage assertions passed for all **318** offices/occasions; unresolved blocks and delimiters remain explicitly reported, not treated as fully parsed.
- Validation: **39 source tests passed** (including 12 new structural tests); site regression checks passed (10 search queries, Hugo build, six output checks). Search indexes retain the existing approved sizes.
- Musical rendering has not been corrected or endorsed by Revision A. Existing final-pitch/accidental limitations remain for Revision B; this structural model records final D without assigning a display octave or changing note rendering.

### Revision B implementation status — musical review available

The user authorized proceeding to Revision B after reviewing Revision A. Added `site/scripts/parse_chant_music.py`, its pitch-level tests, `site/scripts/review_chant_music.py`, and evidence/limitations notes in `site/scripts/fixtures/CHANT-MUSIC.md`.

- Musical events carry logical-payload positions and original byte spans, including notes reconstructed from documented long-word continuations. Repercussions, syllable/neume boundaries, incises, articulations, clef changes, ornaments, accidentals, apparatus and unresolved symbols are distinct events.
- Pitch-name previews use the documented header final and an explicitly chosen octave 4, rather than a universal `h` anchor. The third-below-final hyphen is supported. Missing finals and qualified extreme pitches are not guessed.
- Accidental scope remains **unresolved**: signs are preserved at their encoded positions, not applied to the preceding pitch. A sign anywhere in a chant withholds previews across its stanzas/variants. Thus the seven O antiphons have inspectable uninflected pitch positions but no asserted complete Volpiano transcription in this model.
- Melodywords, melismas and searchable melody are compared against the main transcription where comparable. Truncation, ambiguity and mismatches are reported without repairing source readings from derivative indexes.
- Generated artifacts: `site/reports/chant-revision-b/REVIEW.md`, `samples.json`, and `preview.html`. The HTML is a separate local, word-aligned font-review sheet using the existing unmodified font, not a Hugo page.
- Corpus inventory: **318** offices/occasions, **6,085** classified chants, **6,227** musical blocks; **3,159** supported pitch previews and **3,068** withheld blocks. These are conservative parser results, not a claim of complete musical interpretation.
- Validation: **55 source tests passed**, including 16 new musical tests with actual O-antiphon and Adalard cases. Existing site checks passed: 10 search queries, Hugo build, six output checks. Search-index sizes remain unchanged and within approved budgets.

### Revision C implementation status — integrated Hugo pages ready for review

The user authorized proceeding to Revision C. The website now uses the A/B interpretation through `site/scripts/project_chant_pages.py`; `build_site_data.py` no longer uses the legacy chant display parser. The old parser is retained as historical implementation/test material, not as the publication path.

- Updated Hugo templates present actual nested occasion/office → service → chant sections, readable source-derived incipits, source metadata and folio notes, separate variants/apparatus, and stable chant fragment links. Information and name indexes remain separate from chants.
- Supported music uses word-aligned pitch previews with disclosed display register and omitted shapes. The O-antiphon previews are explicitly withheld for unresolved accidental scope, replacing the legacy incorrect rendering. The original font is unchanged.
- Original encoded blocks, ancillary indexes, evidence, warnings and raw previews remain in disclosure controls. Main reading text uses explicit unresolved-marker placeholders where needed instead of leaking diagnostic byte codes or silently deleting them. The complete original raw preview remains unchanged.
- Search keeps the original encoded baseline and adds reading text plus documented labels/metadata. Top-level URLs and all **3,757** search units are unchanged. No new filtering or exact melodic-search implementation was added.
- Added per-record/collection coverage and warning summaries plus measured HTML/gzip page sizes: `site/reports/chant-revision-c/REVIEW.md`, `COVERAGE.json`, and `PAGE-SIZES.json`. The O-antiphon page is **44,195 HTML bytes / 6,605 gzip bytes**; the largest chant page is **591,135 HTML bytes / 87,425 gzip bytes**. These are local measurements, not host-compression or latency guarantees.
- Validation: **58 source tests**, **14 search queries**, Hugo build and **10 output checks** passed, including actual HTML nesting, stable anchors, withheld accidentals, supported notation, escaped diagnostic inspection and exact raw-preview preservation. Corpus-wide reading-field checks found no `<0x...>`/`MDBO` leakage. Aggregate search-index gzip is **2,317,702 bytes**, within the **2,359,296-byte** budget; the largest collection remains **1,498,234 bytes**, within its approved budget.
- Updated the site's About page to correct the earlier final-pitch claim and explain the current interpretation and search limits.

**Checkpoint C status: accepted by the user.** The user confirmed that the checkpoint passes after reviewing the integrated site. This records acceptance of the integrated parser and its disclosed limitations; it does not independently assert results for each browser/device or performance check.

**Next decision:** reassess the original Checkpoint 4 against the existing test/coverage reports and any remaining browser/performance evidence. Further accidental interpretation and source/index discrepancy work may be proposed separately; unresolved cases remain explicitly flagged or withheld. No additional implementation or publication is authorized solely by Checkpoint C acceptance. Publication/rights approval and release acceptance at Checkpoint 5 remain separate gates.

### Accidental-reading follow-up — implemented for review

The user separately authorized accidental improvements. `site/scripts/interpret_accidentals.py` now implements a narrow, disclosed B-sign convention using **CHAP-7.V2 §702** (flat/square B, clef-like usage, signs preceding their affected pitches) and **CHAP-8.V2 §§816–817** (sporadic versus signature-like signs and qualified exceptions).

- Eligible cases have a verified untransposed mode/final, a complete single musical block, one observed B register, and no relevant qualification or unresolved clef/notation context. Opening signs are read as signature-like; inline flats with B targets crossing words or articulations remain withheld because their duration affects the result. Cross-stanza/variant state is not guessed.
- Flat and square-B signs affect subsequent B pitches, not the preceding numeric pitch. Volpiano B-flat/natural pairs are matched to register (y/Y, i/I, z/Z), with displayed signs beside affected notes and original sign byte positions retained. Pages explicitly label this interpretation as a **B-sign reading**, not a reconstruction of implicit performance accidentals.
- All seven O-antiphon previews are now enabled. In O Sapientia's *fortiter*, the E4 preceding the source flat remains E4; the later B4 is read as Bb4. Its melisma reads G4–A4–G4 / A4–Bb4–A4 in the chosen display octave.
- The rule applies to **591** accidental-bearing chants and enables **580** previously withheld blocks; other parsing errors still prevent rendering in the remaining applicable cases. **1,520** accidental-bearing chants remain withheld for explicit reasons. Across both collections, there are now **3,739** supported preview blocks and **2,488** withheld blocks.
- Added reproducible pattern/decision reports at `site/reports/accidentals/REVIEW.md`, `INVENTORY.json`, and `O-ANTIPHONS.json`, generated with `python3 -B scripts/review_accidentals.py`. Updated site interpretation notes and current review generators to describe the restricted rule.
- Validation: **69 source tests** passed, including 11 focused accidental tests plus updated O-antiphon regressions; **14 search queries**, Hugo build, and **10 output checks** passed. Search payloads are unchanged; source bytes and the original font remain unchanged.

**Next review:** inspect the rebuilt O-antiphon page's accidental glyphs and disclosed reading, along with the remaining-case inventory. This follow-up does not resolve transposed accidentals or all possible sporadic-sign duration rules, and does not change the separate full-corpus/publication gates.

## Manuscript catalogue revision — first pass ready for review

The user selected the manuscript catalogue as the next record type after the chant work. This separately authorizes the catalogue improvements below; it does not extend scope to `texts-disks/` or publication.

- Corrected the distinction between contents and information sections, including later section indexes ending in `1`. Bibliography, notation and reproduction information now render as fields rather than feast entries.
- Separated shared country/town/institution headings from individual book descriptions, with explicit inheritance and source provenance. Balanced delimiters and paired wrap controls preserve nested quotations and multiline annotations in the reading projection.
- Added conservative book-type and indexed-order readings, reported folio counts and dimensions without invented units, selected occasion expansions, and tagged inventory annotations. Source `(u ...)`, `(s ...)`, brackets and question marks retain distinct confidence labels rather than becoming independently certified facts.
- Recognized the collective Kraków `QK misc mss` head variation, retaining its warning and collective scope. Short inventories without explicit section markers are recognized. The genuine unheaded library-reference block remains uninterpreted as a manuscript.
- Evidence: `site/reports/manuscript-revision/REVIEW.md`, `COVERAGE.json`, and checksum-pinned `SAMPLES.json`, regenerated from `site/` with `python3 -B scripts/review_manuscripts.py`. Handbook authorities are `CHAP-4.V2` §§403–406 and `CHAP-5.V2` §§507–525, supplemented by `HLIST.V2`, `QRG.V2` and `LIT-YEAR.ASC`.
- Coverage: **2,012 structurally parsed records and one unheaded block**, **1,321** later information sections, **12,460** information fields, **36,321** inventory lines and **32,350** parsed inventory annotations. Only **3,214** inventory lines have expanded occasions; **2,389** generic notes and **300** unexpanded book codes remain explicit. These counts are not a claim of complete interpretation.
- Validation: **77 source tests**, **14 search queries**, Hugo build and **11 output checks** passed. All **3,757** searchable top-level units and canonical IDs remain unchanged. Manuscript index gzip is **1,532,187 bytes**; aggregate is **2,351,655 bytes**, leaving **7,641 bytes** within the approved aggregate budget. Further indexed vocabulary requires careful measurement.

### Review pages and remaining limits

- `/records/manuscript-sources/manuscript-sources-mss-abcd-record-0001/` — Bregenz: shared headings and reproduction index.
- `/records/manuscript-sources/manuscript-sources-mss-abcd-record-0002/` — Graz: inherited country, current institution, indexed order and Advent readings.
- `/records/manuscript-sources/manuscript-sources-mss-eclo-record-0122/` — Arundel 130: book/physical fields, questioned note, closing bibliography and notation.
- `/records/manuscript-sources/manuscript-sources-mss-eclo-record-0123/` — Burney 333: fonds and reproduction metadata.
- `/records/manuscript-sources/manuscript-sources-mss-h-z-record-0048/` — collective Kraków description and flagged head variation.

**Next review:** inspect these pages and the report before broadening interpretation. Saint identities, complete provenance/Use-code expansions, indentation trees, and slash-separated feast/shared-folio assignments remain deferred. Exact source bytes, source order, raw previews and record provenance remain authoritative. User acceptance of this manuscript pass, full-corpus acceptance, manual browser/device review and publication/rights approval remain separate gates.

### Manuscript title expansion — 30 October 2026

At the user's request, manuscript page, browse and search-result titles now replace library sigla with source-linked town/institution headings where an unqualified heading and straightforward manuscript citation are available. `A$FM ms 384`, for example, becomes **Sankt Florian, Augustiner-Chorherren Stift — manuscript 384**. The original citation is displayed directly below the title; shelfmark qualifiers and canonical IDs/URLs are unchanged. Readable place/library `$` markers expand to “St” under HLIST.V2, Handlist C; remaining institution wording is not guessed or translated. Missing, qualified, collective and nonstandard cases retain their existing titles.

The user subsequently chose **MS.** rather than “manuscript” for these readable titles (for example, **Sankt Florian, Augustiner-Chorherren Stift — MS. 384**).

The accepted search-index vocabulary is unchanged (aggregate **2,351,655 gzip bytes**); readable labels are result metadata, not a new full-name search guarantee. Added title-unit tests and generated-page/result-label regressions. Full source and site validation passed; source archives and raw previews are unchanged.

### Website presentation and publication permission — 30 October 2026

The project owner confirms receipt of email permission from the Pontifical Institute for Medieval Studies to publish this website. This supersedes earlier statements that publication permission was unconfirmed; it does not establish an unrestricted reuse license or itself authorize deployment. Historical checkpoint reports retain their original context. Final release/hosting approval remains separate.

Updated the homepage, shared footer and About page to acknowledge permission and describe the actual searchable collections rather than a sample-only prototype. Interpretive limitations and source-only scope remain explicit. The shared layout now uses a viewport-height flex column: the footer reaches the bottom on short pages and follows content on long pages, without a fixed overlay.

### Direct name-index connections — 30 October 2026

At the user's request, name-index pages now list connected manuscript catalogue records rather than requiring a search. `site/scripts/manuscript_connections.py` matches exact, case-sensitive index terms outside notes/quotations to leading parsed inventory occasion codes. Dates, bracketed “see” references, substring matches and inferred aliases are excluded. Connections retain source wording, line/byte evidence and direct `#ms-entry-<byte offset>` anchors; each catalogue record appears once with all matched occurrences listed. Collective catalogue records remain collective. No-match pages explain the rule's limits rather than asserting absence.

All **1,426** index pages have the connection section; **627** have exact-code connections. The Adlbt example links **19 catalogue records / 22 inventory occurrences**. A full output check verified all **60,818** rendered inventory links (including repeated title/line links) resolve to existing anchors. Search indexes, original previews, canonical IDs and existing URLs are unchanged. Representative builds only link selected manuscript records. Validation passed: **87 source tests**, **14 search queries**, Hugo build and **16 output checks**, including direct Adlbt links and the explicit no-match case.

### Inherited-place search correction and revised budget — 30 October 2026

The user reported that “Edinburgh” returned only two records. Diagnosis: only the first records' raw spans contained the shared Edinburgh headings; inherited library context was displayed but omitted from search. The parser now adds source-linked country/town/institution context to every record in its scope, preserving original bytes and siglum lookup. “Edinburgh” now returns all **nine** catalogue records (two Advocates/National Library records and seven University Library records); regressions cover the complete set, combined Edinburgh/University terms, inherited Advocates and Graz names, and context boundaries.

The user clarified that the search-index budget is flexible at **8–10 MB**. This supersedes the earlier 1.5 MiB per-collection / 2.25 MiB aggregate limits. The shared `site/data/search-budget.json` sets an **8,000,000-byte aggregate gzip target** and **10,000,000-byte hard cap**, with no stricter per-collection cap; result metadata is measured separately. Historical measurements above retain their original budgets as context.

Compact collection-local numeric search IDs now map through result metadata to unchanged canonical IDs and URLs. Browser deduplication uses canonical IDs so equal numeric IDs across different collections cannot hide results. With inherited context included, aggregate index gzip is **1,330,306 bytes**, versus **2,351,655** before these changes; manuscript index gzip is **762,649 bytes**. Metadata gzip is **260,413 bytes**. This is a storage optimization, not a change in canonical record identity or granularity. Validation: **88 source tests**, **17 standard search queries plus the complete nine-record Edinburgh assertion**, Hugo build and **16 output checks** passed.

### Library-name annotations in readable titles — 30 October 2026

The user identified `TEN ms Adv.18.2.13B` as still needing expansion. The title helper had excluded every heading containing braces, even when these held a source-supplied library-name clarification. Short headings with balanced brace annotations now expand while preserving that wording verbatim: **Edinburgh, The Advocates Libr. {Nat'l Libr. Sc.} — MS. Adv.18.2.13B**. Original citations remain visible. Questioned, malformed and overly long headings still fall back; the rule is shared by page, browse, search-result and connected-manuscript labels. Title tests, full search checks, Hugo build and all 16 output checks passed; index gzip is unchanged.

### Name-index cleanup, see-links and numeric browse order — 30 October 2026

- Corrected two source section headings that had been presented as name entries (`row-1001` and `row-1413`). Their canonical spans and direct pages remain, but browse/search now exclude them. The source's **1,000** initial name rows, **411** obsolete-shortform rows and **13** reproduction/collection codes remain searchable; the latter two groups have explicit labels and explanations. There are now **1,424** searchable reference entries and **3,755** searchable records overall, while all **3,757** original detail URLs remain.
- Added direct index-to-index links for explicit source “see” references. **15 of 18** reference instructions resolve; `Hrmln.&`, alphabetic `J`, and `Marcellinus.&.P` remain unresolved rather than guessed. Duplicate names show all candidates; explicit alternative names and compound-name spellings retain their evidence. Amarinus (`row-0048`) links to the actual `Preiectus.&.Amarinus` entry (`row-0764`), labeled as a compound-name match. No manuscript matches are propagated through these references.
- All browse collections now use numeric-aware title keys, so `1, 2, … 10` and numeric shelfmark components sort naturally. Canonical IDs, title wording and within-record source order are unchanged. Hugo retains locale-aware alphabetic collation. Generated-page checks cover complete collection membership and numeric ordering across pagination boundaries.
- Validation: **99 source tests**, **17 search queries plus the full Edinburgh result-set check**, Hugo build and **20 output checks** passed. Search-index gzip is **1,333,651 bytes**, within the revised budget. Original bytes/previews and existing record URLs are preserved.

### Explicit name expansions and source-calendar index — 30 October 2026

At the user's request, directly supported abbreviation expansions now appear at the top of reference pages: **Adlbt → Adalbertus**. `reference_readings.py` recognizes conservative directly supplied shortened/longer name pairs, retaining spelling and source qualifications. It does not derive expansions from dates or see-references. **120** of the **1,000** current name rows have such readings; others remain literal pending review. Obsolete bracketed-name expansions keep their obsolete status.

Added `/saints/` (source names/abbreviations) and `/saints/calendar/` (**337** date groups), linked from navigation and the full name-index browse page. `K 0423` at the top of Adlbt's record links to the 23 April group, which links back to Adlbt and the other source entries for that date. Duplicate source-name rows are retained, not merged into inferred saint identities; local qualifiers and questioned dates remain visible. Invalid, unknown and movable dates remain unexpanded. Generated `site/data/saints.json` contains only entries available in the selected build. These are two additional browse views, not new search units; existing URLs, raw previews and index gzip sizes are unchanged.

Validation: **103 source tests**, **17 search queries plus complete Edinburgh results**, Hugo build and **21 output checks** passed, including expansion placement, the `K 0423` link and the return link to Adlbt. Alphabetical and calendar HTML are approximately **198 KB** and **348 KB** respectively before host compression.

### GitHub Pages preparation — 30 October 2026

Prepared `.github/workflows/pages.yml` to rebuild from the source disks in Actions. Inputs total about **2.8 MB** and the static output about **100 MB**, so the workflow keeps generated HTML out of Git history. Pushes and pull requests run validation; a manual workflow run on `main` can publish through the `github-pages` environment. Build permissions are read-only; the deployment job has Pages/OIDC permissions. Official actions are commit-pinned and Hugo Extended **0.169.0** is checksum-pinned; Node **26.5.1** and Python **3.13** are specified.

`npm run build:pages` writes a separate ignored `site/public-pages/` artifact with the production base URL **https://dact-chant.github.io/hughes-lmlo/**. Local serving and root-path tests explicitly use localhost. Corrected the search app's site root and two About links for project-prefix hosting. Added canonical URLs, a `.nojekyll` marker, and a publication audit covering internal links/fragments, search metadata destinations, CSS/font assets, localhost URLs and source/build-file exclusions. The audit summary is `site/reports/publication/PAGES-BUILD.json`.

Validation passed: fresh source conversion, **110 source tests**, **17 search queries plus the complete Edinburgh result set**, **23 Hugo-output checks**, and **actionlint 1.7.12**. Full production builds were audited under both a domain root and `/hughes-lmlo/`: **3,807 HTML files**, **3,755 search records**, and **32,220 unique local URLs** checked per build. GitHub runner execution and post-deployment browser checks remain to be done. Nothing has been committed, pushed, configured on GitHub or deployed by this work. Setup and release instructions are in `site/PUBLISHING.md`; final publication remains a deliberate user action.

### Public copy edit — 30 October 2026

At the user's request, rewrote repetitive contrastive phrasing in the homepage, About page, manuscript/name-index notices, saints index, search help and chant captions. Descriptions now state their purpose directly. Source quotations and raw previews are unchanged. Source confidence labels, unresolved cases, octave-display choices, omitted notation shapes and reuse/font information remain documented. Added a prose regression check alongside the existing preservation and display checks. Internal historical reports retain their original wording.

## Key risks and mitigations

| Risk | Mitigation |
|---|---|
| DOS control bytes, WordPerfect-era formatting, line wrapping, or code-page ambiguity | Preserve raw material, test byte-level fixtures, document decoding, and review displays against the source. |
| Irregular ordering, ambiguous references, duplicate-looking shelfmarks, and editorial caveats | Retain source order and parent context; do not merge automatically; show source pointers and limitations. |
| Search normalization strips meaningful chant punctuation or pitches | Keep immutable display text and separate search fields; add exact-symbol tests and special-query handling. |
| A plausible-looking score encodes the wrong final, interval structure, or accidental | Parse documented mode/final metadata and positioned musical events; verify pitch-level fixtures; disclose display-octave choices and withhold unresolved renderings. |
| The DOS utility behavior or file format is under-documented | Try handbook-driven parsing first; use DOSBox/Ghidra only to answer a documented, narrow question. |
| A static index is too large or slow on mobile | Measure the full corpus before finalizing; partition/lazy-load FlexSearch indexes and enforce an approved payload budget. |
| Permission for a new public presentation is unclear | Resolve rights, attribution, and hosting conditions before release; repository upload permission alone is not assumed to settle this. |

## Decisions to make at the first checkpoint

1. Should the first release make manuscript records, chant transcriptions, or both equally prominent?
2. Graphical pitch display is now requested and prototyped; its corrected interpretation and presentation must pass the chant-parser revision checkpoints above.
3. Which static hosting target and index-download budget should the build target?
4. Who will confirm PIMS/author credit and permission for this online presentation?
