"""Acceptance tests for the read-only source-disk audit proof."""

from __future__ import annotations

import base64
import contextlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_sources  # noqa: E402


class SourceAuditAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source_root = audit_sources.SOURCE_ROOT
        cls.archives, cls.candidates = audit_sources.inventory_source(cls.source_root)
        cls.reconciliation = audit_sources.reconcile_check_list(
            audit_sources.check_list_entries(cls.source_root / "CHECK.LST"),
            cls.candidates,
        )

    def test_archive_and_checklist_coverage(self) -> None:
        self.assertEqual(46, len(self.archives))
        self.assertEqual(80, sum(item["memberCount"] for item in self.archives))
        self.assertTrue(all(item["integrityError"] is None for item in self.archives))
        self.assertEqual(84, self.reconciliation["expectedCount"])
        self.assertEqual(84, self.reconciliation["matchedCount"])
        self.assertEqual([], self.reconciliation["mismatches"])

    def test_samples_round_trip_to_exact_source_offsets(self) -> None:
        self.assertEqual(3, len(audit_sources.SAMPLE_SPECS))
        for spec in audit_sources.SAMPLE_SPECS:
            with self.subTest(sample=spec["id"]):
                sample = audit_sources.sample_record(self.source_root, spec)
                source = sample["source"]
                with zipfile.ZipFile(self.source_root / source["archive"]) as archive:
                    member_bytes = archive.read(source["member"])
                excerpt = base64.b64decode(sample["rawBytesBase64"], validate=True)
                self.assertEqual(
                    excerpt,
                    member_bytes[
                        source["startOffset"] : source["endOffsetExclusive"]
                    ],
                )
                self.assertEqual(sample["excerptBytes"], len(excerpt))
                self.assertEqual(
                    audit_sources.sha256(member_bytes), source["memberSha256"]
                )

    def test_preview_makes_legacy_markers_visible(self) -> None:
        preview = audit_sources.cp437_preview(b"text\r\n\x10\xaeCODE\xaf\x84")
        self.assertEqual("text\r\n<0x10><0xAE>CODE<0xAF>ä", preview)

    def test_audit_outputs_are_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            first = Path(temporary) / "first"
            second = Path(temporary) / "second"
            with contextlib.redirect_stdout(io.StringIO()):
                audit_sources.run(self.source_root, first)
                audit_sources.run(self.source_root, second)
            for name in (
                "source-inventory.json",
                "representative-samples.json",
                "FORMAT-AUDIT.md",
            ):
                with self.subTest(output=name):
                    self.assertEqual(
                        (first / name).read_bytes(), (second / name).read_bytes()
                    )
            samples = json.loads((first / "representative-samples.json").read_text())
            self.assertEqual(
                [spec["id"] for spec in audit_sources.SAMPLE_SPECS],
                [item["id"] for item in samples],
            )


if __name__ == "__main__":
    unittest.main()
