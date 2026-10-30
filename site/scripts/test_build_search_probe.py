"""Tests for the provisional FlexSearch document projection."""

from __future__ import annotations

import base64
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_search_probe as probe  # noqa: E402
import convert_source_data as converter  # noqa: E402


class SearchProbeProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.corpus = converter.build_corpus(converter.SOURCE_ROOT)[0]
        cls.documents = probe.build_documents(cls.corpus)
        cls.by_id = {document["id"]: document for document in cls.documents}

    def test_candidate_document_inventory(self) -> None:
        self.assertEqual(3757, len(self.documents))
        self.assertEqual(len(self.documents), len(self.by_id))
        self.assertEqual(
            Counter(
                {
                    "manuscript-sources": 2013,
                    "manuscript-reference-index": 1426,
                    "humberts-antiphonal": 248,
                    "rhymed-offices": 70,
                }
            ),
            Counter(document["collection"] for document in self.documents),
        )
        self.assertTrue(all(document["text"] for document in self.documents))

    def test_manuscript_document_text_comes_from_its_exact_record_span(self) -> None:
        source_file = next(
            item
            for item in self.corpus["manuscriptFiles"]
            if item["kind"] == "manuscript-data"
        )
        record = source_file["records"][0]
        raw = base64.b64decode(source_file["rawBytesBase64"], validate=True)
        expected_text = probe.span_text(raw, record["byteStart"], record["byteEndExclusive"])
        document = self.by_id[record["id"]]
        self.assertEqual(expected_text, document["text"])
        self.assertEqual(record["lineStart"], document["source"]["lineStart"])
        self.assertEqual(record["lineEndExclusive"], document["source"]["lineEndExclusive"])
        self.assertIn("|s1", document["text"])

    def test_reference_index_rows_are_individually_searchable(self) -> None:
        source_file = next(
            item
            for item in self.corpus["manuscriptFiles"]
            if item["kind"] == "reference-index"
        )
        row = source_file["indexEntries"][0]
        document_id = f"{source_file['id']}-row-{row['ordinal']:04d}"
        document = self.by_id[document_id]
        raw = base64.b64decode(source_file["rawBytesBase64"], validate=True)
        self.assertEqual(
            probe.span_text(raw, row["byteStart"], row["byteEndExclusive"]),
            document["text"],
        )
        self.assertEqual("reference-index-row", document["kind"])
        self.assertEqual(row["lineNumber"], document["source"]["lineStart"])

    def test_chant_documents_are_top_level_spans_with_parent_context(self) -> None:
        source_file = next(
            item
            for item in self.corpus["chantFiles"]
            if item["collection"] == "humberts-antiphonal"
        )
        node = next(item for item in source_file["nodes"] if item["nodeType"] == "occasion")
        document = self.by_id[node["id"]]
        nodes = {item["id"]: item for item in source_file["nodes"]}
        parent = nodes[node["parentId"]]
        raw = base64.b64decode(source_file["rawBytesBase64"], validate=True)
        expected_body = probe.span_text(
            raw, node["scopeStartByte"], node["scopeEndByteExclusive"]
        )
        self.assertEqual(f"{parent['markerToken']} {node['markerToken']} {expected_body}", document["text"])
        self.assertEqual(node["scopeStartLine"], document["source"]["lineStart"])
        self.assertEqual(node["scopeEndLineExclusive"], document["source"]["lineEndExclusive"])
        self.assertNotIn("service", {item["kind"] for item in self.documents})
        self.assertNotIn("genre-index", {item["kind"] for item in self.documents})

    def test_probe_output_is_deterministic_and_declares_accepted_baseline(self) -> None:
        rendered = json.dumps(
            {
                "schemaVersion": 1,
                "normalization": "approved Phase 3 baseline: CP437; C0/DEL/0xAE/0xAF become spaces; punctuation, accents, and notation retained",
                "documents": self.documents,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        self.assertIn("approved Phase 3 baseline", rendered)
        self.assertIn("CP437", rendered)
        self.assertEqual(self.documents, probe.build_documents(self.corpus))


if __name__ == "__main__":
    unittest.main()
