#!/usr/bin/env python3
"""Verify a static Pages artifact, including project-prefix links and search URLs."""

import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import unquote, urljoin, urlsplit


def production_base_url(value):
    parsed = urlsplit(value)
    if (parsed.scheme != "https" or not parsed.hostname or
            parsed.hostname in ("localhost", "127.0.0.1", "::1") or
            parsed.query or parsed.fragment or parsed.username or parsed.password):
        raise ValueError("Pages base URL must be a public HTTPS URL without credentials, query or fragment")
    return value.rstrip("/") + "/"


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.ids, self.urls, self.search_roots = set(), [], []
        self.feed(text)

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "a" and attrs.get("name"):
            self.ids.add(attrs["name"])
        for attribute in ("href", "src", "data-flexsearch-url"):
            if attrs.get(attribute):
                self.urls.append(attrs[attribute])
        if "data-site-root" in attrs:
            self.search_roots.append(attrs["data-site-root"])
        if tag == "meta" and attrs.get("http-equiv", "").lower() == "refresh":
            match = re.search(r"(?:^|;)\s*url=(.*)", attrs.get("content", ""), re.I)
            if match:
                self.urls.append(match[1].strip("'\""))


def validate_output(root, base_url):
    root = Path(root).resolve()
    base_url = production_base_url(base_url)
    base = urlsplit(base_url)
    required = ("index.html", "search/index.html", "records/index.html", "about/index.html",
                "saints/index.html", "saints/calendar/index.html", "css/site.css", "js/search.js",
                "fonts/volpiano.woff", "vendor/flexsearch.bundle.module.min.mjs", ".nojekyll",
                "search/manifest.json")
    for relative in required:
        if not (root / relative).is_file():
            raise ValueError(f"Required artifact missing: {relative}")
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Symlinks are not permitted in the Pages artifact: {path}")
        relative = path.relative_to(root)
        if (set(relative.parts) & {"source-disks", "texts-disks", "node_modules", "scripts", "reports"} or
                path.name == "source-corpus.json" or path.suffix.lower() in {".zip", ".exe", ".bat", ".py"}):
            raise ValueError(f"Non-website source/build material in artifact: {relative}")

    pages = {path: Page(path.read_text(encoding="utf-8")) for path in root.rglob("*.html")}
    checked = set()

    def check_url(value, from_url):
        url = urlsplit(urljoin(from_url, value))
        if url.hostname in ("localhost", "127.0.0.1", "::1"):
            raise ValueError(f"Localhost URL in publication output: {value}")
        if url.scheme not in ("http", "https") or url.netloc != base.netloc:
            return
        if url.scheme != base.scheme or not url.path.startswith(base.path):
            raise ValueError(f"URL escapes the Pages base path {base.path}: {value} (from {from_url})")
        key = (url.path, url.fragment)
        if key in checked:
            return
        checked.add(key)
        target = (root / unquote(url.path[len(base.path):])).resolve()
        if not target.is_relative_to(root):
            raise ValueError(f"URL escapes artifact directory: {value}")
        if target.is_dir():
            target /= "index.html"
        if not target.is_file():
            raise ValueError(f"Broken local URL: {value} (from {from_url})")
        if url.fragment and target in pages and unquote(url.fragment) not in pages[target].ids:
            raise ValueError(f"Missing fragment #{url.fragment}: {value} (from {from_url})")

    search_root_count = 0
    for path, page in pages.items():
        from_url = urljoin(base_url, path.relative_to(root).as_posix())
        for url in page.urls:
            check_url(url, from_url)
        for site_root in page.search_roots:
            search_root_count += 1
            if urljoin(from_url, site_root) != base_url:
                raise ValueError(f"Search site root is {site_root}, expected {base.path}")
    if not search_root_count:
        raise ValueError("No search app with a validated site root found")
    for path in root.rglob("*.css"):
        from_url = urljoin(base_url, path.relative_to(root).as_posix())
        for value in re.findall(r"url\(\s*['\"]?([^)'\"\s]+)", path.read_text()):
            check_url(value, from_url)

    search_root = urljoin(base_url, "search/")
    manifest = json.loads((root / "search/manifest.json").read_text())
    records = 0
    for collection in manifest["collections"]:
        for name in ("indexUrl", "documentsUrl"):
            check_url(collection[name], search_root)
        metadata_url = urlsplit(urljoin(search_root, collection["documentsUrl"]))
        metadata_path = root / unquote(metadata_url.path[len(base.path):])
        documents = json.loads(metadata_path.read_text())
        if len(documents) != collection["documentCount"]:
            raise ValueError(f"Search metadata count mismatch: {collection['id']}")
        for document in documents:
            check_url(document["detailUrl"], base_url)
        records += len(documents)
    return {"baseURL": base_url, "htmlPages": len(pages), "searchRecords": records,
            "uniqueLocalURLsChecked": len(checked)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-dir", type=Path, required=True)
    parser.add_argument("--base-url", required=True)
    args = parser.parse_args()
    print(json.dumps(validate_output(args.site_dir, args.base_url), indent=2))


if __name__ == "__main__":
    main()
