"""Exact index-code connections with original inventory evidence."""

import base64
import json
from pathlib import Path
import unittest

import manuscript_connections as links
import parse_manuscript_records as parser


class ManuscriptConnectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        corpus = json.loads((Path(__file__).resolve().parents[1] /
                             "data/phase2/source-corpus.json").read_text())
        cls.parsed = {}
        for source in corpus["manuscriptFiles"]:
            if source["kind"] == "manuscript-data":
                cls.parsed.update(parser.parse_source_file(
                    base64.b64decode(source["rawBytesBase64"]), source["records"]))
        cls.index = links.inventory_index(cls.parsed, set(cls.parsed))

    def test_adalbert_has_19_records_and_22_exact_inventory_occurrences(self):
        result = links.connections("Adlbt Adalbertus (K 0423) [LMLO]", self.index)
        self.assertEqual(["Adlbt"], result["codes"])
        self.assertEqual(19, len(result["records"]))
        self.assertEqual(22, sum(len(record["matches"]) for record in result["records"]))
        for record in result["records"]:
            for match in record["matches"]:
                self.assertTrue(match["text"].startswith("Adlbt "))
                self.assertTrue(match["url"].endswith(f"#ms-entry-{match['source_byte_start']}"))
                self.assertGreater(match["source_byte_end_exclusive"], match["source_byte_start"])

    def test_explicit_bare_short_form_also_connects_full_name_entry(self):
        short = links.connections("Adlbt Adalbertus (K 0423) [LMLO]", self.index)
        full = links.connections("Adalbertus (K 0423) Adlbt [LMLO]", self.index)
        self.assertEqual(short, full)

    def test_notes_quotes_dates_and_see_references_are_not_identity_terms(self):
        result = links.connections('Other [see Adlbt] (K 0423) (s Adlbt) "Adlbt"', self.index)
        self.assertEqual([], result["records"])
        self.assertEqual(["Other"], links.index_tokens("Other (s broken [Adlbt) Adlbt"))

    def test_no_substring_case_folding_or_qualified_code_guessing(self):
        for text in ("adlbt", "AdlbtSuffix", "Adlbt/Other", "Adlbt?", "Adlbt,vm"):
            self.assertEqual([], links.connections(text, self.index)["records"])

    def test_selected_record_scope_prevents_unbuilt_links(self):
        record_id = "manuscript-sources-mss-abcd-record-0146"
        index = links.inventory_index(self.parsed, {record_id})
        result = links.connections("Adlbt Adlbt", index)
        self.assertEqual([record_id], [record["record_id"] for record in result["records"]])
        self.assertEqual(1, len(result["records"][0]["matches"]))
        self.assertEqual({}, links.inventory_index(self.parsed, set()))
