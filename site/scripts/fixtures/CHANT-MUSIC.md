# Revision B musical grammar and review

The musical layer is `parse_chant_music.interpret_music(member_bytes, structure)`.
It consumes Revision A's versioned model and returns a separate Revision B model.
Neither the source bytes nor the structural model is modified. Hugo integration
is still deferred to Revision C.

## Evidence and decisions

The authority for the source syntax is `source-disks/LMLO2/BOOK/CHAP-2-8.ZIP!CHAP-8.V2`:

| Feature | Interpretation | Section |
|---|---|---|
| `0`–`9` | Diatonic steps relative to the final; `1` = final, `0` = one step below | 809 |
| `-`, `*` | Third and fourth below the final, respectively | 809; `QRG.V2` hyphen/asterisk entries |
| `%`, `>` | Extreme pitches with possible further qualification; record nominal interval but do not assert a single realized note | 809 |
| `=` | Repeat preceding pitch; it is not a new pitch numeral | 818 |
| `.` | Syllable boundary within the chantword | 813 |
| `'`, `''` | Neume boundary, incise (not identical musical events) | 821–822 |
| `;`, `:`, `$` | Articulation, repetenda cue, melodic-sequence cue | 824–825 |
| `,`, `≈` | Plica or quilisma annotation on preceding encoded pitch; not extra inferred notes | 819 |
| `^` | Clef change, already accounted for by the source pitch encoding; not a new transposition | 817 |
| `<`, byte `0x15` | Flat / square-b sign at the encoded location; identity/scope is not resolved by flattening or sharpening the previous note | 816–817 |
| `#(#...)\` | Reassemble the long-word continuation, retaining each character's original byte position | 826 |
| `(...)\` | Inline apparatus with indexing resume; not a new phrase or word | 827 |

The Volpiano pitch alphabet was checked against Fabian Weber's **Volpiano Basic
6.01 character chart**, available through https://www.fawe.de/volpiano. With
non-transposing treble clef `1`, `c` is C4, `d` is D4, `h` is A4 and `j` is B4.
The supported range here is F3 (`8`) through D6 (`s`). Hyphen conventions follow
the Cantus *Volpiano Protocols*: one between neumes, two between syllables,
three between words. The original font is not changed or converted.

The preview chooses **octave 4 for the header's final pitch name**. This is an
explicit register convention for modern display, not source evidence for octave,
tuning, opening clef, or historical performance. A transposed final is taken
from the header rather than a universal arbitrary anchor. A missing final is
not inferred from a conventional responsory-tone code.

## Accidentals: restricted B-sign reading (post-Checkpoint C improvement)

The initial Revision B withheld every accidental-bearing chant. The follow-up
uses `CHAP-7.V2` §702 in addition to `CHAP-8.V2` §§816–817: ordinary flat and
square-B signs apply to B, may precede the affected note by several pitches, and
can serve as clef-like signs. `interpret_accidentals.py` implements a disclosed
forward B-sign convention only for complete single-block chants in verified
untransposed modes with one observed B register and no relevant qualification.
Opening signs are treated as signature-like; inline flats whose later B targets
cross words or articulations are left unresolved because their duration matters.
Flat state is cancelled by an explicit square B, not an automatic word reset.
Both original sign positions and links from affected B notes are retained.

All seven O-antiphon previews are now enabled under that labeled convention:
each has one B4 following the flat. Their common opening `o.13=2` is
D4–F4–F4–E4 in the chosen display octave. For *fortiter*, the sign after the
encoded E4 does not flatten that E; the later B4 is read as Bb4. Volpiano uses
the author's B-flat/natural pairs y/Y (B3), i/I (B4), z/Z (B5), placed beside
affected notes, never a generic Unicode flat inside the font string.

Transposed/uncertain modes, multiple B registers, qualified signs, accidental
apparatus, clef/unknown context, incomplete blocks, and cross-stanza/variant
scope remain withheld. The Adalard `.6c` case still correctly supplies final C
without guessing its accidental context. No implied performance accidentals are
reconstructed, and applicability of the B-sign reading does not override other
musical parsing errors.

Supported previews are pitch-name aids, not full engravings. Plica/quilisma,
source clef, articulation and incise **shapes** are not reconstructed. Their
events are retained; an incise contributes a neume break in the simplified
preview, not an invented phrase barline. Unknown musical tokens, malformed
syllables, missing finals, qualified extremes, out-of-font-range notes, and
incomplete source blocks suppress rendering with explicit reasons.

## Source positioning and ancillary checks

Every event has offsets into the normalized logical payload and a link back to
original member bytes. Diagnostic text such as `<0x15>` maps back to its single
original byte. Recognized formatting and paired wrap controls are omitted from
the character map using Revision A's recorded spans. A failed mapping blocks a
preview; offsets are never guessed from a cleaned string's character length.

Melodywords are checked against the main chantwords by pitch-symbol sequence
and syllable count when counts align. Truncation or unsupported derivative syntax
is reported separately. Melisma references require an unambiguous matching word
and valid syllable number, and reported pitch-symbol counts are compared.
The source's derivative counts ignore repercussive `=` signs, while musical
previews expand their repeated notes. Searchable melody is checked against the
main pitch sequence with adjacent repeated pitches reduced. Comparisons do not
repair, replace, or synthesize the main transcription from ancillary indexes.

## Review

```sh
cd site
python3 -B scripts/review_chant_music.py
python3 -B scripts/review_accidentals.py
npm run test:source
```

Artifacts are `site/reports/chant-revision-b/REVIEW.md`, `samples.json`, and
`preview.html`. They include all seven O antiphons, a source example with a
supported preview, and a transposed-mode example. The HTML uses the existing
unmodified font and is a local review sheet, **not a changed Hugo page**.
The integrated Hugo pages now use this layer. Focused sign-pattern inventories,
source-position evidence, results and remaining limits are in
`site/reports/accidentals/REVIEW.md`, `INVENTORY.json`, and `O-ANTIPHONS.json`.
Manual font/accidental appearance review is still recommended for this follow-up.
