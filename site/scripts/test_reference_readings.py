"""Conservative explicit expansions and many-to-many source calendar links."""

import unittest

from reference_readings import expansion, calendar_fields, build_saints_index


class ReferenceReadingTests(unittest.TestCase):
    def test_explicit_abbreviated_name_is_expanded(self):
        self.assertEqual("Adalbertus", expansion("Adlbt Adalbertus (K 0423) [LMLO]", "Adlbt", "names"))
        self.assertEqual("Arnulf", expansion("Arnlf;G Arnulf [of Gap] (K 0919)", "Arnlf;G", "names"))
        self.assertEqual("Zosimus", expansion("Zsm [Zosimus]", "Zsm", "obsolete"))

    def test_no_expansions_inferred_from_dates_see_notes_or_unrelated_words(self):
        for text, lookup, role in (("Amarinus [see Preiectus]", "Amarinus", "names"),
                                   ("Adalbertus (K 0423) Adlbt", "Adalbertus", "names"),
                                   ("3.AH [author's collection]", "3.AH", "reproduction"),
                                   ("Bede Anothername (K 0101)", "Bede", "names")):
            self.assertEqual("", expansion(text, lookup, role))

    def test_date_reading_preserves_qualifications_and_unknown_dates(self):
        fields = calendar_fields("(K 0423) (K 0229: local ?) (K 0000) (K movable) (K 0230)")
        self.assertEqual("23 April", fields[0]["label"])
        self.assertEqual("saints/calendar/#k-0423", fields[0]["url"])
        self.assertEqual("K 0229: local ?", fields[1]["code"])
        self.assertEqual("0229", fields[1]["date_key"])
        self.assertTrue(all(not field["url"] for field in fields[2:]))

    def test_calendar_groups_entries_without_merging_saints_or_losing_dates(self):
        rows = {
            "record-1": {"role": "names", "lookup_term": "Adlbt", "expanded_name": "Adalbertus",
                         "source_text": "Adlbt Adalbertus (K 0423)", "calendar": calendar_fields("(K 0423)")},
            "record-2": {"role": "names", "lookup_term": "Other", "expanded_name": "",
                         "source_text": "Other (K 0423) (K 0423: local) (K 0501)",
                         "calendar": calendar_fields("(K 0423) (K 0423: local) (K 0501)")},
            "obsolete": {"role": "obsolete"},
        }
        result = build_saints_index(rows, set(rows))
        self.assertEqual(["0423", "0501"], [day["key"] for day in result["dates"]])
        self.assertEqual(2, len(result["dates"][0]["entries"]))
        self.assertEqual(2, len(result["dates"][0]["entries"][1]["matched_codes"]))
        self.assertEqual([], build_saints_index(rows, set())["dates"])
