#!/usr/bin/env python3
"""Prepare full-corpus Hugo records and collection search manifests."""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
SITE_ROOT = SCRIPT_DIR.parent
REPOSITORY_ROOT = SITE_ROOT.parent
CORPUS_PATH = SITE_ROOT / "data" / "phase2" / "source-corpus.json"
SELECTION_PATH = SITE_ROOT / "data" / "phase3" / "representative-selection.json"
INDEX_DOCUMENTS_PATH = SITE_ROOT / "data" / "phase4" / "generated-search-documents.json"
STATIC_SEARCH_ROOT = SITE_ROOT / "static" / "search"
GENERATED_CONTENT_ROOT = SITE_ROOT / "content" / "records" / "generated"
PHASE4_REPORT_PATH = SITE_ROOT / "reports" / "phase4" / "FULL-CORPUS-INTEGRATION.md"

sys.path.insert(0, str(SCRIPT_DIR))
import audit_sources  # noqa: E402
import build_search_probe  # noqa: E402
import parse_manuscript_records  # noqa: E402
import project_chant_pages  # noqa: E402
from manuscript_titles import manuscript_title  # noqa: E402
import manuscript_connections  # noqa: E402
import parse_reference_index  # noqa: E402
from sort_titles import natural_sort_key  # noqa: E402
from reference_readings import build_saints_index  # noqa: E402


COLLECTIONS = {
    "manuscript-sources": {
        "label": "Manuscript sources",
        "description": "EndRec-delimited database blocks from the manuscript partitions.",
    },
    "manuscript-reference-index": {
        "label": "Manuscript name index",
        "description": "Candidate feast-name/reference rows from MSS-0000.ASC.",
    },
    "humberts-antiphonal": {
        "label": "Humbert's Antiphonal",
        "description": "Top-level occasions from the Humbert chant collection.",
    },
    "rhymed-offices": {
        "label": "Rhymed offices",
        "description": "Top-level offices from the rhymed-office chant collection.",
    },
}


def compact_json(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(compact_json(value))


def safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", value.lower()).strip("-")
    if not slug:
        raise ValueError(f"Could not create a page slug from {value!r}")
    return slug


def yaml_scalar(value: str) -> str:
    """JSON strings are valid quoted YAML scalars and safely escape source text."""
    return json.dumps(value, ensure_ascii=False)


def yaml_value(value: Any) -> str:
    """Encode JSON-compatible values as YAML scalars or flow collections."""
    if isinstance(value, (dict, list, bool, int, float)) or value is None:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return yaml_scalar(str(value))


def full_selection(corpus: dict[str, Any]) -> list[dict[str, str]]:
    selection: list[dict[str, str]] = []
    for source_file in corpus["manuscriptFiles"]:
        if source_file["kind"] == "manuscript-data":
            for record in source_file["records"]:
                head = record["recordHead"]
                if head:
                    match = re.match(r"\[:([^\]]+)\]", head["preview"])
                    title = match.group(1).strip() if match else head["preview"].strip()
                else:
                    title = (
                        f"{source_file['source']['member']} · database block "
                        f"{record['ordinal']:04d} (unheaded)"
                    )
                selection.append(
                    {
                        "id": record["id"],
                        "collection": "manuscript-sources",
                        "title": title,
                    }
                )
        elif source_file["kind"] == "reference-index":
            for row in source_file["indexEntries"]:
                selection.append(
                    {
                        "id": f"{source_file['id']}-row-{row['ordinal']:04d}",
                        "collection": "manuscript-reference-index",
                        "title": row["candidateLookupTerm"],
                    }
                )

    for source_file in corpus["chantFiles"]:
        collection = source_file["collection"]
        for node in source_file["nodes"]:
            if node["nodeType"] not in ("office", "occasion"):
                continue
            selection.append(
                {
                    "id": node["id"],
                    "collection": collection,
                    "title": (
                        f"{COLLECTIONS[collection]['label']} · {node['markerToken']} "
                        f"({source_file['source']['member']})"
                    ),
                }
            )
    return selection


def build_site_data(
    corpus: dict[str, Any], selection: list[dict[str, str]], *, scope: str
) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    candidate_documents = build_search_probe.build_documents(corpus)
    by_id = {item["id"]: item for item in candidate_documents}
    source_files = {
        source_file["id"]: source_file
        for source_file in corpus["manuscriptFiles"] + corpus["chantFiles"]
    }
    selected_ids: set[str] = set()
    index_documents: list[dict[str, Any]] = []
    result_documents: dict[str, list[dict[str, Any]]] = {
        collection: [] for collection in COLLECTIONS
    }
    raw_members: dict[str, bytes] = {}
    represented_source_members: set[tuple[str, str]] = set()
    parsed_manuscripts: dict[str, dict[str, Any]] = {}
    chant_reviews: list[dict[str, Any]] = []
    reference_rows: dict[str, dict[str, Any]] = {}
    reference_heading_ids: set[str] = set()
    available_ids = {chosen["id"] for chosen in selection}

    for source_file in corpus["manuscriptFiles"]:
        if source_file["kind"] == "reference-index":
            raw = base64.b64decode(source_file["rawBytesBase64"], validate=True)
            for ordinal, row in parse_reference_index.parse_source_file(raw, source_file["indexEntries"]).items():
                record_id = f"{source_file['id']}-row-{ordinal:04d}"
                for reference in row["references"]:
                    for target in reference["targets"]:
                        target_id = f"{source_file['id']}-row-{target['ordinal']:04d}"
                        target["record_id"] = target_id
                        target["url"] = f"records/manuscript-reference-index/{target_id}/"
                reference_rows[record_id] = row
                if row["role"] == "heading":
                    reference_heading_ids.add(record_id)
        if source_file["kind"] != "manuscript-data":
            continue
        member_bytes = base64.b64decode(source_file["rawBytesBase64"], validate=True)
        raw_members[source_file["id"]] = member_bytes
        parsed_manuscripts.update(
            parse_manuscript_records.parse_source_file(member_bytes, source_file["records"])
        )

    inventory_connections = manuscript_connections.inventory_index(
        parsed_manuscripts, available_ids
    )
    write_json(SITE_ROOT / "data" / "saints.json", build_saints_index(reference_rows, available_ids))

    for chosen in selection:
        document_id = chosen["id"]
        collection = chosen["collection"]
        if document_id in selected_ids:
            raise ValueError(f"Duplicate representative selection: {document_id}")
        selected_ids.add(document_id)
        if collection not in COLLECTIONS:
            raise ValueError(f"Unknown collection in representative selection: {collection}")
        candidate = by_id.get(document_id)
        if candidate is None:
            raise ValueError(f"Selected document does not exist in canonical corpus: {document_id}")
        if candidate["collection"] != collection:
            raise ValueError(
                f"Selection collection mismatch for {document_id}: "
                f"{collection} != {candidate['collection']}"
            )

        source_file = source_files[candidate["sourceFileId"]]
        if source_file["id"] not in raw_members:
            raw_members[source_file["id"]] = base64.b64decode(
                source_file["rawBytesBase64"], validate=True
            )
        raw_member = raw_members[source_file["id"]]
        source = candidate["source"]
        represented_source_members.add((source["archive"], source["member"]))
        raw_span = raw_member[source["byteStart"] : source["byteEndExclusive"]]
        display_text = audit_sources.cp437_preview(raw_span)
        title = chosen["title"]
        reference_data = reference_rows.get(document_id)
        if reference_data:
            title = reference_data["title"]
        detail_path = f"records/{collection}/{safe_slug(document_id)}/"
        detail_url = f"/{detail_path}"
        parsed_data = parsed_manuscripts.get(document_id)
        if parsed_data:
            title = manuscript_title(parsed_data, title)
        parsed_search_text = parsed_data.get("search_text", "") if parsed_data else ""
        parsed_chant = None
        if collection in ("humberts-antiphonal", "rhymed-offices"):
            parsed_chant = project_chant_pages.project(
                raw_member, source_file["nodes"], document_id
            )
            title = f"{COLLECTIONS[collection]['label']} · {parsed_chant['units'][0]['title']} ({source['member']})"
            parsed_search_text = parsed_chant["search_text"]
            chant_reviews.append({"id": document_id, "collection": collection,
                                  "inventory": parsed_chant["inventory"], "warnings": parsed_chant["warnings"]})
        # Keep original siglum lookup; manuscript search_text also includes
        # source-linked shared country/town/library context for every book.
        index_title = chosen["title"] if parsed_data else title
        search_text = f"{index_title} {candidate['text']} {parsed_search_text}"
        # Compact collection-local IDs keep repeated FlexSearch postings small.
        # Canonical IDs and URLs remain the public identity in result metadata.
        search_id = len(result_documents[collection]) + 1
        index_documents.append(
            {
                "id": document_id,
                "searchId": search_id,
                "collection": collection,
                "kind": candidate["kind"],
                "text": search_text,
            }
        )

        result_documents[collection].append(
            {
                "id": document_id,
                "searchId": search_id,
                "title": title,
                "collection": collection,
                "kind": candidate["kind"],
                "source": {
                    "member": source["member"],
                    "lineStart": source["lineStart"],
                    "lineEndExclusive": source["lineEndExclusive"],
                },
                "detailUrl": detail_path,
                "snippet": (parsed_chant["snippet"] if parsed_chant and parsed_chant["snippet"] else re.sub(r"\s+", " ", candidate["text"]).strip())[:180],
            }
        )

        page_directory = GENERATED_CONTENT_ROOT / collection / safe_slug(document_id)
        page_path = page_directory / "index.md"
        page_path.parent.mkdir(parents=True, exist_ok=True)
        front_matter = {
            "title": title,
            "natural_sort_key": natural_sort_key(title, document_id),
            "url": detail_url,
            "record_id": document_id,
            "collection": collection,
            "collection_label": COLLECTIONS[collection]["label"],
            "record_kind": candidate["kind"],
            "source_archive": source["archive"],
            "source_member": source["member"],
            "source_archive_sha256": source_file["source"]["archiveSha256"],
            "source_member_sha256": source_file["source"]["memberSha256"],
            "source_line_start": str(source["lineStart"]),
            "source_line_end_inclusive": str(source["lineEndExclusive"] - 1),
            "source_line_end_exclusive": str(source["lineEndExclusive"]),
            "source_byte_start": str(source["byteStart"]),
            "source_byte_end_exclusive": str(source["byteEndExclusive"]),
            "display_text": display_text,
        }
        if parsed_data:
            if title != chosen["title"]:
                front_matter["source_title"] = parsed_data["identity"]["citation"]
            front_matter["parsed_data"] = {
                key: value for key, value in parsed_data.items() if key != "search_text"
            }
        if parsed_chant:
            front_matter["parsed_chant"] = {
                key: value for key, value in parsed_chant.items()
                if key not in ("search_text", "snippet", "inventory", "warnings")
            }
        if reference_data:
            # Representative builds must not advertise links to unbuilt pages.
            front_matter["reference_data"] = {
                **reference_data,
                "references": [{**reference, "targets": [target for target in reference["targets"]
                               if target["record_id"] in available_ids]}
                               for reference in reference_data["references"]],
            }
            front_matter["reference_heading"] = reference_data["role"] == "heading"
            if reference_data["role"] == "heading":
                front_matter["record_kind"] = "reference-index-heading"
        if reference_data and reference_data["role"] in ("names", "obsolete"):
            front_matter["manuscript_connections"] = manuscript_connections.connections(
                raw_span.decode("cp437"), inventory_connections
            )
        front_matter_text = "---\n" + "\n".join(
            f"{key}: {yaml_value(value)}" for key, value in front_matter.items()
        ) + "\n---\n"
        if parsed_chant:
            # JSON front matter avoids YAML alias limits on large flow objects.
            front_matter_text = json.dumps(front_matter, ensure_ascii=False, indent=2) + "\n"
        page_path.write_text(front_matter_text, encoding="utf-8", newline="\n")

    for collection, info in COLLECTIONS.items():
        section_path = GENERATED_CONTENT_ROOT / collection / "_index.md"
        section_path.parent.mkdir(parents=True, exist_ok=True)
        section_front_matter = {
            "title": info["label"],
            "url": f"/browse/{collection}/",
            "collection": collection,
            "collection_label": info["label"],
            "collection_description": info["description"],
            "scope": scope,
        }
        section_path.write_text(
            "---\n"
            + "\n".join(
                f"{key}: {yaml_scalar(value)}" for key, value in section_front_matter.items()
            )
            + "\n---\n",
            encoding="utf-8",
            newline="\n",
        )

    # Preserve direct source-heading pages and canonical spans, but do not count
    # editorial headings as searchable/browsable abbreviation records.
    index_documents = [doc for doc in index_documents if doc["id"] not in reference_heading_ids]
    result_documents = {collection: [doc for doc in docs if doc["id"] not in reference_heading_ids]
                        for collection, docs in result_documents.items()}
    for collection, docs in result_documents.items():
        write_json(STATIC_SEARCH_ROOT / collection / "documents.json", docs)
    manifest = {
        "schemaVersion": 2,
        "prototype": scope == "representative",
        "scope": scope,
        "indexNormalization": "Original CP437/control-byte baseline retained, with inherited manuscript country/town/library context and documented reading/metadata terms added. FlexSearch Charset.Default and forward tokenization; not exact melodic matching.",
        "searchIdMapping": "Collection-local numeric searchId maps index postings to result metadata; id and detailUrl retain canonical public identities.",
        "collections": [
            {
                "id": collection,
                **info,
                "indexUrl": f"{collection}/index.json",
                "documentsUrl": f"{collection}/documents.json",
                "documentCount": len(result_documents[collection]),
            }
            for collection, info in COLLECTIONS.items()
        ],
    }
    write_json(STATIC_SEARCH_ROOT / "manifest.json", manifest)
    write_json(INDEX_DOCUMENTS_PATH, {"schemaVersion": 1, "documents": index_documents})
    write_json(SITE_ROOT / "reports" / "chant-revision-c" / "COVERAGE.json", chant_reviews)

    manuscript_counts = {
        "records": sum(
            source_file.get("recordSummary", {}).get("recordCount", 0)
            for source_file in corpus["manuscriptFiles"]
        ),
        "standardHeads": sum(
            source_file.get("recordSummary", {}).get("standardRecordHeadCount", 0)
            for source_file in corpus["manuscriptFiles"]
        ),
        "referenceRows": sum(
            source_file.get("indexSummary", {}).get("entryCount", 0)
            for source_file in corpus["manuscriptFiles"]
        ),
    }
    warning_count = 0
    warning_report_path = SITE_ROOT / "reports" / "phase2" / "PARSER-WARNINGS.json"
    if warning_report_path.is_file():
        warning_count = json.loads(warning_report_path.read_text(encoding="utf-8"))["warningCount"]
    integration_report = [
        "# Full-corpus site integration report",
        "",
        "Generated by `python3 -B scripts/build_site_data.py --scope full`. No timestamp is included.",
        "",
        "## Published searchable units",
        "",
        f"- Manuscript database blocks: **{manuscript_counts['records']:,}** (including {manuscript_counts['standardHeads']:,} standard heads and one explicitly unheaded library-reference block).",
        f"- Searchable manuscript name/reference entries: **{len(result_documents['manuscript-reference-index']):,}**; canonical source rows: **{manuscript_counts['referenceRows']:,}**, including two preserved section headings excluded from search/browse.",
        f"- Humbert occasions: **{len(result_documents['humberts-antiphonal']):,}**.",
        f"- Rhymed-office entries: **{len(result_documents['rhymed-offices']):,}**.",
        f"- Static detail pages: **{len(selection):,}**; searchable documents: **{len(index_documents):,}** across four collection partitions.",
        f"- Converted source members represented: **{len(represented_source_members)}**.",
        "",
        "Every search result carries a source member and line span; each detail page includes archive/member, member SHA-256, byte offsets, and an escaped CP437 preview. The canonical source corpus retains the exact member bytes and record/marker offsets. The original `source-disks/` files are not copied to Hugo output.",
        "",
        "## Validation and limits",
        "",
        "- All IDs are checked for duplicates during generation; source spans are sliced from the loss-preserving corpus by byte offsets.",
        "- The Phase 2 audit disposition and parser-warning reports remain authoritative for archive coverage and the one unheaded block plus chant parent-token mismatches.",
        f"- Parser warnings carried forward: **{warning_count}** (23 expected: one unheaded record plus 22 chant parent-token mismatches).",
        "- Search-index gzip sizes and approved-budget results are in `SEARCH-ASSET-SIZES.md`; result metadata is measured there separately.",
        "- This site does not include the four LONGWRDS support members or any `texts-disks/` material.",
        "- Actual host compression, browser memory/latency, and keyboard/mobile/browser-console behavior still require manual validation before Checkpoint 4 is complete.",
        "- The project owner confirmed PIMS permission to publish by email on 30 October 2026. Final release/hosting approval remains separate; no unrestricted reuse license is inferred.",
        "",
    ]
    PHASE4_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    PHASE4_REPORT_PATH.write_text("\n".join(integration_report), encoding="utf-8", newline="\n")
    return index_documents, result_documents


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=CORPUS_PATH)
    parser.add_argument("--selection", type=Path, default=SELECTION_PATH)
    parser.add_argument("--scope", choices=("full", "representative"), default="full")
    args = parser.parse_args()
    corpus = json.loads(args.corpus.read_text(encoding="utf-8"))
    selection = (
        json.loads(args.selection.read_text(encoding="utf-8"))
        if args.scope == "representative"
        else full_selection(corpus)
    )
    index_documents, result_documents = build_site_data(
        corpus, selection, scope=args.scope
    )
    print(
        f"Prepared {len(index_documents)} {args.scope} records across "
        f"{sum(bool(docs) for docs in result_documents.values())} collections."
    )
    print(f"Search manifest: {STATIC_SEARCH_ROOT / 'manifest.json'}")
    print(f"Generated detail pages: {GENERATED_CONTENT_ROOT}")


if __name__ == "__main__":
    main()
