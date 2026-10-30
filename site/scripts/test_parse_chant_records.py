"""Tests for the documentation-led chant display projection."""

from __future__ import annotations

import base64
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parse_chant_records as parser  # noqa: E402


CORPUS_PATH = Path(__file__).resolve().parents[1] / "data" / "phase2" / "source-corpus.json"
HUMBERT_SHA = "c22aa045486a68db48ed09419d7a64f96c1edf0aff2642cd044261a5df15515f"


class ChantRecordProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        corpus = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
        cls.source_file = next(
            item for item in corpus["chantFiles"] if item["source"]["memberSha256"] == HUMBERT_SHA
        )
        cls.raw = base64.b64decode(cls.source_file["rawBytesBase64"], validate=True)
        cls.nodes = cls.source_file["nodes"]
        cls.record_node = next(
            node
            for node in cls.nodes
            if node["id"] == "humberts-antiphonal-ch-d-1-node-00300"
        )
        cls.parsed = parser.parse_chant_record(cls.raw, cls.nodes, cls.record_node["id"])

    def test_o_antiphon_text_and_contextual_headers_are_parsed_literally(self) -> None:
        self.assertEqual("parsed", self.parsed["status"])
        self.assertEqual(7, len(self.parsed["entries"]))
        wisdom = self.parsed["entries"][0]
        self.assertEqual("19", wisdom["genre_code"])
        self.assertEqual('"O"s', wisdom["context_headers"][0]["token"])
        self.assertIn("K 1=Adv.OO", wisdom["context_headers"][0]["raw"])
        self.assertEqual("|g19 =VE.Os.2d", wisdom["header"].strip())
        self.assertIn(
            "o sapienciA que ex ore altissimi prodisti",
            wisdom["text_lines"][0]["text"],
        )
        self.assertTrue(any(line["variant"] == "modern" for line in wisdom["text_lines"]))
        self.assertTrue(any("disponens+que" in line["text"] for line in wisdom["text_lines"]))

    def test_chantwords_and_ancillary_indexes_are_separate_layers(self) -> None:
        wisdom = self.parsed["entries"][0]
        first_line = wisdom["chant_lines"][0]
        self.assertEqual("o", first_line["words"][0]["text"])
        self.assertEqual("13=2", first_line["words"][0]["pitch_code"])
        self.assertEqual("sapiencia", first_line["words"][1]["text"])
        self.assertTrue(wisdom["melodywords"])
        self.assertTrue(wisdom["melismas"])
        self.assertEqual("fortiter", wisdom["melismas"][0]["entries"][0]["word"])
        self.assertEqual(".Os", wisdom["searchable_melodies"][0]["header"])

    def test_volpiano_is_explicitly_normalized_and_source_final_is_not_inferred(self) -> None:
        wisdom = self.parsed["entries"][0]
        first_line = wisdom["chant_lines"][0]
        self.assertTrue(first_line["volpiano"].startswith("1---"))
        self.assertEqual("h", first_line["normalized_final"])
        self.assertEqual("not encoded as an absolute pitch", self.parsed["normalization"]["source_final"])
        self.assertIn("does not recover", self.parsed["notice"])

    def test_unrecognized_pitch_symbols_are_flagged_not_guessed(self) -> None:
        parsed = parser._parse_chantword("ambigua.?", 1)
        self.assertEqual("?", parsed["pitch_code"])
        self.assertEqual(["unsupported pitch symbol '?'"], parsed["pitch_errors"])
        self.assertEqual("", parsed["volpiano"])

    def test_range_valued_pitch_symbols_are_not_assigned_single_notes(self) -> None:
        for symbol in ("%", ">"):
            with self.subTest(symbol=symbol):
                parsed = parser._parse_chantword(f"range.{symbol}", 1)
                self.assertEqual([f"unsupported pitch symbol '{symbol}'"], parsed["pitch_errors"])
                self.assertEqual("", parsed["volpiano"])

    def test_documented_fourth_below_final_symbol_can_be_transposed(self) -> None:
        parsed = parser._parse_chantword("lower.*", 1)
        self.assertEqual("e", parsed["volpiano"])
        self.assertEqual([], parsed["pitch_errors"])

    def test_documented_plica_is_retained_as_a_pitch_annotation(self) -> None:
        parsed = parser._parse_chantword("virga.21,.3", 1)
        self.assertEqual("21,.3", parsed["pitch_code"])
        self.assertEqual(["plica"], parsed["unrendered_ornaments"])
        self.assertTrue(parsed["volpiano"])

    def test_projection_does_not_change_the_canonical_source_bytes(self) -> None:
        digest_before = hashlib.sha256(self.raw).hexdigest()
        parser.parse_chant_record(self.raw, self.nodes, self.record_node["id"])
        self.assertEqual(digest_before, hashlib.sha256(self.raw).hexdigest())
        start = self.record_node["scopeStartByte"]
        self.assertEqual(b"\xaeMDBO\xaf", self.raw[start : start + 6])


if __name__ == "__main__":
    unittest.main()
