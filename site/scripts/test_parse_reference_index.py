"""Reference-index headings and source-defined entry sections."""

import base64
from collections import Counter
import json
from pathlib import Path
import unittest

import parse_reference_index as parser


class ReferenceIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        corpus = json.loads((Path(__file__).resolve().parents[1] /
                             "data/phase2/source-corpus.json").read_text())
        source = next(f for f in corpus["manuscriptFiles"] if f["kind"] == "reference-index")
        cls.parsed = parser.parse_source_file(base64.b64decode(source["rawBytesBase64"]), source["indexEntries"])

    def test_bracketed_headings_are_not_abbreviation_entries(self):
        self.assertEqual("heading", self.parsed[1413]["role"])
        self.assertEqual("Other useful abbreviations", self.parsed[1413]["title"])
        self.assertEqual("heading", self.parsed[1001]["role"])
        self.assertEqual("The following shortforms are no longer used.", self.parsed[1001]["title"])

    def test_actual_abbreviations_with_bracketed_explanations_are_retained(self):
        self.assertEqual("obsolete", self.parsed[1412]["role"])
        self.assertEqual("Zsm — Obsolete shortform", self.parsed[1412]["title"])
        self.assertEqual("names", self.parsed[13]["role"])
        self.assertEqual("Adlbt", self.parsed[13]["title"])
        self.assertEqual("Adalbertus", self.parsed[13]["expanded_name"])
        self.assertEqual("0423", self.parsed[13]["calendar"][0]["date_key"])

    def test_other_codes_are_separate_from_names_and_obsolete_shortforms(self):
        self.assertEqual("reproduction", self.parsed[1414]["role"])
        self.assertEqual("3.AH — Reproduction / collection code", self.parsed[1414]["title"])
        self.assertEqual(Counter(names=1000, obsolete=411, reproduction=13, heading=2),
                         Counter(row["role"] for row in self.parsed.values()))
        self.assertEqual(1426, len(self.parsed))  # canonical rows not dropped/renumbered

    def test_amarinus_see_preiectus_links_actual_compound_entry(self):
        reference, = self.parsed[48]["references"]
        self.assertEqual("Preiectus", reference["text"])
        self.assertEqual("component of compound entry", reference["method"])
        self.assertEqual([764], [target["ordinal"] for target in reference["targets"]])
        self.assertEqual("Preiectus.&.Amarinus", reference["targets"][0]["title"])

    def test_duplicate_names_and_explicit_alternatives_do_not_silently_pick_one(self):
        self.assertEqual(2, len(self.parsed[1]["references"][0]["targets"]))
        self.assertEqual({430, 433}, {target["ordinal"] for target in self.parsed[15]["references"][0]["targets"]})

    def test_explicit_compound_spelling_and_see_outside_brackets(self):
        self.assertEqual([775], [target["ordinal"] for target in self.parsed[315]["references"][0]["targets"]])
        self.assertEqual("Arnulf", self.parsed[92]["references"][0]["text"])
        self.assertEqual(["Hrmln.&"], parser.reference_texts("Baldus (K 1107 see also Hrmln.&)"))

    def test_unresolved_references_are_not_fuzzy_matched(self):
        self.assertEqual([], self.parsed[475]["references"][0]["targets"])
        self.assertEqual([], parser.resolve_reference("Preiect", self.parsed, 48)["targets"])
