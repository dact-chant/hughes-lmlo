"""Acceptance tests for the Phase 2 source-data conversion."""

from __future__ import annotations

import base64
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import convert_source_data as converter  # noqa: E402


class SourceConversionAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source_root = converter.SOURCE_ROOT
        cls.corpus, cls.report_bundle = converter.build_corpus(cls.source_root)
        cls.summary = cls.report_bundle["summary"]

    def test_all_inputs_have_dispositions(self) -> None:
        summary = self.summary
        self.assertEqual(46, summary["zipArchiveCount"])
        self.assertEqual(80, summary["zipMemberCount"])
        self.assertEqual(20, summary["looseFileCount"])
        self.assertEqual(84, summary["checkListReconciliation"]["matchedCount"])
        self.assertEqual(84, summary["checkListReconciliation"]["expectedCount"])

        dispositions = self.report_bundle["dispositions"]
        zip_members = [item for item in dispositions if item["kind"] == "zip-member"]
        loose_files = [item for item in dispositions if item["kind"] == "loose-file"]
        self.assertEqual(80, len(zip_members))
        self.assertEqual(20, len(loose_files))
        self.assertEqual(
            40,
            sum(
                item["status"].startswith("parsed-")
                for item in zip_members
            ),
        )
        self.assertEqual(
            4,
            sum(item["status"] == "retained-support-not-searchable" for item in zip_members),
        )

    def test_manuscript_records_are_endrec_delimited_and_lossless(self) -> None:
        data_files = [
            item for item in self.corpus["manuscriptFiles"] if item["kind"] == "manuscript-data"
        ]
        self.assertEqual(9, len(data_files))
        self.assertEqual(2013, sum(item["recordSummary"]["recordCount"] for item in data_files))
        self.assertEqual(
            2012,
            sum(item["recordSummary"]["standardRecordHeadCount"] for item in data_files),
        )
        self.assertTrue(
            all(not item["recordSummary"]["recordsWithMultipleStandardHeads"] for item in data_files)
        )

        unheaded = [
            (item["source"]["member"], record_id)
            for item in data_files
            for record_id in item["recordSummary"]["recordsWithoutStandardHead"]
        ]
        self.assertEqual([("MSS-P.34S", "manuscript-sources-mss-p-record-0049")], unheaded)

        for source_file in data_files:
            with self.subTest(member=source_file["source"]["member"]):
                source_bytes = base64.b64decode(source_file["rawBytesBase64"], validate=True)
                cursor = 0
                fragments = []
                for record in source_file["records"]:
                    self.assertEqual(cursor, record["byteStart"])
                    raw_record = source_bytes[record["byteStart"] : record["byteEndExclusive"]]
                    self.assertTrue(raw_record.rstrip(b"\r\n").endswith(b"[EndRec]"))
                    fragments.append(raw_record)
                    cursor = record["byteEndExclusive"]
                tail = base64.b64decode(
                    source_file["recordSummary"]["trailingUnframedBase64"], validate=True
                )
                self.assertEqual(tail, source_bytes[cursor:])
                self.assertEqual(source_bytes, b"".join(fragments) + tail)

    def test_reference_index_rows_are_traceable(self) -> None:
        indexes = [
            item for item in self.corpus["manuscriptFiles"] if item["kind"] == "reference-index"
        ]
        self.assertEqual(1, len(indexes))
        index = indexes[0]
        self.assertEqual(1426, index["indexSummary"]["entryCount"])
        self.assertEqual(1430, index["indexSummary"]["lineCount"])
        self.assertEqual(4, index["indexSummary"]["blankLineCount"])
        raw = base64.b64decode(index["rawBytesBase64"], validate=True)
        for row in index["indexEntries"]:
            self.assertLess(row["byteStart"], row["byteEndExclusive"])
            self.assertLessEqual(row["byteEndExclusive"], len(raw))

    def test_chant_nodes_preserve_hierarchy_and_flag_exceptions(self) -> None:
        expected = {
            "humberts-antiphonal": {
                "file-section": 29,
                "occasion": 248,
                "service": 671,
                "genre-index": 3234,
            },
            "rhymed-offices": {
                "file-section": 16,
                "office": 70,
                "service": 311,
                "genre-index": 2984,
            },
        }
        for collection, counts in expected.items():
            with self.subTest(collection=collection):
                actual = {key: 0 for key in counts}
                collection_files = [
                    item for item in self.corpus["chantFiles"] if item["collection"] == collection
                ]
                for source_file in collection_files:
                    for node in source_file["nodes"]:
                        actual[node["nodeType"]] += 1
                self.assertEqual(counts, actual)

        all_nodes = {
            node["id"]: node
            for source_file in self.corpus["chantFiles"]
            for node in source_file["nodes"]
        }
        for source_file in self.corpus["chantFiles"]:
            member_bytes = base64.b64decode(source_file["rawBytesBase64"], validate=True)
            for node in source_file["nodes"]:
                self.assertLess(node["scopeStartByte"], node["scopeEndByteExclusive"])
                self.assertLessEqual(node["scopeEndByteExclusive"], len(member_bytes))
                if node["parentId"] is not None:
                    self.assertIn(node["parentId"], all_nodes)
                    self.assertLess(all_nodes[node["parentId"]]["depth"], node["depth"])

        self.assertEqual(22, self.summary["serviceParentTokenMismatchCount"])
        warning_rows = [
            item
            for item in self.summary["warnings"]
            if item.get("parentTokenMatches") is False
        ]
        self.assertEqual(22, len(warning_rows))
        self.assertTrue(all(item["nearestParentToken"] for item in warning_rows))

    def test_raw_source_members_match_their_archive_bytes(self) -> None:
        source_files = self.corpus["manuscriptFiles"] + self.corpus["chantFiles"]
        self.assertEqual(40, len(source_files))
        for source_file in source_files:
            with self.subTest(member=source_file["source"]["member"]):
                with zipfile.ZipFile(self.source_root / source_file["source"]["archive"]) as archive:
                    original = archive.read(source_file["source"]["member"])
                converted = base64.b64decode(source_file["rawBytesBase64"], validate=True)
                self.assertEqual(original, converted)
                self.assertEqual(
                    converter.audit_sources.sha256(original),
                    source_file["source"]["memberSha256"],
                )

    def test_generator_outputs_are_deterministic_and_complete(self) -> None:
        second_corpus, second_report = converter.build_corpus(self.source_root)
        self.assertEqual(converter.json_bytes(self.corpus), converter.json_bytes(second_corpus))
        self.assertEqual(
            converter.json_bytes(self.report_bundle["summary"]),
            converter.json_bytes(second_report["summary"]),
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "corpus.json"
            reports = root / "reports"
            converter.run(self.source_root, output, reports)
            generated = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(self.corpus["dataset"], generated["dataset"])
            warnings = json.loads((reports / "PARSER-WARNINGS.json").read_text())
            self.assertEqual(23, warnings["warningCount"])


if __name__ == "__main__":
    unittest.main()
