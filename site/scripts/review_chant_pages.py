#!/usr/bin/env python3
"""Summarize integrated chant coverage and built page sizes after test:site."""

from collections import Counter
import gzip
import json
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]


def main():
    output = SITE / "reports/chant-revision-c"
    coverage = json.loads((output / "COVERAGE.json").read_text())
    groups = {}
    sizes = []
    for record in coverage:
        totals, warnings = groups.setdefault(record["collection"], (Counter(), Counter()))
        totals["records"] += 1
        totals.update(record["inventory"])
        warnings.update(record["warnings"])
        page = SITE / "public/records" / record["collection"] / record["id"] / "index.html"
        data = page.read_bytes()
        sizes.append({"id": record["id"], "collection": record["collection"],
                      "html_bytes": len(data), "gzip_bytes": len(gzip.compress(data, mtime=0))})
    sizes.sort(key=lambda item: (-item["html_bytes"], item["id"]))
    report_data = {"collections": {name: {"inventory": dict(totals), "warnings": dict(warnings)}
                                   for name, (totals, warnings) in groups.items()},
                   "pages": sizes}
    (output / "PAGE-SIZES.json").write_text(json.dumps(report_data, indent=2) + "\n")
    index = json.loads((SITE / "reports/phase4/SEARCH-ASSET-SIZES.json").read_text())
    lines = ["# Revision C — integrated website review", "",
             "Generated after `npm run test:site` by `python3 -B scripts/review_chant_pages.py`.", "",
             "## What changed on Hugo pages", "",
             "| Previous presentation | Integrated presentation |", "|---|---|",
             "| Opaque occasion/service codes repeated for each chant | Occasion metadata once, service headings, source-derived incipits and a passage contents list |",
             "| `|g19` as the principal summary | O sapiencia, linked by the unchanged canonical node ID |",
             "| Folio note omitted from reading view | f. 235v, before Psalm intonation, attached to the occasion |",
             "| Universal normalized `1 → h` pitch preview | Header final with disclosed display register; supported B-sign readings are labeled, unresolved accidentals withhold notation |",
             "| Information/name blocks presented like chants | Separate General information and Proper-name index sections |",
             "| Encoded capitals/enclitic coding in main text | Reading form with source spelling, separate variants/apparatus, original codes under inspection |",
             "| Raw diagnostic passage dominates the page | Technical data and unchanged raw preview in keyboard-operable disclosure controls |", "",
             "## Direct pages for review", "",
             "- `/records/humberts-antiphonal/humberts-antiphonal-ch-d-1-node-00300/` (complete O-antiphon occasion).",
             "- `/records/rhymed-offices/rhymed-offices-ch-ro-a-node-00002/` (Adalard, including a supported word-aligned pitch preview).",
             "- Chant fragments use their existing canonical IDs, e.g. `#humberts-antiphonal-ch-d-1-node-00302`.", "",
             "Top-level URLs, search-unit counts, manuscript parsing, source bytes and the unmodified font are unchanged. Original encoded search text remains indexed alongside new reading/metadata terms; no new filter or exact melodic-search engine is implied.", "",
             "## Coverage and known limitations", "",
             "`COVERAGE.json` identifies each record's counts and warning categories. `PAGE-SIZES.json` includes every generated chant page's uncompressed and gzip sizes. Counts indicate parser decisions, not full editorial verification.", ""]
    for name, (totals, warnings) in groups.items():
        lines.extend([f"### {name}", ""])
        lines.extend(f"- {key}: {value}" for key, value in sorted(totals.items()))
        lines.extend(["", "Warnings (categories may overlap):", ""])
        lines.extend(f"- {key}: {value}" for key, value in sorted(warnings.items()))
        lines.append("")
    lines.extend(["## Output size", "",
                  f"- Aggregate search-index gzip: **{index['totals']['indexGzipBytes']:,} bytes** (approved budget: {index['approvedIndexBudgetBytes']['aggregateGzip']:,}).",
                  "- Largest chant pages (HTML / gzip):", ""])
    lines.extend(f"  - `{p['id']}`: {p['html_bytes']:,} / {p['gzip_bytes']:,} bytes" for p in sizes[:5])
    sample = next(p for p in sizes if p["id"] == "humberts-antiphonal-ch-d-1-node-00300")
    lines.extend(["", f"- O-antiphon page: {sample['html_bytes']:,} HTML bytes; {sample['gzip_bytes']:,} gzip bytes.", "",
                  "Compact projections omit the duplicated full musical event graph. Large chant front matter uses Hugo's JSON format rather than YAML flow objects, avoiding YAML alias limits. Gzip figures are local measurements, not proof of host compression or browser latency.", "",
                  "## Outstanding manual acceptance", "",
                  "Review desktop/mobile layout, keyboard use, font load/fallback, long-word overflow, browser console and stable fragment navigation. No automated test here replaces those browser checks. Accidental scope and unsupported annotations remain explicit limitations; their previews are withheld rather than silently repaired.",
                  "Checkpoint C and the original Checkpoint 4 remain subject to this review. Publication/rights and hosting approval remain separate release gates.", ""])
    (output / "REVIEW.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Integrated review: {output / 'REVIEW.md'}")


if __name__ == "__main__":
    main()
