"""Revision A acceptance: semantic roles, evidence, byte coverage and logical blocks."""

import base64
import hashlib
import json
import unittest
from pathlib import Path

import parse_chant_structure as parser
from convert_source_data import chant_events

ROOT = Path(__file__).resolve().parents[1]


class ChantStructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = json.loads((ROOT / "data/phase2/source-corpus.json").read_text())
        cls.cases = json.loads((ROOT / "scripts/fixtures/chant-structure-cases.json").read_text())["cases"]

    def load_case(self, index):
        case = self.cases[index]
        source = next(f for f in self.corpus["chantFiles"] if f["source"]["member"] == case["member"])
        raw = base64.b64decode(source["rawBytesBase64"], validate=True)
        chunk = raw[case["byte_start"]:case["byte_end_exclusive"]]
        self.assertEqual(case["span_sha256"], hashlib.sha256(chunk).hexdigest())
        if "member_sha256" in case:
            self.assertEqual(case["member_sha256"], hashlib.sha256(raw).hexdigest())
        model = parser.parse_structure(raw, source["nodes"], case["record_id"])
        return case, raw, model

    def test_complete_o_antiphon_hierarchy_and_headers(self):
        case, raw, model = self.load_case(0)
        self.assertEqual(1, model["schema_version"])
        chants = [unit for unit in model["units"] if unit["role"] == "chant"]
        self.assertEqual(case["expected_chant_codes"], [unit["code"] for unit in chants])
        self.assertEqual("O antiphons", model["units"][0]["label"])
        service = model["units"][1]
        self.assertEqual("Vespers", service["label"])
        self.assertEqual([unit["id"] for unit in chants], service["children"])
        for chant, prefix in zip(chants, case["expected_chant_prefixes"]):
            self.assertTrue(chant["label"].startswith(prefix))
            self.assertEqual(service["id"], chant["parent_id"])
            self.assertEqual(service["id"], chant["inherited_fields"]["service"]["from_id"])
            self.assertEqual(2, chant["fields"]["mode"]["value"])
            self.assertEqual("D", chant["fields"]["final"]["value"])
            self.assertEqual("documented", chant["fields"]["final"]["status"])
            self.assertEqual("contextual", chant["fields"]["canticle_context"]["status"])
            self.assertEqual("unresolved", chant["fields"]["unexpanded_suffix"]["status"])

    def test_occasion_folio_qualifiers_and_inheritance_are_not_lost(self):
        _, _, model = self.load_case(0)
        occasion = model["units"][0]
        fields = {f["type"]: f for f in occasion["metadata"]}
        self.assertEqual("235v", fields["folio"]["value"])
        self.assertEqual("before Psalm intonation", fields["folio"]["location_note"])
        self.assertEqual("ferial", fields["qualifier"]["value"])
        self.assertEqual("1=Adv.OO", fields["calendar_code"]["value"])
        for unit in model["units"][1:]:
            self.assertEqual(occasion["id"], unit["inherited_metadata"][0]["from_id"])
        note = occasion["notes"][0]
        self.assertIn("unresolved_source_marker", note["warnings"])
        self.assertIn("▌", note["encoded"])

    def test_main_text_variants_and_explicit_syllabification_are_separate(self):
        _, _, model = self.load_case(0)
        wisdom = model["units"][2]
        main, variant = wisdom["text"]
        self.assertEqual("text", main["role"])
        self.assertIn("sapienciA", main["encoded"])
        self.assertIn("sapiencia", main["reading"])
        self.assertNotIn("+", main["reading"])
        self.assertTrue(any(a["type"] == "enclitic" for a in main["annotations"]))
        self.assertEqual("variant", variant["role"])
        self.assertEqual("v modern", variant["closing_tag"])
        self.assertEqual("disponensque", variant["reading"])
        note = wisdom["notes"][0]["syllabification"]
        self.assertEqual("suaviter", note["word"])
        self.assertEqual(4, note["reported_syllables"])
        self.assertEqual("que", note["additional_enclitic"])

    def test_information_and_name_indexes_are_not_chants(self):
        case, _, model = self.load_case(1)
        self.assertEqual(case["expected_opening_roles"], [u["role"] for u in model["units"][:5]])
        self.assertEqual("1", model["units"][1]["code"])
        self.assertEqual("2", model["units"][2]["code"])
        self.assertNotIn("text", model["units"][2])

    def test_coverage_partitions_exact_source_bytes_and_is_deterministic(self):
        for index in range(len(self.cases)):
            case, raw, model = self.load_case(index)
            blocks = [block for unit in model["units"] for block in unit["blocks"]]
            cursor = case["byte_start"]
            reconstructed = []
            for block in blocks:
                source = block["source"]
                self.assertEqual(cursor, source["byte_start"])
                self.assertGreater(source["byte_end_exclusive"], cursor)
                reconstructed.append(raw[cursor:source["byte_end_exclusive"]])
                cursor = source["byte_end_exclusive"]
            self.assertEqual(case["byte_end_exclusive"], cursor)
            self.assertEqual(case["span_sha256"], hashlib.sha256(b"".join(reconstructed)).hexdigest())
            self.assertEqual(model, self.load_case(index)[2])

    def test_clean_headers_but_original_formatting_has_byte_provenance(self):
        _, raw, model = self.load_case(0)
        for unit in model["units"]:
            self.assertNotIn("<0x", unit["header"])
            self.assertNotIn("MDBO", unit["header"])
        formatting = model["units"][0]["blocks"][0]["formatting"][0]
        self.assertEqual(b"\xaeMDBO\xaf", raw[formatting["byte_start"]:formatting["byte_end_exclusive"]])
        clean, events = parser.clean_bytes(b"\xaeMYSTERY\xaf title", 100, 10)
        self.assertIn("MYSTERY", clean)
        self.assertEqual("unknown_formatting", events[0]["kind"])

    def test_wrapped_stanzas_comments_and_continuations_are_logical_blocks(self):
        raw = (b"/2 gloria\r\n sanctoruM\r\n /()\r\n"
               b"\\2 word.1#(#.2;)\\ (!1 comment)\\\r\n next.3 \\(v ms 2)\r\n")
        blocks = parser.logical_blocks(raw, 300, 20)
        self.assertEqual(2, len(blocks))
        self.assertEqual("gloria sanctorum", blocks[0]["reading"])
        self.assertEqual(2, blocks[0]["stanza"])
        self.assertTrue(blocks[0]["complete"])
        self.assertEqual(23, blocks[0]["source"]["line_end_exclusive"])
        self.assertEqual("variant", blocks[1]["role"])
        self.assertEqual(".2;", blocks[1]["continuations"][0]["continuation"])
        self.assertEqual("!1 comment", blocks[1]["inline_apparatus"][0]["content"])

    def test_incomplete_and_unknown_blocks_are_not_dropped_or_invented(self):
        raw = b"/ text without closing\r\n|g29 =VE.2d\r\nunknown data\r\n"
        blocks = parser.logical_blocks(raw, 0, 1)
        self.assertIn("unterminated_delimited_block", blocks[0]["warnings"])
        self.assertEqual("uninterpreted", blocks[-1]["kind"])
        tagged = parser.logical_blocks(b"/ word /(eq Ms)\r\n", 0, 1)[0]
        self.assertNotEqual("variant", tagged["role"])
        self.assertIn("uninterpreted_closing_tag", tagged["warnings"])

    def test_paired_wrap_controls_join_only_the_reading_projection(self):
        raw = b"/ gloria \x10\r\n\t\x11 sanctoruM /()\r\n"
        block = parser.logical_blocks(raw, 0, 1)[0]
        self.assertEqual("gloria sanctorum", block["reading"])
        self.assertEqual(["0x10", "0x11"], [event["code"] for event in block["formatting"]])
        for event in block["formatting"]:
            self.assertEqual(bytes([int(event["code"], 16)]), raw[event["byte_start"]:event["byte_end_exclusive"]])
        self.assertIn("<0x10>", parser.logical_blocks(b"/ gloria \x10 /()", 0, 1)[0]["encoded"])

    def test_modes_tones_and_missing_finals_are_not_conflated(self):
        source = parser.span(0, 20, 1, 1)
        self.assertEqual("C", parser.header_fields("|g71 =MA6.6c", source)["final"]["value"])
        self.assertTrue(parser.header_fields("|g71 =MA6.2D", source)["extended_range"]["value"])
        self.assertNotIn("final", parser.header_fields("|g23 =MV1.2v", source))
        self.assertNotIn("final", parser.header_fields("|g19 =VE", source))

    def test_single_digit_item_under_service_is_not_an_information_block(self):
        raw = b"|.sample\r\n|.sample=V\r\n|g1 =VA1.1d\r\n/ word /()\r\n"
        nodes = chant_events(raw, "test", "humberts-antiphonal")
        model = parser.parse_structure(raw, nodes, nodes[0]["id"])
        self.assertEqual("chant", model["units"][-1]["role"])

    def test_conflicting_headers_do_not_silently_override_parent_context(self):
        raw = b"|.sample\r\n|.other=V\r\n|g19 =LE.2d\r\n/ word /()\r\n"
        nodes = chant_events(raw, "test", "humberts-antiphonal")
        model = parser.parse_structure(raw, nodes, nodes[0]["id"])
        self.assertIn("service_parent_token_mismatch", model["units"][1]["warnings"])
        chant = model["units"][-1]
        self.assertEqual("L", chant["fields"]["service"]["value"])
        self.assertEqual("V", chant["inherited_fields"]["service"]["value"])
        self.assertIn("header_service_conflicts_with_parent", chant["warnings"])


if __name__ == "__main__":
    unittest.main()
