"""Smoke checks for generated full-corpus Hugo output (requires a prior build)."""

from __future__ import annotations

import json
import re
from html import unescape
import unittest
from pathlib import Path

SITE_ROOT = Path(__file__).resolve().parents[1]
PUBLIC_ROOT = SITE_ROOT / "public"


class HugoOutputSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not PUBLIC_ROOT.is_dir():
            raise RuntimeError("Build the root-path test site first (npm run test:site).")

    def test_core_pages_and_accessible_search_form_exist(self) -> None:
        homepage = (PUBLIC_ROOT / "index.html").read_text(encoding="utf-8")
        search = (PUBLIC_ROOT / "search" / "index.html").read_text(encoding="utf-8")
        browse = (PUBLIC_ROOT / "records" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Late Medieval Liturgical Offices", homepage)
        self.assertIn('id=search-form', search)
        self.assertIn('for=search-query', search)
        self.assertIn('aria-live=polite', search)
        self.assertIn('data-site-root=/', search)
        self.assertIn("/vendor/flexsearch.bundle.module.min.mjs", search)
        self.assertIn("/records/", homepage)
        self.assertIn("Browse the corpus", browse)

    def test_every_selected_record_has_a_direct_page_and_citation(self) -> None:
        manifest = json.loads(
            (SITE_ROOT / "static" / "search" / "manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(3755, sum(item["documentCount"] for item in manifest["collections"]))
        for collection in manifest["collections"]:
            browse_page = PUBLIC_ROOT / "browse" / collection["id"] / "index.html"
            self.assertTrue(browse_page.is_file(), f"Missing collection browse page: {browse_page}")

        for collection in manifest["collections"]:
            documents = json.loads(
                (SITE_ROOT / "static" / "search" / collection["documentsUrl"]).read_text(
                    encoding="utf-8"
                )
            )
            for record in documents:
                with self.subTest(record=record["id"]):
                    relative = record["detailUrl"].strip("/").split("/")
                    page = PUBLIC_ROOT.joinpath(*relative, "index.html")
                    self.assertTrue(page.is_file(), f"Missing generated page: {page}")
                    html = page.read_text(encoding="utf-8")
                    self.assertIn(record["source"]["member"], html)
                    self.assertIn("Member SHA-256", html)
                    self.assertIn("Source passage preview", html)

    def test_browse_pagination_is_centered_and_accessibly_labeled(self) -> None:
        for relative in ("browse/manuscript-sources/index.html",
                         "browse/manuscript-sources/page/2/index.html"):
            html = (PUBLIC_ROOT / relative).read_text(encoding="utf-8")
            self.assertIn('aria-label="Browse pages"', html)
            self.assertIn('pagination pagination-default', html)
            self.assertIn('aria-current=page', html)
            self.assertIn('browse-summary', html)
        css = (PUBLIC_ROOT / "css/site.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.pagination\s*\{[^}]*display:\s*flex;")
        self.assertRegex(css, r"\.pagination\s*\{[^}]*justify-content:\s*center;")
        self.assertRegex(css, r"\.pagination\s*\{[^}]*flex-wrap:\s*wrap;")
        # The combined selector must outrank the later .result-meta margin rule.
        self.assertRegex(css, r"\.result-meta\.browse-summary\s*\{[^}]*margin:\s*0 auto 1\.25rem;")
        self.assertRegex(css, r"\.result-meta\.browse-summary\s*\{[^}]*text-align:\s*center;")
        self.assertRegex(css, r"\.result-meta\.browse-summary\s*\{[^}]*background:\s*var\(--surface\);")

    def test_browse_collection_cards_have_no_list_bullets_or_indent(self) -> None:
        html = (PUBLIC_ROOT / "records/index.html").read_text(encoding="utf-8")
        self.assertIn("collection-grid browse-collections", html)
        css = (PUBLIC_ROOT / "css/site.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.browse-collections\s*\{[^}]*list-style:\s*none;")
        self.assertRegex(css, r"\.browse-collections\s*\{[^}]*padding-left:\s*0;")

    def test_browse_titles_use_numeric_order_across_page_boundaries(self) -> None:
        for collection in ("manuscript-sources", "manuscript-reference-index",
                           "humberts-antiphonal", "rhymed-offices"):
            documents = json.loads((SITE_ROOT / f"static/search/{collection}/documents.json").read_text())
            titles = {"/" + record["detailUrl"]: record["title"] for record in documents}
            root = PUBLIC_ROOT / "browse" / collection
            pages = [root / "index.html"]
            if (root / "page").is_dir():
                pages += sorted((root / "page").glob("*/index.html"),
                                key=lambda path: int(path.parent.name))
            actual = []
            for page in pages:
                actual.extend(re.findall(r'href=["\']?(/records/' + re.escape(collection) + r'/[^\s"\'>]+)', page.read_text()))
            self.assertEqual(sorted(titles), sorted(actual), collection)
            # Hugo retains locale-aware alphabetic/punctuation collation. Check
            # numeric ordering within otherwise identical title families without
            # imposing Python's different Unicode punctuation order on Hugo.
            families = {}
            for url in actual:
                title = titles[url].casefold()
                family = re.sub(r"[0-9]+", "#", title)
                numbers = tuple(int(number) for number in re.findall(r"[0-9]+", title))
                if numbers:
                    families.setdefault(family, []).append(numbers)
            for family, numbers in families.items():
                self.assertEqual(sorted(numbers), numbers, f"{collection}: {family}")

    def test_collection_wording_and_confirmed_publication_permission(self) -> None:
        homepage = (PUBLIC_ROOT / "index.html").read_text(encoding="utf-8")
        about = (PUBLIC_ROOT / "about/index.html").read_text(encoding="utf-8")
        search = (PUBLIC_ROOT / "search/index.html").read_text(encoding="utf-8")
        self.assertIn("Search the collection", homepage)
        self.assertIn("Explore the collections", homepage)
        self.assertNotIn("Search the sample", homepage)
        self.assertIn("The project owner confirmed email permission", about)
        for html in (homepage, about, search):
            self.assertIn("Published with permission from the Pontifical Institute for Medieval Studies.", html)
            self.assertNotIn("publication permissions remain to be confirmed", html)
            self.assertNotIn("Rights and publication terms require confirmation", html)

    def test_public_copy_uses_direct_descriptions_and_retains_pitch_caveat(self) -> None:
        for relative in ("index.html", "about/index.html",
                         "records/manuscript-reference-index/manuscript-reference-index-mss-0000-row-0013/index.html",
                         "records/rhymed-offices/rhymed-offices-ch-ro-a-node-00002/index.html"):
            text = (PUBLIC_ROOT / relative).read_text()
            for phrase in ("not a definitive edition", "not independently verified saint identifications",
                           "not a recovered source octave", "not standardized titles"):
                self.assertNotIn(phrase, text)
        chant = (PUBLIC_ROOT / "records/rhymed-offices/rhymed-offices-ch-ro-a-node-00002/index.html").read_text()
        self.assertIn("octave chosen for display", chant)
        self.assertIn("preview omits ornamental, clef and articulation shapes", chant)

    def test_footer_layout_keeps_footer_in_flow_below_expanding_main(self) -> None:
        # Structural CSS regression; viewport geometry still needs browser review.
        css = (PUBLIC_ROOT / "css/site.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"body\s*\{[^}]*display:\s*flex;")
        self.assertRegex(css, r"body\s*\{[^}]*flex-direction:\s*column;")
        self.assertRegex(css, r"body\s*\{[^}]*min-height:\s*100dvh;")
        self.assertRegex(css, r"main\s*\{[^}]*flex:\s*1 0 auto;")
        self.assertNotRegex(css, r"\.site-footer\s*\{[^}]*position:\s*(?:fixed|absolute)")

    def test_source_preview_is_escaped_once_and_corpus_is_not_published(self) -> None:
        detail = (
            PUBLIC_ROOT
            / "records"
            / "manuscript-sources"
            / "manuscript-sources-mss-abcd-record-0001"
            / "index.html"
        ).read_text(encoding="utf-8")
        self.assertIn("&lt;0x10&gt;", detail)
        self.assertNotIn("&amp;lt;0x10&amp;gt;", detail)
        self.assertFalse((PUBLIC_ROOT / "data" / "phase2" / "source-corpus.json").exists())
        self.assertTrue(
            (PUBLIC_ROOT / "vendor" / "flexsearch.bundle.module.min.mjs").is_file()
        )

    def test_manuscript_detail_shows_parsed_fields_sections_and_source(self) -> None:
        detail = (
            PUBLIC_ROOT
            / "records"
            / "manuscript-sources"
            / "manuscript-sources-mss-eclo-record-0122"
            / "index.html"
        ).read_text(encoding="utf-8")
        for content in (
            "Parsed manuscript record",
            "ELB ms Arundel.130",
            "Liturgical book type",
            "Physical description",
            "Unverified information",
            "Secondary-source information",
            "Temporale",
            "Sanctorale",
            "Common of Saints",
            "Source passage preview",
            "does this really mean the octave",
            "Reported folio count",
            "Reported dimensions",
            "units not inferred",
            "unverified judgement",
            "Catalogue information.",
            "Musical notation code",
        ):
            self.assertIn(content, detail)

    def test_manuscript_titles_expand_library_sigla_and_keep_source_citation(self) -> None:
        detail = (PUBLIC_ROOT / "records/manuscript-sources/manuscript-sources-mss-abcd-record-0096/index.html").read_text()
        self.assertIn("<h1>Sankt Florian, Augustiner-Chorherren Stift — MS. 384</h1>", detail)
        self.assertIn("Source citation: <code>A$FM ms 384</code>", detail)
        edinburgh = (PUBLIC_ROOT / "records/manuscript-sources/manuscript-sources-mss-h-z-record-0200/index.html").read_text()
        self.assertIn("<h1>Edinburgh, The Advocates Libr. {Nat'l Libr. Sc.} — MS. Adv.18.2.13B</h1>", edinburgh)
        self.assertIn("Source citation: <code>TEN ms Adv.18.2.13B</code>", edinburgh)

    def test_name_index_links_directly_to_manuscript_inventory_anchors(self) -> None:
        detail = (PUBLIC_ROOT / "records/manuscript-reference-index/manuscript-reference-index-mss-0000-row-0013/index.html").read_text()
        self.assertIn("Connected manuscripts", detail)
        self.assertIn("19 connected catalogue records.", detail)
        targets = re.findall(r'href=["\']?([^\s"\'>]+#ms-entry-\d+)', detail)
        self.assertTrue(targets)
        for target in targets:
            path, anchor = target.split("#")
            self.assertTrue(path.startswith("/records/manuscript-sources/"))
            html = (PUBLIC_ROOT / path.strip("/") / "index.html").read_text()
            self.assertRegex(html, rf'id=["\']?{re.escape(anchor)}["\'\s>]')
        no_match = (PUBLIC_ROOT / "records/manuscript-reference-index/manuscript-reference-index-mss-0000-row-0001/index.html").read_text()
        self.assertIn("No exact inventory-code matches found", no_match)

    def test_reference_headings_are_preserved_but_excluded_from_browse(self) -> None:
        prefix = "manuscript-reference-index-mss-0000-row-"
        for ordinal in (1001, 1413):
            page = (PUBLIC_ROOT / f"records/manuscript-reference-index/{prefix}{ordinal:04d}/index.html").read_text()
            self.assertIn("Source section heading.", page)
            self.assertNotIn("Connected manuscripts", page)
            self.assertNotIn("<h1>[other</h1>", page)
        for page in (PUBLIC_ROOT / "browse/manuscript-reference-index").rglob("index.html"):
            text = page.read_text()
            self.assertNotIn(f"/{prefix}1001/", text)
            self.assertNotIn(f"/{prefix}1413/", text)
        obsolete = (PUBLIC_ROOT / f"records/manuscript-reference-index/{prefix}1412/index.html").read_text()
        self.assertIn("Obsolete shortform", obsolete)
        code = (PUBLIC_ROOT / f"records/manuscript-reference-index/{prefix}1414/index.html").read_text()
        self.assertIn("Reproduction / collection code", code)
        self.assertNotIn("Connected manuscripts", code)

    def test_name_index_see_reference_links_to_actual_target_entry(self) -> None:
        prefix = "records/manuscript-reference-index/manuscript-reference-index-mss-0000-row-"
        html = (PUBLIC_ROOT / f"{prefix}0048/index.html").read_text()
        self.assertIn("See also", html)
        self.assertIn("named within a compound entry", html)
        self.assertRegex(html, rf'href=["\']?/{prefix}0764/["\'\s>]')
        target = (PUBLIC_ROOT / f"{prefix}0764/index.html").read_text()
        self.assertIn("<h1>Preiectus.&.Amarinus</h1>", unescape(target))

    def test_expansion_at_top_and_calendar_links_back_to_name_entry(self) -> None:
        path = "records/manuscript-reference-index/manuscript-reference-index-mss-0000-row-0013/"
        html = (PUBLIC_ROOT / path / "index.html").read_text()
        self.assertIn("<strong>Expanded name:</strong> Adalbertus", html)
        self.assertLess(html.index("Expanded name:"), html.index("Connected manuscripts"))
        self.assertRegex(html, r'href=["\']?/saints/calendar/#k-0423["\'\s>]')
        calendar = (PUBLIC_ROOT / "saints/calendar/index.html").read_text()
        self.assertRegex(calendar, r'id=["\']?k-0423["\'\s>]')
        self.assertIn("23 April", calendar)
        self.assertRegex(calendar, rf'href=["\']?/{path}["\'\s>]')
        self.assertIn("Adlbt — Adalbertus", calendar)
        alphabetical = (PUBLIC_ROOT / "saints/index.html").read_text()
        self.assertIn("1000 current name/reference entries", alphabetical)
        self.assertIn("Adlbt — Adalbertus", alphabetical)

    def test_calendar_shortcuts_group_numbered_days_under_month_headings(self) -> None:
        html = (PUBLIC_ROOT / "saints/calendar/index.html").read_text()
        nav = re.search(r'<nav class=["\']?calendar-toc\b.*?</nav>', html, re.DOTALL).group()
        self.assertIn(">January</h2>", nav)
        self.assertIn(">December</h2>", nav)
        self.assertEqual(12, len(re.findall(r'<h2\b', nav)))
        self.assertRegex(nav, r'href=["\']?#k-0101["\'\s][^>]*>1</a>')
        self.assertRegex(nav, r'href=["\']?#k-0423["\'\s][^>]*>23</a>')
        self.assertIn('aria-label="23 April"', nav)
        self.assertNotIn(">23 April</a>", nav)

    def test_manuscript_shared_location_and_index_order_are_readable(self) -> None:
        graz = (PUBLIC_ROOT / "records/manuscript-sources/manuscript-sources-mss-abcd-record-0002/index.html").read_text()
        self.assertIn("Holding institution (source wording)", graz)
        self.assertIn("GRAZ, Universitätsbibliothek", graz)
        self.assertIn("Inherited from shared heading", graz)
        self.assertIn("Indexed section order", graz)
        self.assertIn("D (unexpanded)", graz)
        self.assertIn("Advent, week 1, Sunday", graz)
        unheaded = (PUBLIC_ROOT / "records/manuscript-sources/manuscript-sources-mss-p-record-0049/index.html").read_text()
        self.assertIn("Unheaded source block", unheaded)
        self.assertNotIn("Holding institution (source wording)", unheaded)
        collective = (PUBLIC_ROOT / "records/manuscript-sources/manuscript-sources-mss-h-z-record-0048/index.html").read_text()
        self.assertIn("Collective manuscript description", collective)
        self.assertIn("Source-head variation", collective)
        self.assertNotIn("No standard manuscript head was recognized", collective)

    def test_humbert_chant_detail_shows_reviewed_structure_and_disclosed_accidentals(self) -> None:
        detail = (
            PUBLIC_ROOT
            / "records"
            / "humberts-antiphonal"
            / "humberts-antiphonal-ch-d-1-node-00300"
            / "index.html"
        ).read_text(encoding="utf-8")
        for content in (
            "Chant contents",
            "O antiphons",
            "Vespers",
            "O sapiencia",
            "f. 235v",
            "before Psalm intonation",
            "Final pitch",
            "Mode",
            "disponensque",
            "4 syllables",
            "Chantwords and LMLO pitch codes",
            "Melodywords",
            "Melismas",
            "Searchable melody",
            "B-sign reading:",
            "original sign positions",
            "Source passage preview",
        ):
            self.assertIn(content, detail)
        self.assertIn('class=volpiano-line', detail)
        self.assertNotIn("Normalized Volpiano transcription", detail)
        for ordinal in range(302, 309):
            self.assertIn(f'id=humberts-antiphonal-ch-d-1-node-{ordinal:05d}', detail)
        self.assertIn("&lt;0xAE&gt;MDBO&lt;0xAF&gt;", detail)
        self.assertNotIn("&amp;lt;0xAE&amp;gt;", detail)
        self.assertTrue((PUBLIC_ROOT / "fonts" / "volpiano.woff").is_file())
        self.assertIn("volpiano.woff", (PUBLIC_ROOT / "css" / "site.css").read_text())
        self.assertIn("Parsed chant display", (PUBLIC_ROOT / "about" / "index.html").read_text())

    def test_rhymed_office_separates_indexes_and_supports_word_aligned_preview(self) -> None:
        detail = (PUBLIC_ROOT / "records/rhymed-offices/rhymed-offices-ch-ro-a-node-00002/index.html").read_text()
        self.assertIn("ADALARDUS (AD00)", detail)
        self.assertIn("General information", detail)
        self.assertIn("Proper-name index", detail)
        self.assertIn("Pitch preview", detail)
        self.assertIn("1---df--ed--e", detail)
        self.assertIn("octave chosen for display", detail)
        self.assertIn("class=score-word", detail)
        self.assertIn('role=img', detail)
        self.assertIn('tabindex=0', detail)

    def test_chant_reading_view_excludes_diagnostic_markers(self) -> None:
        import re
        detail = (PUBLIC_ROOT / "records/humberts-antiphonal/humberts-antiphonal-ch-d-1-node-00300/index.html").read_text()
        reading = detail.split('<section class=source-passage', 1)[0]
        reading = re.sub(r'<details class="chant-ancillary technical-inspection".*?</details>', '', reading, flags=re.S)
        self.assertNotIn("MDBO", reading)
        self.assertNotIn("&lt;0x", reading)
        self.assertNotIn("▌", reading)
        self.assertEqual(1, reading.count("f. 235v"))

    def test_chant_sections_are_nested_and_fragment_targets_are_unique(self) -> None:
        from html.parser import HTMLParser

        class Sections(HTMLParser):
            def __init__(self):
                super().__init__()
                self.stack, self.parents, self.ids = [], {}, []

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if attrs.get("id"):
                    self.ids.append(attrs["id"])
                if tag == "section":
                    target = attrs.get("id")
                    if target:
                        self.parents[target] = next((p for p in reversed(self.stack) if p), None)
                    self.stack.append(target)

            def handle_endtag(self, tag):
                if tag == "section":
                    self.stack.pop()

        parser = Sections()
        parser.feed((PUBLIC_ROOT / "records/humberts-antiphonal/humberts-antiphonal-ch-d-1-node-00300/index.html").read_text())
        prefix = "humberts-antiphonal-ch-d-1-node-"
        self.assertEqual(prefix + "00300", parser.parents[prefix + "00301"])
        for n in range(302, 309):
            self.assertEqual(prefix + "00301", parser.parents[prefix + f"{n:05d}"])
        self.assertEqual(len(parser.ids), len(set(parser.ids)))

    def test_integrated_chant_front_matter_keeps_exact_raw_preview(self) -> None:
        import base64
        import audit_sources
        corpus = json.loads((SITE_ROOT / "data/phase2/source-corpus.json").read_text())
        source = next(f for f in corpus["chantFiles"] if f["source"]["member"] == "CH-D-1.40")
        raw = base64.b64decode(source["rawBytesBase64"])
        page = json.loads((SITE_ROOT / "content/records/generated/humberts-antiphonal/humberts-antiphonal-ch-d-1-node-00300/index.md").read_text())
        self.assertEqual(audit_sources.cp437_preview(raw[120000:125104]), page["display_text"])

    def test_full_corpus_indexes_meet_approved_gzip_budgets(self) -> None:
        report = json.loads(
            (SITE_ROOT / "reports" / "phase4" / "SEARCH-ASSET-SIZES.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(3755, report["totals"]["documentCount"])
        self.assertLessEqual(
            max(item["indexGzipBytes"] for item in report["collections"]),
            report["approvedIndexBudgetBytes"]["perCollectionGzip"],
        )
        self.assertLessEqual(
            report["totals"]["indexGzipBytes"],
            report["approvedIndexBudgetBytes"]["aggregateGzip"],
        )


if __name__ == "__main__":
    unittest.main()
