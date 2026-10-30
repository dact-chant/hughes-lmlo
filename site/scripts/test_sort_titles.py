"""Numeric components in browse titles must not sort lexicographically."""

import unittest

from sort_titles import natural_sort_key


class NaturalTitleTests(unittest.TestCase):
    def test_numbered_chant_titles_sort_numerically(self):
        titles = [f"Humbert's Antiphonal · {number} (CH-D-1.40)"
                  for number in (20, 10, 2, 0, 1, 21, 11, 3)]
        self.assertEqual([0, 1, 2, 3, 10, 11, 20, 21],
                         [int(title.split(" · ")[1].split()[0])
                          for title in sorted(titles, key=natural_sort_key)])

    def test_shelfmarks_sort_by_each_numeric_component(self):
        titles = ["Edinburgh — MS. 100", "Edinburgh — MS. 9",
                  "Edinburgh — MS. 12.10", "Edinburgh — MS. 12.2"]
        self.assertEqual([titles[1], titles[3], titles[2], titles[0]],
                         sorted(titles, key=natural_sort_key))

    def test_numeric_ties_have_stable_canonical_id_tiebreaks(self):
        self.assertEqual(natural_sort_key("ENTRY 02", "id"), natural_sort_key("Entry 2", "id"))
        self.assertLess(natural_sort_key("Entry 2", "record-0001"),
                        natural_sort_key("Entry 2", "record-0002"))
