"""Conservative manuscript title expansion and preserved citation tests."""

import unittest

from manuscript_titles import manuscript_title


class ManuscriptTitleTests(unittest.TestCase):
    def record(self, place="SANKT FLORIAN, Augustiner-Chorherren Stift"):
        return {"status": "parsed", "identity": {
            "citation": "A$FM ms 384", "library_siglum": "A$FM",
            "readable_call_number": "384", "description_context": {
                "holding_institution": {"value": place, "inherited": True}}}}

    def test_heading_expands_siglum_and_ms_without_changing_citation(self):
        record = self.record()
        self.assertEqual("Sankt Florian, Augustiner-Chorherren Stift — MS. 384",
                         manuscript_title(record, "A$FM ms 384"))
        self.assertEqual("A$FM ms 384", record["identity"]["citation"])

    def test_saint_marker_in_readable_heading_not_in_siglum(self):
        self.assertEqual("London, St Paul's Cathedral — MS. 384",
                         manuscript_title(self.record("LONDON, $Paul's Cathedral"), "fallback"))

    def test_missing_or_qualified_heading_keeps_source_title(self):
        for place in ("", "Unknown library {?}", "Library " * 30):
            self.assertEqual("fallback", manuscript_title(self.record(place), "fallback"))

    def test_balanced_library_name_annotation_is_retained_in_title(self):
        place = "EDINBURGH, The Advocates Libr. {Nat'l Libr. Sc.}"
        self.assertEqual("Edinburgh, The Advocates Libr. {Nat'l Libr. Sc.} — MS. 384",
                         manuscript_title(self.record(place), "fallback"))
        for malformed in ("EDINBURGH, Library {annotation", "EDINBURGH, Library annotation}"):
            self.assertEqual("fallback", manuscript_title(self.record(malformed), "fallback"))

    def test_collective_unheaded_and_nonstandard_citations_are_not_rewritten(self):
        record = self.record()
        record["identity"]["collective_description"] = True
        self.assertEqual("fallback", manuscript_title(record, "fallback"))
        self.assertEqual("unheaded", manuscript_title({"status": "unheaded"}, "unheaded"))
        record = self.record()
        record["identity"]["citation"] = "A$FM misc mss"
        self.assertEqual("fallback", manuscript_title(record, "fallback"))

    def test_shelfmark_qualifications_are_preserved_verbatim(self):
        record = self.record()
        record["identity"]["readable_call_number"] = "Royal.12.C.XII {fragment}"
        record["identity"]["citation"] = "A$FM ms Royal.12.C.XII {fragment}"
        self.assertTrue(manuscript_title(record, "fallback").endswith(
            "MS. Royal.12.C.XII {fragment}"))
