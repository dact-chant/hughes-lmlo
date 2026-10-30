"""Publication audits must catch root-prefix, fragment and source-leak regressions."""

import json
from pathlib import Path
import tempfile
import unittest

from check_pages import production_base_url, validate_output


class PagesAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = "https://example.org/hughes-lmlo/"
        files = {
            "index.html": '<a href="/hughes-lmlo/about/#notes">About</a>',
            "search/index.html": '<section data-site-root="/hughes-lmlo/" data-flexsearch-url="/hughes-lmlo/vendor/flexsearch.bundle.module.min.mjs"></section>',
            "about/index.html": '<h1 id="notes">About</h1>',
            "records/index.html": "Records", "saints/index.html": "Names",
            "saints/calendar/index.html": "Dates", "css/site.css": 'body { font-family: serif; } @font-face { src: url("../fonts/volpiano.woff"); }',
            "js/search.js": "// Script", "fonts/volpiano.woff": "font fixture",
            "vendor/flexsearch.bundle.module.min.mjs": "// Module", ".nojekyll": "",
            "search/manifest.json": json.dumps({"collections": [{"id": "test", "documentCount": 1,
                                     "indexUrl": "test/index.json", "documentsUrl": "test/documents.json"}]}),
            "search/test/index.json": "{}",
            "search/test/documents.json": json.dumps([{"detailUrl": "records/item/"}]),
            "records/item/index.html": '<h1 id="item">Item</h1>',
        }
        for path, text in files.items():
            self.write(path, text)

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def test_valid_project_site_and_search_result_paths(self):
        report = validate_output(self.root, self.base)
        self.assertEqual(1, report["searchRecords"])
        self.assertEqual(self.base, report["baseURL"])

    def test_domain_root_is_also_supported(self):
        self.write("index.html", '<a href="/about/#notes">About</a>')
        self.write("search/index.html", '<section data-site-root="/"></section>')
        self.assertEqual("https://example.org/", validate_output(self.root, "https://example.org")["baseURL"])

    def test_links_cannot_drop_project_prefix(self):
        self.write("index.html", '<a href="/about/">About</a>')
        with self.assertRaisesRegex(ValueError, "escapes the Pages base path"):
            validate_output(self.root, self.base)

    def test_search_root_cannot_drop_project_prefix(self):
        self.write("search/index.html", '<section data-site-root="/"></section>')
        with self.assertRaisesRegex(ValueError, "Search site root"):
            validate_output(self.root, self.base)

    def test_missing_page_or_anchor_blocks_publication(self):
        for url, error in (("missing/", "Broken local URL"), ("about/#missing", "Missing fragment")):
            self.write("index.html", f'<a href="{url}">Bad link</a>')
            with self.assertRaisesRegex(ValueError, error):
                validate_output(self.root, self.base)

    def test_disk_archives_and_canonical_corpus_are_not_published(self):
        for path in ("original.zip", "data/source-corpus.json", "source-disks/README"):
            self.write(path, "not a website asset")
            with self.assertRaisesRegex(ValueError, "Non-website source/build material"):
                validate_output(self.root, self.base)
            (self.root / path).unlink()
        # The remaining empty source-disks directory is also intentionally denied.

    def test_public_url_cannot_contain_localhost_or_non_https_scheme(self):
        for url in ("http://example.org/", "https://localhost/", "https://example.org/?secret=1"):
            with self.assertRaises(ValueError):
                production_base_url(url)
        self.write("index.html", '<a href="http://localhost:1313/">Local preview</a>')
        with self.assertRaisesRegex(ValueError, "Localhost URL"):
            validate_output(self.root, self.base)
