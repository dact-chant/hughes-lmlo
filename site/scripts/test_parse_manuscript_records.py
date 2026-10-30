"""Tests for the documentation-led manuscript display/search projection."""

from __future__ import annotations

import base64
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parse_manuscript_records as parser  # noqa: E402
from interpret_manuscript_fields import enclosed, inventory_details  # noqa: E402


CORPUS_PATH = Path(__file__).resolve().parents[1] / "data" / "phase2" / "source-corpus.json"


class ManuscriptRecordProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        corpus = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
        cls.source_file = next(
            item
            for item in corpus["manuscriptFiles"]
            if item["source"]["member"] == "MSS-ECLO.34S"
        )
        raw = base64.b64decode(cls.source_file["rawBytesBase64"], validate=True)
        cls.parsed = parser.parse_source_file(raw, cls.source_file["records"])
        cls.arundel = cls.parsed["manuscript-sources-mss-eclo-record-0122"]

    def test_arundel_identity_and_documented_metadata_are_projected(self) -> None:
        identity = self.arundel["identity"]
        self.assertEqual("ELB", identity["location_library_siglum"])
        self.assertEqual("Arundel", identity["location_fonds"])
        self.assertEqual("Arundel.130", identity["readable_call_number"])
        self.assertEqual(".130", identity["indexed_call_number"])

        fields = self.arundel["general_information"]
        book = next(item for item in fields if item["label"] == "Liturgical book type")
        self.assertEqual("Ordinal, Breviary", book["value"])
        self.assertIn("2.Ordinal", book["index_terms"])
        physical = next(item for item in fields if item["label"] == "Physical description")
        self.assertEqual("118ff., 200x298", physical["value"])
        date = next(item for item in fields if item["label"] == "Unverified information")
        self.assertEqual("15c", date["value"])
        self.assertIn("fifteenth century", date["search_terms"])

    def test_documented_sections_entries_and_questioned_reading_are_preserved(self) -> None:
        sections = {item["marker"]: item for item in self.arundel["sections"]}
        self.assertEqual("Temporale", sections["23"]["section_type"])
        self.assertEqual("Sanctorale", sections["38"]["section_type"])
        self.assertEqual("Common of Saints", sections["40"]["section_type"])
        self.assertEqual("General information", sections["51"]["section_type"])

        dedication = next(
            entry
            for section in self.arundel["sections"]
            for entry in section["entries"]
            if entry["marker"] == "D!"
        )
        self.assertIn(".o", dedication["text"])
        self.assertTrue(dedication["questioned_note"])
        self.assertEqual("42v", dedication["folio_reference"])
        self.assertIn("within octave", dedication["search_terms"])

    def test_documented_wrap_controls_join_in_projection_but_remain_in_raw_source(self) -> None:
        secondary = next(
            item
            for item in self.arundel["general_information"]
            if item["label"] == "Secondary-source information"
        )
        self.assertIn("Comitis Northumbriae", secondary["value"])
        self.assertNotIn("<0x10>", secondary["value"])
        self.assertEqual([5648, 5649, 5650], secondary["source_lines"])
        self.assertIn("secondary source", self.arundel["search_text"])

    def test_unheaded_exception_is_not_given_a_manuscript_interpretation(self) -> None:
        corpus = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
        source_file = next(
            item
            for item in corpus["manuscriptFiles"]
            if item["source"]["member"] == "MSS-P.34S"
        )
        unheaded = next(
            record
            for record in source_file["records"]
            if record["standardRecordHeadCount"] == 0
        )
        raw = base64.b64decode(source_file["rawBytesBase64"], validate=True)
        parsed, _context = parser.parse_record(
            raw[unheaded["byteStart"] : unheaded["byteEndExclusive"]], unheaded
        )
        self.assertEqual("unheaded", parsed["status"])
        self.assertEqual([], parsed["sections"])
        self.assertIn("Unheaded source block", parsed["notice"])

    def test_later_information_section_is_metadata_not_feast_entries(self) -> None:
        section = next(s for s in self.arundel["sections"] if s["marker"] == "51")
        self.assertEqual("information", section["role"])
        self.assertEqual([], section["entries"])
        self.assertEqual("Musical notation code", section["fields"][0]["label"])
        bibliography = next(f for f in section["fields"] if f["marker"] == "(B")
        self.assertIn("Frere", bibliography["value"])
        self.assertGreater(len(bibliography["source_lines"]), 1)

    def test_balanced_parentheses_and_brackets_do_not_truncate_values(self) -> None:
        field = parser._metadata_field("(s catalogue (revised): 15c {date ?}) 15")
        self.assertEqual("catalogue (revised): 15c {date ?}", field["value"])
        self.assertEqual("15", field["index_terms"])
        self.assertEqual("secondary source", field["assessment"])
        self.assertTrue(field["questioned"])
        bracket = parser._metadata_field("[Ordinal [fragment]] 2.Ordinal")
        self.assertEqual("Ordinal [fragment]", bracket["value"])
        self.assertIsNone(enclosed("(s broken [note)"))
        self.assertEqual("Record note", parser._metadata_field("(illum.)")["label"])
        quoted = parser._metadata_field('(s catalogue "a ) sign" (revised)) 15')
        self.assertEqual('catalogue "a ) sign" (revised)', quoted["value"])

    def test_physical_and_book_details_do_not_invent_units(self) -> None:
        fields = self.arundel["general_information"]
        physical = next(f for f in fields if f["label"] == "Physical description")
        self.assertEqual("118", physical["details"][0]["value"])
        self.assertIn("units not inferred", physical["details"][1]["value"])
        book = next(f for f in fields if f["label"] == "Liturgical book type")
        self.assertEqual(["Ordinal", "Breviary"], [d["value"] for d in book["details"]])

    def test_inventory_annotations_keep_nested_notes_and_questioned_folios(self) -> None:
        entry = inventory_details('Adv.1 (u attribution (catalogue)) (K 1200 ?) (f.12v)')
        self.assertEqual("Advent, week 1, Sunday", entry["occasion_label"])
        self.assertEqual("attribution (catalogue)", entry["annotations"][0]["value"])
        self.assertTrue(entry["annotations"][1]["questioned"])
        self.assertEqual("12v", entry["annotations"][2]["value"])
        self.assertEqual("", inventory_details("UnknownSaint,vm (f.2)")["occasion_label"])
        self.assertEqual([], inventory_details('"A (f.2) citation"')["annotations"])

    def test_shared_headings_are_separate_and_inherited_with_provenance(self) -> None:
        corpus = json.loads(CORPUS_PATH.read_text())
        source = next(f for f in corpus["manuscriptFiles"] if f["source"]["member"] == "MSS-ABCD.34S")
        parsed = parser.parse_source_file(base64.b64decode(source["rawBytesBase64"]), source["records"])
        bregenz = parsed[source["records"][0]["id"]]
        graz = parsed[source["records"][1]["id"]]
        self.assertEqual("AUSTRIA", bregenz["identity"]["description_context"]["country"]["value"])
        self.assertEqual("GRAZ, Universitätsbibliothek", graz["identity"]["description_context"]["holding_institution"]["value"])
        self.assertTrue(graz["identity"]["description_context"]["country"]["inherited"])
        self.assertFalse(any("BREGENZ" in f["value"] for f in bregenz["general_information"]))
        self.assertTrue(any("BREGENZ" in p["text"] for p in bregenz["preamble"]))

    def test_indented_wrap_controls_join_only_when_paired(self) -> None:
        raw = b"(s first \x10 \r\n\t\x11 second) index\r\n"
        lines = parser._logical_lines(parser._physical_lines(raw, 1, 10))
        self.assertEqual(1, len(lines))
        self.assertEqual(b"(s first second) index", lines[0]["content"])
        unpaired = parser._logical_lines(parser._physical_lines(b"note\x10\r\nnext\r\n", 1, 0))
        self.assertTrue(unpaired[0]["content"].endswith(b"\x10"))

    def test_collective_qk_head_variation_is_not_the_unheaded_exception(self) -> None:
        corpus = json.loads(CORPUS_PATH.read_text())
        source = next(f for f in corpus["manuscriptFiles"] if f["source"]["member"] == "MSS-H-Z.34S")
        record = source["records"][47]
        raw = base64.b64decode(source["rawBytesBase64"])
        parsed, _ = parser.parse_record(raw[record["byteStart"]:record["byteEndExclusive"]], record)
        self.assertEqual("parsed", parsed["status"])
        self.assertTrue(parsed["identity"]["collective_description"])
        self.assertTrue(parsed["identity"]["head_qualifications"])
        self.assertEqual("QK", parsed["identity"]["indexed_library_siglum"])

    def test_inherited_library_context_is_searchable_for_all_edinburgh_books(self) -> None:
        corpus = json.loads(CORPUS_PATH.read_text())
        source = next(f for f in corpus["manuscriptFiles"] if f["source"]["member"] == "MSS-H-Z.34S")
        parsed = parser.parse_source_file(base64.b64decode(source["rawBytesBase64"]), source["records"])
        for ordinal in range(199, 208):
            record = parsed[f"manuscript-sources-mss-h-z-record-{ordinal:04d}"]
            self.assertIn("EDINBURGH", record["search_text"])
            if ordinal >= 201:
                self.assertIn("University Libr.", record["search_text"])
        # Country/library context must not spill past its actual scope.
        self.assertNotIn("EDINBURGH", parsed["manuscript-sources-mss-h-z-record-0208"]["search_text"])

    def test_short_inventory_without_section_markers_is_still_parsed(self) -> None:
        royal = self.parsed["manuscript-sources-mss-eclo-record-0164"]
        self.assertEqual("parsed", royal["status"])
        self.assertEqual([], royal["sections"])
        self.assertTrue(royal["inventory_intro"])


if __name__ == "__main__":
    unittest.main()
