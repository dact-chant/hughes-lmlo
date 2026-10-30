"""Acceptance tests for compact publication of the reviewed A/B interpretations."""

import base64
import hashlib
import json
from pathlib import Path
import unittest

import project_chant_pages

SITE = Path(__file__).resolve().parents[1]


class ChantPageProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = json.loads((SITE / "data/phase2/source-corpus.json").read_text())

    def projection(self, member, record):
        source = next(f for f in self.corpus["chantFiles"] if f["source"]["member"] == member)
        raw = base64.b64decode(source["rawBytesBase64"])
        digest = hashlib.sha256(raw).hexdigest()
        result = project_chant_pages.project(raw, source["nodes"], record)
        self.assertEqual(digest, hashlib.sha256(raw).hexdigest())
        return result

    def test_humbert_reader_labels_metadata_and_disclosed_accidentals(self):
        record = "humberts-antiphonal-ch-d-1-node-00300"
        page = self.projection("CH-D-1.40", record)
        self.assertEqual("O antiphons", page["units"][0]["title"])
        self.assertEqual("Vespers", page["units"][1]["title"])
        self.assertEqual("O sapiencia", page["units"][2]["title"])
        self.assertEqual(7, sum(u["role"] == "chant" for u in page["units"]))
        folios = [m for u in page["units"] for m in u["metadata"] if m["type"] == "folio"]
        self.assertEqual(["235v"], [m["value"] for m in folios])
        for unit in page["units"]:
            if unit["role"] != "chant":
                continue
            self.assertEqual(page["units"][1]["id"], unit["parent_id"])
            self.assertTrue(all(b["status"] == "pitch_preview" for b in unit["music"]))
            self.assertTrue(all(b["accidental_reading"] for b in unit["music"]))
            self.assertTrue(any("ij" in w["notation"] for b in unit["music"] for w in b["words"]))
            reading = json.dumps([unit["title"], unit["texts"], unit["notes"]])
            self.assertNotIn("<0x", reading)
            self.assertNotIn("MDBO", reading)
        self.assertIn("4 syllables", page["units"][2]["notes"][0]["text"])
        self.assertIn("disponensque", page["search_text"])
        self.assertIn("Mode 2", page["search_text"])
        self.assertIn("Final pitch D", page["search_text"])
        self.assertLessEqual(len(page["snippet"]), 180)
        self.assertNotIn("<0x", page["snippet"])

    def test_supported_music_remains_word_aligned_and_model_is_compact(self):
        page = self.projection("CH-RO-A.V41", "rhymed-offices-ch-ro-a-node-00002")
        self.assertEqual("ADALARDUS (AD00)", page["units"][0]["title"])
        self.assertEqual(["information", "proper_names"], [u["role"] for u in page["units"][1:3]])
        chant = next(u for u in page["units"] if u["id"].endswith("node-00006"))
        music = chant["music"][0]
        self.assertEqual("pitch_preview", music["status"])
        self.assertEqual("D4", music["display_final"])
        self.assertTrue(music["words"][0]["notation"].startswith("1---"))
        self.assertEqual("gloria", music["words"][0]["text"])
        self.assertNotIn('"events"', json.dumps(page))
        self.assertNotIn('"syllables"', json.dumps(page))
        self.assertEqual(page, self.projection("CH-RO-A.V41", "rhymed-offices-ch-ro-a-node-00002"))

    def test_unknown_reading_markers_get_explicit_placeholders_not_silent_deletion(self):
        text = "word <0x15> ▌ <0xAE>MYSTERY<0xAF>"
        displayed = project_chant_pages.reading_display(text)
        self.assertIn("unresolved source marker", displayed)
        self.assertIn("unresolved formatting", displayed)
        self.assertNotIn("<0x", displayed)
        self.assertEqual("word - que", project_chant_pages.reading_display("word - que"))


if __name__ == "__main__":
    unittest.main()
