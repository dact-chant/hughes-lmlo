"""Pitch/glyph regressions for the restricted, disclosed B-sign convention."""

import unittest

from convert_source_data import chant_events
from parse_chant_structure import parse_structure
from parse_chant_music import interpret_music


def chant(payload, header=b"2d", extra=b""):
    raw = b"|.x\r\n|.x=V\r\n|g19 =VE." + header + b"\r\n\\ " + payload + b" \\()\r\n" + extra
    nodes = chant_events(raw, "test", "humberts-antiphonal")
    structure = parse_structure(raw, nodes, nodes[0]["id"])
    result = interpret_music(raw, structure)["chants"][0]
    return raw, result, result["blocks"][0]


class AccidentalReadingTests(unittest.TestCase):
    def test_sign_before_non_b_notes_applies_to_following_b_not_previous_note(self):
        raw, result, music = chant(b"word.2<.3.454'565")
        self.assertEqual("applied", result["accidentals"]["status"])
        names = [e["pitch"]["name"] for e in music["events"] if "pitch" in e]
        self.assertEqual(["E4", "F4", "G4", "A4", "G4", "A4", "Bb4", "A4"], names)
        self.assertEqual("1---e--f--ghg-hijh", music["rendering"]["volpiano"])
        sign = result["accidentals"]["signs"][0]
        self.assertEqual(b"<", raw[sign["source"]["byte_start"]:sign["source"]["byte_end_exclusive"]])
        b = next(e["pitch"] for e in music["events"] if e.get("pitch", {}).get("letter") == "B")
        self.assertEqual(sign["source"], b["accidental_source"])

    def test_signature_like_sign_and_square_b_cancellation_across_words(self):
        _, result, music = chant(b"< one.6 two.6 \x15 three.6 four.6")
        self.assertEqual("applied", result["accidentals"]["status"])
        self.assertEqual("opening", result["accidentals"]["signs"][0]["placement"])
        self.assertEqual(["Bb4", "Bb4", "B4", "B4"], [e["pitch"]["name"] for e in music["events"] if "pitch" in e])
        self.assertEqual("1---ij---j---Ij---j", music["rendering"]["volpiano"])
        self.assertNotIn("♭", music["rendering"]["volpiano"])

    def test_flat_does_not_apply_retroactively_or_reset_at_syllables_words(self):
        _, _, music = chant(b"one.6 < two.6.6 three.5")
        self.assertEqual("1---j---ij--j---h", music["rendering"]["volpiano"])
        self.assertEqual([0, -1, -1, 0], [e["pitch"]["alteration"] for e in music["events"] if "pitch" in e])

    def test_repercussive_b_repeats_inherit_flat(self):
        _, _, music = chant(b"< word.6==5")
        self.assertEqual(["Bb4", "Bb4", "Bb4", "A4"], [e["pitch"]["name"] for e in music["events"] if "pitch" in e])
        self.assertEqual("1---ijjjh", music["rendering"]["volpiano"])

    def test_low_b_uses_the_matching_font_accidental(self):
        _, _, music = chant(b"< word.-")
        self.assertEqual("1---yb", music["rendering"]["volpiano"])
        self.assertEqual("Bb3", music["words"][0]["events"][0]["pitch"]["name"])

    def test_qualified_or_multi_register_cases_remain_withheld(self):
        for payload, expected in [(b"!< word.6", "qualified_accidental"),
                                  (b"< word.-.6", "absent_or_multiple_b_registers"),
                                  (b"< word.6 ^ next.6", "unresolved_notation_or_clef_context"),
                                  (b"one.5 < two.6 three.6", "inline_scope_crosses_words_or_articulations"),
                                  (b"word.6 < next.5", "sign_without_following_b_before_next_sign")]:
            with self.subTest(payload=payload):
                _, result, music = chant(payload)
                self.assertEqual("withheld", result["accidentals"]["status"])
                self.assertIn(expected, result["accidentals"]["reasons"])
                self.assertEqual("", music["rendering"]["volpiano"])

    def test_transposition_and_explicit_accidental_comment_are_not_guessed(self):
        _, result, _ = chant(b"< word.7", b"6c")
        self.assertIn("transposed_or_unverified_modal_context", result["accidentals"]["reasons"])
        _, result, _ = chant(b"< word.6", extra=b"(! E-flat in manuscript)\r\n")
        self.assertIn("accidental_apparatus_requires_review", result["accidentals"]["reasons"])

    def test_multiple_blocks_do_not_inherit_accidental_state_by_guess(self):
        _, result, _ = chant(b"< word.6", extra=b"\\2 word.6 \\()\r\n")
        self.assertIn("cross_block_or_variant_scope", result["accidentals"]["reasons"])
        self.assertTrue(all(b["rendering"]["status"] == "withheld" for b in result["blocks"]))

    def test_unrelated_later_editorial_reference_does_not_qualify_sign(self):
        _, result, music = chant(b"< word.6 next.5 ! last.1")
        self.assertEqual("applied", result["accidentals"]["status"])
        self.assertEqual("pitch_preview", music["rendering"]["status"])

    def test_each_new_chant_starts_with_fresh_display_state(self):
        _, _, first = chant(b"< word.6")
        _, _, second = chant(b"word.6")
        self.assertEqual("1---ij", first["rendering"]["volpiano"])
        self.assertEqual("1---j", second["rendering"]["volpiano"])

    def test_applicable_accidental_reading_does_not_override_other_parsing_errors(self):
        _, result, music = chant(b"< word.6 bad.,1")
        self.assertEqual("applied", result["accidentals"]["status"])
        self.assertIn("ornament_without_preceding_pitch", music["rendering"]["reasons"])
        self.assertEqual("withheld", music["rendering"]["status"])
        self.assertEqual("", music["rendering"]["volpiano"])


if __name__ == "__main__":
    unittest.main()
