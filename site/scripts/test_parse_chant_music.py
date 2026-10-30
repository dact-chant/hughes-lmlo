"""Revision B pitch-level acceptance, not just visual-string smoke tests."""

import base64
import hashlib
import json
import unittest
from pathlib import Path

from convert_source_data import chant_events
from parse_chant_structure import parse_structure, logical_blocks
from parse_chant_music import interpret_music, parse_music_block, pitch

SITE = Path(__file__).resolve().parents[1]


def block(payload, final="D"):
    raw = b"\\ " + payload + b" \\()\r\n"
    parsed = logical_blocks(raw, 0, 1)[0]
    return raw, parse_music_block(raw, parsed, final)


class ChantMusicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        corpus = json.loads((SITE / "data/phase2/source-corpus.json").read_text())
        cls.file = next(f for f in corpus["chantFiles"] if f["source"]["member"] == "CH-D-1.40")
        cls.raw = base64.b64decode(cls.file["rawBytesBase64"])
        cls.structure = parse_structure(cls.raw, cls.file["nodes"], "humberts-antiphonal-ch-d-1-node-00300")
        cls.model = interpret_music(cls.raw, cls.structure)
        source = next(f for f in corpus["chantFiles"] if f["source"]["member"] == "CH-RO-A.V41")
        cls.adalard_raw = base64.b64decode(source["rawBytesBase64"])
        cls.adalard = interpret_music(cls.adalard_raw, parse_structure(
            cls.adalard_raw, source["nodes"], "rhymed-offices-ch-ro-a-node-00002"))

    def test_documented_below_final_alphabet_and_display_octave(self):
        _, result = block(b"word.-.*.0.1.2.3")
        notes = [e for e in result["events"] if e["kind"] == "pitch"]
        self.assertEqual(["B3", "A3", "C4", "D4", "E4", "F4"], [e["pitch"]["name"] for e in notes])
        self.assertEqual("1---b--a--c--d--e--f", result["rendering"]["volpiano"])
        self.assertIn("not a source octave", result["rendering"]["octave_policy"])

    def test_repercussions_are_repeated_pitches_not_a_flattened_index(self):
        _, result = block(b"o.13=2")
        self.assertEqual(["D4", "F4", "F4", "E4"], [e["pitch"]["name"] for e in result["events"] if "pitch" in e])
        self.assertEqual("1---dffe", result["rendering"]["volpiano"])
        self.assertEqual("repercussion", result["events"][2]["kind"])
        _, invalid = block(b"bad.=1")
        self.assertEqual("withheld", invalid["rendering"]["status"])

    def test_all_seven_o_antiphons_use_disclosed_b_sign_reading(self):
        self.assertEqual(7, len(self.model["chants"]))
        for chant in self.model["chants"]:
            self.assertEqual("D", chant["source_final"]["value"])
            music = chant["blocks"][0]
            self.assertEqual("o", music["words"][0]["text"])
            self.assertEqual(["D4", "F4", "F4", "E4"], [e["pitch"]["name"] for e in music["words"][0]["events"]])
            self.assertEqual("pitch_preview", music["rendering"]["status"])
            self.assertEqual("applied", chant["accidentals"]["status"])
            self.assertIn("ij", music["rendering"]["volpiano"])
            self.assertIn("B-sign reading", music["rendering"]["accidental_reading"])
            bs = [e["pitch"] for e in music["events"] if e.get("pitch", {}).get("letter") == "B"]
            self.assertEqual(["Bb4"], [p["name"] for p in bs])
            self.assertTrue(all(p["alteration"] == -1 for p in bs))

    def test_accidentals_do_not_flatten_the_preceding_note(self):
        raw, result = block(b"fortiter.2<.3.454'565")
        accidental = next(e for e in result["events"] if e["kind"] == "accidental")
        self.assertEqual("flat", accidental["identity"])
        self.assertEqual(b"<", raw[accidental["source"]["byte_start"]:accidental["source"]["byte_end_exclusive"]])
        self.assertEqual("E4", result["words"][0]["events"][0]["pitch"]["name"])
        self.assertEqual("", result["rendering"]["volpiano"])
        _, square = block(b"\x15 word.1")
        self.assertEqual("square_b", square["events"][0]["identity"])

    def test_original_byte_positions_survive_continuation_reassembly(self):
        raw, result = block(b"word.1.23'#(#45.6;)\\ (!1 note)\\ next.1")
        self.assertEqual(["word", "next"], [w["text"] for w in result["words"]])
        self.assertEqual(3, len(result["words"][0]["syllables"]))
        self.assertTrue(any(e["kind"] == "long_word_continuation" for e in result["events"]))
        self.assertTrue(any(e["kind"] == "apparatus" for e in result["events"]))
        for e in result["events"]:
            if e["kind"] in ("pitch", "repercussion"):
                self.assertEqual(e["encoded"].encode("ascii"), raw[e["source"]["byte_start"]:e["source"]["byte_end_exclusive"]])
        self.assertEqual("pitch_preview", result["rendering"]["status"])

    def test_neumes_syllables_ornaments_and_incises_remain_separate_events(self):
        _, result = block("word.12'3,''4≈.5^6; : Next.1".encode("cp437"))
        kinds = [e["kind"] for e in result["events"]]
        for kind in ("neume_boundary", "incise", "plica", "quilisma", "syllable_boundary", "clef_change", "articulation", "repetenda_start"):
            self.assertIn(kind, kinds)
        self.assertEqual(2, len(result["words"]))
        self.assertEqual(2, len(result["words"][0]["syllables"]))

    def test_transposed_final_and_missing_final_are_distinguished(self):
        _, result = block(b"word.1.2.3.4.5.6", "C")
        self.assertEqual(["C4", "D4", "E4", "F4", "G4", "A4"], [e["pitch"]["name"] for e in result["events"] if "pitch" in e])
        self.assertEqual("1---c--d--e--f--g--h", result["rendering"]["volpiano"])
        _, missing = block(b"word.1.2", None)
        self.assertIn("missing_verified_final", missing["rendering"]["reasons"])
        self.assertEqual("", missing["rendering"]["volpiano"])

    def test_actual_adalard_transposed_chant_uses_final_c_with_original_accidental(self):
        chant = next(c for c in self.adalard["chants"] if c["id"].endswith("node-00014"))
        self.assertEqual("C", chant["source_final"]["value"])
        music = chant["blocks"][0]
        self.assertEqual("sic", music["words"][0]["text"])
        self.assertEqual(["C4", "D4", "E4", "C4"], [e["pitch"]["name"] for e in music["words"][0]["events"]])
        self.assertEqual("withheld", music["rendering"]["status"])
        for e in music["events"]:
            if e["kind"] == "accidental":
                self.assertEqual(b"<", self.adalard_raw[e["source"]["byte_start"]:e["source"]["byte_end_exclusive"]])

    def test_actual_adalard_long_chantword_is_reassembled_without_phantom_words(self):
        chant = next(c for c in self.adalard["chants"] if c["label"].startswith("regali stirpe"))
        music = chant["blocks"][0]
        word = next(w for w in music["words"] if w["text"] == "nobilitatuS")
        self.assertEqual(5, len(word["syllables"]))
        self.assertEqual("5", word["syllables"][-1][0]["encoded"])
        self.assertTrue(any(e["kind"] == "long_word_continuation" for e in music["events"]))

    def test_range_symbols_unknowns_and_empty_syllables_block_preview(self):
        for code in (b"word.%", b"word.>", b"word.1?", b"word.1..2"):
            with self.subTest(code=code):
                _, result = block(code)
                self.assertEqual("withheld", result["rendering"]["status"])
                self.assertEqual("", result["rendering"]["volpiano"])

    def test_ancillary_indexes_are_checked_not_used_to_repair_main_source(self):
        wisdom, adonai, radix = self.model["chants"][:3]
        melisma = next(c for c in wisdom["ancillary_checks"] if c["type"] == "melisma")
        self.assertEqual(("fortiter", 3, 6, "match"), (melisma["word"], melisma["syllable"], melisma["reported_pitch_count"], melisma["status"]))
        truncated = next(c for c in adonai["ancillary_checks"] if c.get("word") == "apparuisti" and c["type"] == "melodyword")
        self.assertEqual("truncated_or_unparsed", truncated["status"])
        self.assertTrue(any(c["type"] == "melisma" and c["word"] == "suum" and c["status"] == "match" for c in radix["ancillary_checks"]))
        self.assertTrue(any(c["type"] == "searchable_melody" for c in wisdom["ancillary_checks"]))

    def test_accidental_in_one_stanza_blocks_other_stanza_previews(self):
        raw = b"|.x\r\n|.x=V\r\n|g19 =VE.2d\r\n\\1 < word.1 \\()\r\n\\2 word.2 \\()\r\n"
        nodes = chant_events(raw, "test", "humberts-antiphonal")
        result = interpret_music(raw, parse_structure(raw, nodes, nodes[0]["id"]))
        for music in result["chants"][0]["blocks"]:
            self.assertEqual("withheld", music["rendering"]["status"])
            self.assertEqual("", music["rendering"]["volpiano"])

    def test_mismatched_indexes_do_not_repair_the_main_transcription(self):
        raw = (b"|.x\r\n|.x=V\r\n|g19 =VE.2d\r\n"
               b"\\ word.123456 \\()\r\n"
               b"\\. .123457 .()\r\n"
               b"\\# #123456 #word,1.7 #()\r\n"
               b"\\` .2d 1 23457 `()\r\n")
        nodes = chant_events(raw, "test", "humberts-antiphonal")
        result = interpret_music(raw, parse_structure(raw, nodes, nodes[0]["id"]))
        chant = result["chants"][0]
        self.assertEqual(["mismatch"] * 3, [c["status"] for c in chant["ancillary_checks"]])
        self.assertEqual("1---defghj", chant["blocks"][0]["rendering"]["volpiano"])

    def test_model_and_source_are_unchanged_and_output_is_deterministic(self):
        before = json.dumps(self.structure, sort_keys=True)
        digest = hashlib.sha256(self.raw).hexdigest()
        self.assertEqual(self.model, interpret_music(self.raw, self.structure))
        self.assertEqual(before, json.dumps(self.structure, sort_keys=True))
        self.assertEqual(digest, hashlib.sha256(self.raw).hexdigest())

    def test_diagnostic_control_expansion_keeps_exact_one_byte_position(self):
        raw, result = block(b"word.1\x15.2")
        accidental = next(e for e in result["events"] if e["kind"] == "accidental")
        self.assertEqual("square_b", accidental["identity"])
        source = accidental["source"]
        self.assertEqual(b"\x15", raw[source["byte_start"]:source["byte_end_exclusive"]])

    def test_display_octaves_change_register_without_changing_letter_names(self):
        self.assertEqual("D4", pitch(0, "D")["name"])
        self.assertEqual("D5", pitch(0, "D", octave=5)["name"])
        self.assertEqual("d", pitch(0, "D")["volpiano"])
        self.assertEqual("l", pitch(0, "D", octave=5)["volpiano"])


if __name__ == "__main__":
    unittest.main()
