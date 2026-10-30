# Revision A fixture and grammar notes

## Source-backed fixtures

`chant-structure-cases.json` pins the complete Humbert O-antiphon occasion and
the contrasting Adalard office by member, byte interval, and interval SHA-256.
The source is read from the canonical corpus's base64 member bytes; fixture
verification happens **before** decoding or parsing. Regenerate the corpus
using `npm run convert:source` if it is absent. The tests also contain small
synthetic byte fixtures for edge cases; those are not represented as historical
source passages.

The complete O-antiphon interval is 5,104 bytes, lines 1461–1511 inclusive, and
contains all seven chants. It intentionally includes the unresolved byte `0xDD`
(`▌` in the provisional CP437 preview). The Adalard fixture exercises information
and name blocks, multiple services, transposed finals, and long-word syntax.
Neither fixture requires extracting into or altering a source-disk directory.

## Interpretation model (`schema_version: 1`, `revision: A`)

`parse_chant_structure.parse_structure(member_bytes, canonical_nodes, record_id)`
returns an independent review model, not a musical transcription. Canonical IDs,
source order, and parent IDs are unchanged. `context` retains enclosing
file/season context. `units` distinguishes occasion/office, service, chant,
information, proper names, and unresolved items. Child IDs are ordered references,
not a second copy of the data.

Each unit has a hierarchical `source` span and nonoverlapping own `blocks`.
Parent blocks end before the first child: an opening folio note is therefore
owned by the occasion rather than lost or reassigned to its first chant. The
concatenation of **all own block byte spans**, including blanks/formatting, must
exactly partition the complete record. Coverage is asserted at runtime and
round-tripped against fixture hashes in tests.

Every interpreted header field carries its source span, evidence/reference,
and `documented`, `contextual`, or `unresolved` status. Header-provided service
is separate from `inherited_fields.service`; disagreements are warned, not
reconciled by guessing. Inherited folio/calendar metadata links to its defining
ancestor. `O antiphons` and the Magnificat context are contextual labels; `.Os`,
`.Oa`, etc. remain unexpanded codes.

## Rules and evidence

| Construct | Structural interpretation | Local handbook evidence |
|---|---|---|
| `|F_`, `|.`, `|g` | File/season, office/occasion/service, information or item | `CHAP-9.V2` §§900–902 |
| `|g1`, `|g2` before services | Information and names when in office/occasion context and not identified as a chant | `CHAP-9.V2` §900 |
| `MDBO`, `MDNM`, etc. between bytes AE/AF | Recognized typography removed from reading headers, retained as positioned formatting events | `CHAP-2.V2` §208 |
| `0x10` + line ending + `0x11` (with surrounding indentation) | Join documented wrap pairs in the logical reading only; isolated controls remain literal | `QRG.V2`: wrap arrows |
| `(K ...)`, `.f`, `(f...)` | Calendar code, ferial qualifier, folio/location note | `QRG.V2`: K, F |
| `=VE.Os.2d` | Vespers; special canticle antiphon; literal `.Os`; mode 2; final D | `HLIST.V2`: services/genres; `CHAP-8.V2` §§804–805 |
| Uppercase final letter of modal suffix | Extended range, not a different final pitch name | `CHAP-8.V2` §804 |
| Modal suffix `v` or `t` | Conventional tone code, **not** a final pitch name | `CHAP-8.V2` §804 |
| `/ ... /(...)` | Logical text block, independent of physical line breaks | `CHAP-9.V2` §901 |
| Closing tag `v ...` | Variant, not replacement of main text; tag retained | `CHAP-8.V2` §827 |
| Other closing tags | Retained and flagged, not automatically labeled variants | Conservative recovery rule |
| `\`, `\.`, `\#`, ``\` `` blocks | Chantword, melodyword, melisma, searchable-melody payloads, with their distinct closing delimiters | `CHAP-8.V2` §§828–833 |
| `/2` or `\2` | Numbered stanza, not a pitch or a new chant | `QRG.V2`: 1–9 |
| `#(#...)\` | Long-word continuation recorded in place, not yet musically reconstructed | `CHAP-8.V2` §826 |
| `(...)\` inside musical block | Inline apparatus boundary, not a phrase split | `CHAP-8.V2` §827 |
| Terminal uppercase text letter, `+que` | Encoded line-end/enclitic annotations; readable spelling removes coding, encoded spelling retained | `CHAP-8.V2` §§813, 823–824 |

`encoded` is a logical transcription after recognized typography/wrap cleanup,
**not** a claim to preserve the original string byte-for-byte. Exact bytes are
always obtained through the original `source` spans. Reading strings do not
modernize `sapiencia`, `iesse`, `gencium`, etc., or invent punctuation. Initial
capital letters remain annotated but are not automatically asserted to be
repetenda. Short labels are six-word source excerpts, not authority-controlled
chant titles.

Unknown formatting, unrecognized blocks, unknown markers, incomplete delimiters,
and service conflicts have explicit warnings. Their byte spans remain covered;
coverage does not mean that all their semantics are understood. Apparatus at
block level remains literal unless its wording supports a narrow extraction,
such as `suaviter 4-syll. plus que`; the prefix `68!` is not expanded speculatively.

## Review commands and boundaries

```sh
cd site
python3 -B scripts/review_chant_structure.py
npm run test:source
```

Review `site/reports/chant-revision-a/REVIEW.md` and `samples.json` before
accepting Checkpoint A. This deliberately does not switch the Hugo templates or
search indexes to a new schema. Existing musical display is not endorsed by
the structural tests. Revision B handles musical grammar/accidentals; Revision C
integrates the accepted interpretation into the website.
