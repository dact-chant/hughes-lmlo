#!/usr/bin/env python3
"""Build and audit a separate production-only GitHub Pages artifact."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tomllib

from check_pages import production_base_url, validate_output

SITE = Path(__file__).resolve().parents[1]


def main():
    config = tomllib.loads((SITE / "hugo.toml").read_text())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=os.environ.get("PAGES_BASE_URL") or config["baseURL"])
    args = parser.parse_args()
    base_url = production_base_url(args.base_url)
    destination = SITE / "public-pages"
    subprocess.run(["hugo", "--minify", "--environment", "production", "--baseURL", base_url,
                    "--destination", str(destination), "--cleanDestinationDir"], cwd=SITE, check=True)
    report = validate_output(destination, base_url)
    report_path = SITE / "reports/publication/PAGES-BUILD.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    print(f"Validated publication artifact: {destination}")


if __name__ == "__main__":
    main()
