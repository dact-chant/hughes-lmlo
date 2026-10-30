#!/usr/bin/env python3
"""Build the loss-preserving Phase 2 source-disk corpus."""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPOSITORY_ROOT = SCRIPT_DIR.parents[1]
SOURCE_ROOT = REPOSITORY_ROOT / "source-disks"
DATA_OUTPUT = REPOSITORY_ROOT / "site" / "data" / "phase2" / "source-corpus.json"
REPORT_ROOT = REPOSITORY_ROOT / "site" / "reports" / "phase2"

sys.path.insert(0, str(SCRIPT_DIR))
import audit_sources  # noqa: E402


END_RECORD = b"[EndRec]"
STANDARD_RECORD_HEAD = re.compile(rb"^\[:[^\r\n]*\|\.[^\s]+[^\r\n]*\|s1(?=[\t ]|$)")
BRACKET_COLON = re.compile(rb"^\[:([^\]\r\n]+)\]")
LEVEL1_MARKER = re.compile(rb"\|:([^\s\]\)]+)")
LEVEL2_MARKER = re.compile(rb"\|\.([^\s]+)")
SECTION_MARKER = re.compile(rb"\|s(\d+)(?=[\t ]|$)")
LOCATION_WORD = re.compile(rb"::([^\s]+)")
FILE_INDEX_MARKER = re.compile(rb"\|F_([^\s]+)")
DOT_INDEX_MARKER = re.compile(rb"\|\.([^\s]+)")
GENRE_INDEX_MARKER = re.compile(rb"\|g(\d+)(?=[^\d]|$)")

HUMBERT_ARCHIVE = "CHANTS/HUMBERTS.ANT/CH-D-ALL.ZIP"
RHYMED_ARCHIVE = "CHANTS/RHYMED.OFF/ROCHANTS.ZIP"


def iter_byte_lines(data: bytes):
    """Yield (1-based line number, start byte, end byte, content without EOL)."""
    start = 0
    line_number = 1
    offset = 0
    while offset < len(data):
        value = data[offset]
        if value == 0x0D or value == 0x0A:
            content_end = offset
            if value == 0x0D and offset + 1 < len(data) and data[offset + 1] == 0x0A:
                offset += 2
            else:
                offset += 1
            yield line_number, start, offset, data[start:content_end]
            start = offset
            line_number += 1
        else:
            offset += 1
    if start < len(data):
        yield line_number, start, len(data), data[start:]


def slug(value: str) -> str:
    result = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return result or "source"


def make_file_id(collection: str, member: str) -> str:
    return f"{slug(collection)}-{slug(Path(member).stem)}"


def check_root_safety(source_root: Path, *outputs: Path) -> None:
    for output in outputs:
        if output == source_root or source_root in output.parents:
            raise ValueError(f"Output must not be inside the read-only source root: {output}")


def selected_kind(archive: str, member: str) -> tuple[str, str, str] | None:
    """Return (collection, kind, disposition) for corpus members."""
    upper_member = member.upper()
    if archive.startswith("LMLO2/MSS-DATA/"):
        if upper_member == "MSS-0000.ASC":
            return "manuscript-reference-index", "reference-index", "parsed-reference-index"
        if upper_member.endswith(".34S"):
            return "manuscript-sources", "manuscript-data", "parsed-manuscript-data"
    if archive == HUMBERT_ARCHIVE:
        return "humberts-antiphonal", "chant-file", "parsed-humbert-chant"
    if archive == RHYMED_ARCHIVE:
        return "rhymed-offices", "chant-file", "parsed-rhymed-office"
    return None


def disposition_for(archive: str, member: str) -> tuple[str, str, str | None]:
    selected = selected_kind(archive, member)
    if selected:
        collection, _kind, status = selected
        return status, "Converted into the Phase 2 corpus.", make_file_id(collection, member)
    if archive.startswith("CHANTS/LONGWRDS/"):
        return (
            "retained-support-not-searchable",
            "Supplementary long-word/melisma files retained for later validation; not promoted to records.",
            None,
        )
    if "/PROGRAMS/" in f"/{archive}/":
        return "DOS-program-not-executed", "Legacy utility/software; not run or decompiled.", None
    if "/BOOK/" in f"/{archive}/" or archive.startswith("LMLO1/"):
        return "documentation-reference-not-ingested", "Book/help/reference material; not corpus records.", None
    return "other-reference-not-ingested", "Not part of the approved Phase 2 data collections.", None


def line_ending_counts(data: bytes) -> dict[str, int]:
    crlf = data.count(b"\r\n")
    cr = data.count(b"\r") - crlf
    lf = data.count(b"\n") - crlf
    return {"CRLF": crlf, "LF": lf, "CR": cr}


def source_file_metadata(
    *,
    source_id: str,
    collection: str,
    kind: str,
    archive_path: str,
    archive_hash: str,
    member_name: str,
    member_ordinal: int,
    data: bytes,
) -> dict[str, Any]:
    return {
        "id": source_id,
        "collection": collection,
        "kind": kind,
        "source": {
            "archive": archive_path,
            "archiveSha256": archive_hash,
            "member": member_name,
            "memberOrdinal": member_ordinal,
            "memberSha256": audit_sources.sha256(data),
            "byteLength": len(data),
        },
        "lineCount": sum(1 for _ in iter_byte_lines(data)),
        "lineEndings": line_ending_counts(data),
        "previewEncoding": "provisional CP437 display; raw bytes are authoritative",
        "rawBytesBase64": base64.b64encode(data).decode("ascii"),
        "previewText": audit_sources.cp437_preview(data),
    }


def extract_record_markers(chunk: bytes, first_line: int) -> dict[str, Any]:
    bracket_candidates: list[dict[str, Any]] = []
    level1: list[dict[str, Any]] = []
    level2: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    for local_line, _start, _end, content in iter_byte_lines(chunk):
        line_number = first_line + local_line - 1
        if content.startswith(b"[:"):
            bracket_candidates.append(
                {"lineNumber": line_number, "preview": audit_sources.cp437_preview(content)}
            )
        for match in LEVEL1_MARKER.finditer(content):
            level1.append(
                {
                    "lineNumber": line_number,
                    "token": audit_sources.cp437_preview(match.group(1)),
                }
            )
        for match in LEVEL2_MARKER.finditer(content):
            level2.append(
                {
                    "lineNumber": line_number,
                    "token": audit_sources.cp437_preview(match.group(1)),
                }
            )
        for match in SECTION_MARKER.finditer(content):
            sections.append(
                {"lineNumber": line_number, "number": match.group(1).decode("ascii")}
            )
    return {
        "bracketColonCandidates": bracket_candidates,
        "level1LocationMarkers": level1,
        "level2CallNumberMarkers": level2,
        "sectionMarkers": sections,
    }


def parse_manuscript_records(data: bytes, source_id: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    lines = list(iter_byte_lines(data))
    records: list[dict[str, Any]] = []
    cursor_byte = 0
    cursor_line = 1
    terminator_count = 0

    for line_number, _line_start, line_end, content in lines:
        if content.strip(b" \t") != END_RECORD:
            continue
        terminator_count += 1
        record_bytes = data[cursor_byte:line_end]
        record_lines = list(iter_byte_lines(record_bytes))
        standard_heads = [
            (cursor_line + local_number - 1, line_start, line_content)
            for local_number, line_start, _line_end, line_content in record_lines
            if STANDARD_RECORD_HEAD.match(line_content)
        ]
        head_metadata = None
        if standard_heads:
            head_line, _local_offset, head_content = standard_heads[0]
            level2 = LEVEL2_MARKER.search(head_content)
            location = LOCATION_WORD.search(head_content)
            head_metadata = {
                "lineNumber": head_line,
                "preview": audit_sources.cp437_preview(head_content),
                "candidateCallNumber": (
                    audit_sources.cp437_preview(level2.group(1)) if level2 else None
                ),
                "candidateIndexedLocation": (
                    audit_sources.cp437_preview(location.group(1)) if location else None
                ),
            }

        records.append(
            {
                "id": f"{source_id}-record-{terminator_count:04d}",
                "ordinal": terminator_count,
                "unitType": (
                    "indexed-source-record"
                    if len(standard_heads) == 1
                    else "record-without-standard-head"
                    if len(standard_heads) == 0
                    else "record-with-multiple-standard-heads"
                ),
                "standardRecordHeadCount": len(standard_heads),
                "recordHead": head_metadata,
                "byteStart": cursor_byte,
                "byteEndExclusive": line_end,
                "lineStart": cursor_line,
                "lineEndExclusive": line_number + 1,
                **extract_record_markers(record_bytes, cursor_line),
            }
        )
        cursor_byte = line_end
        cursor_line = line_number + 1

    trailing = data[cursor_byte:]
    summary = {
        "recordCount": len(records),
        "standardRecordHeadCount": sum(
            item["standardRecordHeadCount"] for item in records
        ),
        "recordsWithoutStandardHead": [
            item["id"] for item in records if item["standardRecordHeadCount"] == 0
        ],
        "recordsWithMultipleStandardHeads": [
            item["id"] for item in records if item["standardRecordHeadCount"] > 1
        ],
        "trailingUnframedBytes": len(trailing),
        "trailingUnframedBase64": base64.b64encode(trailing).decode("ascii"),
        "recordSpansCoverBytesThrough": cursor_byte,
        "sourceByteLength": len(data),
    }
    return records, summary


def parse_reference_index(data: bytes) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for line_number, start, end, content in iter_byte_lines(data):
        if not content:
            continue
        candidate = content.split(None, 1)[0]
        entries.append(
            {
                "ordinal": len(entries) + 1,
                "lineNumber": line_number,
                "byteStart": start,
                "byteEndExclusive": end,
                "candidateLookupTerm": audit_sources.cp437_preview(candidate),
            }
        )
    return entries, {
        "entryCount": len(entries),
        "lineCount": sum(1 for _ in iter_byte_lines(data)),
        "candidateTermRule": "first non-whitespace byte sequence on each nonblank line; tentative",
        "blankLineCount": sum(1 for _n, _s, _e, content in iter_byte_lines(data) if not content),
    }


def chant_events(data: bytes, file_id: str, collection: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    node_ordinal = 0
    source_end_line = sum(1 for _ in iter_byte_lines(data)) + 1
    for line_number, line_start, line_end, content in iter_byte_lines(data):
        matches: list[tuple[int, str, str, int, int]] = []
        for match in FILE_INDEX_MARKER.finditer(content):
            matches.append((match.start(), "file-section", match.group(1).decode("cp437"), 0, match.end(1)))
        for match in DOT_INDEX_MARKER.finditer(content):
            token = match.group(1).decode("cp437")
            if "=" in token:
                node_type, depth = "service", 2
            else:
                node_type = "office" if collection == "rhymed-offices" else "occasion"
                depth = 1
            matches.append((match.start(), node_type, token, depth, match.end(1)))
        for match in GENRE_INDEX_MARKER.finditer(content):
            matches.append((match.start(), "genre-index", match.group(1).decode("ascii"), 3, match.end(1)))

        for marker_offset, node_type, token, depth, token_end in sorted(matches):
            node_ordinal += 1
            events.append(
                {
                    "id": f"{file_id}-node-{node_ordinal:05d}",
                    "ordinal": node_ordinal,
                    "nodeType": node_type,
                    "depth": depth,
                    "markerToken": token,
                    "lineNumber": line_number,
                    "lineStartByte": line_start,
                    "lineEndByteExclusive": line_end,
                    "markerByteOffset": line_start + marker_offset,
                    "markerTokenByteEnd": line_start + token_end,
                    "markerLinePreview": audit_sources.cp437_preview(content),
                    "scopeStartByte": line_start,
                    "scopeStartLine": line_number,
                    "scopeEndByteExclusive": len(data),
                    "scopeEndLineExclusive": source_end_line,
                    "parentId": None,
                }
            )

    stack: list[dict[str, Any]] = []
    nodes_by_id: dict[str, dict[str, Any]] = {}
    for node in events:
        depth = node["depth"]
        while stack and stack[-1]["depth"] >= depth:
            closing = stack.pop()
            closing["scopeEndByteExclusive"] = node["scopeStartByte"]
            closing["scopeEndLineExclusive"] = node["scopeStartLine"]
        if stack:
            node["parentId"] = stack[-1]["id"]
        node["parentTokenMatches"] = None
        if node["nodeType"] == "service":
            parent = nodes_by_id.get(node["parentId"])
            service_base = node["markerToken"].split("=", 1)[0]
            node["serviceBaseToken"] = service_base
            node["serviceCode"] = node["markerToken"].split("=", 1)[1]
            if parent and parent["nodeType"] in ("office", "occasion"):
                node["parentTokenMatches"] = parent["markerToken"] == service_base
        nodes_by_id[node["id"]] = node
        stack.append(node)

    for node in stack:
        node["scopeEndByteExclusive"] = len(data)
        node["scopeEndLineExclusive"] = source_end_line
    return events


def build_source_inventory(source_root: Path) -> tuple[dict[str, Any], dict[str, bytes]]:
    archives: list[dict[str, Any]] = []
    dispositions: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    selected_payloads: dict[str, bytes] = {}

    for path in sorted(source_root.rglob("*")):
        if not path.is_file() or path.suffix.upper() == ".ZIP":
            continue
        payload = path.read_bytes()
        relative = path.relative_to(source_root).as_posix()
        candidates.append(
            {
                "name": path.name.upper(),
                "size": len(payload),
                "location": relative,
                "sha256": audit_sources.sha256(payload),
                "kind": "loose-file",
            }
        )
        suffix = path.suffix.upper()
        status = (
            "DOS-program-not-executed"
            if suffix in {".EXE", ".SAV", ".BAT"}
            else "documentation-or-disk-reference-not-ingested"
        )
        dispositions.append(
            {
                "kind": "loose-file",
                "path": relative,
                "byteLength": len(payload),
                "sha256": audit_sources.sha256(payload),
                "status": status,
                "reason": "Loose source-disk reference/software file; retained unchanged and not converted into corpus records.",
                "outputFileId": None,
            }
        )

    for archive_path in sorted(source_root.rglob("*.ZIP"), key=lambda item: item.as_posix().upper()):
        relative_archive = archive_path.relative_to(source_root).as_posix()
        archive_bytes = archive_path.read_bytes()
        archive_summary: dict[str, Any] = {
            "path": relative_archive,
            "sha256": audit_sources.sha256(archive_bytes),
            "byteLength": len(archive_bytes),
            "integrityError": None,
            "members": [],
        }
        with zipfile.ZipFile(archive_path) as archive:
            bad_member = archive.testzip()
            if bad_member:
                archive_summary["integrityError"] = f"CRC failure in {bad_member}"
            for ordinal, info in enumerate(archive.infolist(), 1):
                if info.is_dir():
                    continue
                payload = archive.read(info.filename)
                member_sha = audit_sources.sha256(payload)
                member_summary = {
                    "name": info.filename,
                    "ordinal": ordinal,
                    "byteLength": len(payload),
                    "compressedByteLength": info.compress_size,
                    "crc32": f"{info.CRC:08x}",
                    "sha256": member_sha,
                }
                archive_summary["members"].append(member_summary)
                candidates.append(
                    {
                        "name": Path(info.filename).name.upper(),
                        "size": len(payload),
                        "location": f"{relative_archive}!{info.filename}",
                        "sha256": member_sha,
                        "kind": "zip-member",
                    }
                )
                selected = selected_kind(relative_archive, info.filename)
                if selected:
                    collection, _kind, status = selected
                    source_id = make_file_id(collection, info.filename)
                    selected_payloads[source_id] = payload
                    reason = "Converted into the Phase 2 corpus."
                    output_id = source_id
                else:
                    status, reason, output_id = disposition_for(relative_archive, info.filename)
                dispositions.append(
                    {
                        "kind": "zip-member",
                        "archive": relative_archive,
                        "member": info.filename,
                        "memberOrdinal": ordinal,
                        "byteLength": len(payload),
                        "sha256": member_sha,
                        "status": status,
                        "reason": reason,
                        "outputFileId": output_id,
                    }
                )
        archive_summary["memberCount"] = len(archive_summary["members"])
        archive_summary["uncompressedByteLength"] = sum(
            item["byteLength"] for item in archive_summary["members"]
        )
        archives.append(archive_summary)

    checklist = audit_sources.reconcile_check_list(
        audit_sources.check_list_entries(source_root / "CHECK.LST"), candidates
    )
    archive_failures = [item for item in archives if item["integrityError"]]
    if archive_failures:
        raise ValueError(f"ZIP integrity failures found: {archive_failures}")
    return (
        {
            "archives": archives,
            "dispositions": dispositions,
            "candidates": candidates,
            "checkListReconciliation": checklist,
            "archiveCount": len(archives),
            "zipMemberCount": sum(item["memberCount"] for item in archives),
            "looseFileCount": sum(item["kind"] == "loose-file" for item in dispositions),
        },
        selected_payloads,
    )


def build_corpus(source_root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    inventory, payloads = build_source_inventory(source_root)
    archive_metadata = {item["path"]: item for item in inventory["archives"]}
    manuscripts: list[dict[str, Any]] = []
    chant_files: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    for disposition in inventory["dispositions"]:
        if disposition["kind"] != "zip-member" or not disposition["outputFileId"]:
            continue
        archive_path = disposition["archive"]
        member_name = disposition["member"]
        selected = selected_kind(archive_path, member_name)
        if selected is None:
            continue
        collection, kind, _status = selected
        source_id = disposition["outputFileId"]
        data = payloads[source_id]
        archive_info = archive_metadata[archive_path]
        member_info = next(item for item in archive_info["members"] if item["name"] == member_name)
        document = source_file_metadata(
            source_id=source_id,
            collection=collection,
            kind=kind,
            archive_path=archive_path,
            archive_hash=archive_info["sha256"],
            member_name=member_name,
            member_ordinal=member_info["ordinal"],
            data=data,
        )

        if collection == "manuscript-sources":
            records, summary = parse_manuscript_records(data, source_id)
            document["recordBoundary"] = "[EndRec] line; source-level database record, not asserted to be one physical manuscript"
            document["records"] = records
            document["recordSummary"] = summary
            if summary["recordsWithoutStandardHead"] or summary["recordsWithMultipleStandardHeads"]:
                warnings.append(
                    {
                        "sourceFileId": source_id,
                        "kind": "record-head-count",
                        "recordsWithoutStandardHead": summary["recordsWithoutStandardHead"],
                        "recordsWithMultipleStandardHeads": summary["recordsWithMultipleStandardHeads"],
                    }
                )
            manuscripts.append(document)
        elif collection == "manuscript-reference-index":
            entries, summary = parse_reference_index(data)
            document["indexPurpose"] = "Feast-name/reference file; exact display/search semantics remain to be reviewed."
            document["indexEntries"] = entries
            document["indexSummary"] = summary
            manuscripts.append(document)
        else:
            nodes = chant_events(data, source_id, collection)
            document["nodes"] = nodes
            document["nodeCounts"] = dict(Counter(item["nodeType"] for item in nodes))
            nodes_by_id = {item["id"]: item for item in nodes}
            service_mismatches = [
                {
                    "sourceFileId": source_id,
                    "nodeId": item["id"],
                    "lineNumber": item["lineNumber"],
                    "serviceMarker": item["markerToken"],
                    "serviceBaseToken": item["serviceBaseToken"],
                    "nearestParentId": item["parentId"],
                    "nearestParentToken": (
                        nodes_by_id[item["parentId"]]["markerToken"]
                        if item["parentId"] in nodes_by_id
                        else None
                    ),
                    "parentTokenMatches": item["parentTokenMatches"],
                }
                for item in nodes
                if item["nodeType"] == "service" and item["parentTokenMatches"] is False
            ]
            document["serviceParentTokenMismatchCount"] = len(service_mismatches)
            warnings.extend(service_mismatches)
            chant_files.append(document)

    manuscripts.sort(key=lambda item: item["source"]["member"].upper())
    chant_files.sort(key=lambda item: (item["collection"], item["source"]["member"].upper()))
    dispositions = inventory["dispositions"]
    disposition_counts = Counter(item["status"] for item in dispositions)
    record_count = sum(
        item.get("recordSummary", {}).get("recordCount", 0) for item in manuscripts
    )
    standard_head_count = sum(
        item.get("recordSummary", {}).get("standardRecordHeadCount", 0)
        for item in manuscripts
    )
    index_entry_count = sum(
        item.get("indexSummary", {}).get("entryCount", 0) for item in manuscripts
    )
    chant_node_counts: dict[str, Counter[str]] = {}
    for item in chant_files:
        total = chant_node_counts.setdefault(item["collection"], Counter())
        total.update(item["nodeCounts"])

    corpus = {
        "schemaVersion": 1,
        "dataset": {
            "title": "Andrew Hughes, Late Medieval Liturgical Offices: Sources and Chants",
            "phase": "source-disks",
            "scope": "LMLO2 manuscript data and the Humbert and rhymed-office chant files only",
            "previewPolicy": "CP437 is provisional for human-readable previews; raw bytes and byte offsets are authoritative.",
            "recordPolicy": "Preserve source structure and order; do not infer physical-manuscript identity from a database record block.",
        },
        "manuscriptFiles": manuscripts,
        "chantFiles": chant_files,
    }
    report = {
        "schemaVersion": 1,
        "sourceRoot": "source-disks",
        "zipArchiveCount": inventory["archiveCount"],
        "zipMemberCount": inventory["zipMemberCount"],
        "looseFileCount": inventory["looseFileCount"],
        "checkListReconciliation": inventory["checkListReconciliation"],
        "dispositionCounts": dict(sorted(disposition_counts.items())),
        "manuscriptDataFiles": sum(item["collection"] == "manuscript-sources" for item in manuscripts),
        "manuscriptRecordBlocks": record_count,
        "standardRecordHeads": standard_head_count,
        "referenceIndexFiles": sum(item["collection"] == "manuscript-reference-index" for item in manuscripts),
        "referenceIndexEntries": index_entry_count,
        "humbertFiles": sum(item["collection"] == "humberts-antiphonal" for item in chant_files),
        "rhymedOfficeFiles": sum(item["collection"] == "rhymed-offices" for item in chant_files),
        "chantNodeCounts": {
            collection: dict(sorted(counts.items()))
            for collection, counts in sorted(chant_node_counts.items())
        },
        "serviceParentTokenMismatchCount": sum(
            item.get("serviceParentTokenMismatchCount", 0) for item in chant_files
        ),
        "warnings": warnings,
    }
    return corpus, {"summary": report, "archives": inventory["archives"], "dispositions": dispositions}


def json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def make_report_markdown(report_bundle: dict[str, Any]) -> str:
    summary = report_bundle["summary"]
    checklist = summary["checkListReconciliation"]
    lines = [
        "# Phase 2 source-disk conversion report",
        "",
        "Generated by `python3 site/scripts/convert_source_data.py`. The corpus and report are deterministic; no timestamp is included.",
        "",
        "## Completeness",
        "",
        f"- ZIP archives scanned and CRC-tested: **{summary['zipArchiveCount']}**",
        f"- ZIP members with explicit dispositions: **{summary['zipMemberCount']}**",
        f"- Loose source files with explicit dispositions: **{summary['looseFileCount']}**",
        f"- `CHECK.LST` matches by name and byte size: **{checklist['matchedCount']} / {checklist['expectedCount']}**",
        f"- Converted manuscript database records: **{summary['manuscriptRecordBlocks']}** EndRec-delimited blocks",
        f"- Standard manuscript record heads (`[:... |. ... |s1`): **{summary['standardRecordHeads']}**",
        f"- Reference-index candidate rows: **{summary['referenceIndexEntries']}**",
        f"- Humbert source files: **{summary['humbertFiles']}**",
        f"- Rhymed-office source files: **{summary['rhymedOfficeFiles']}**",
        "",
        "The record-block count is a count of the electronic database boundaries, not a count of physical manuscripts. The handbook describes roughly 3,000 sources; ranges, multi-volume references, and reference-only blocks mean these totals are not directly interchangeable.",
        "",
        "## Chant structural markers",
        "",
        "| Collection | Marker type | Count |",
        "|---|---|---:|",
    ]
    for collection, node_counts in summary["chantNodeCounts"].items():
        for node_type, count in node_counts.items():
            lines.append(f"| `{collection}` | `{node_type}` | {count} |")
    lines.extend(
        [
            "",
            f"Service markers whose code prefix differs from the nearest office/occasion token: **{summary['serviceParentTokenMismatchCount']}**. They remain attached to their sequential parent and are individually listed in `PARSER-WARNINGS.json`; no automatic cross-link is inferred.",
            "",
            "## Member dispositions",
            "",
            "| Disposition | Count |",
            "|---|---:|",
        ]
    )
    for status, count in summary["dispositionCounts"].items():
        lines.append(f"| `{status}` | {count} |")
    lines.extend(
        [
            "",
            "All 80 ZIP members and all loose files are listed in `SOURCE-DISPOSITIONS.json`. The four LONGWRDS members are retained as support/validation inputs but are not searchable records. Book/help files are references, and DOS software was not executed or decompiled.",
            "",
            "## Preservation and known limitations",
            "",
            "- The complete original bytes of each converted source member are stored once as base64 in `site/data/phase2/source-corpus.json`; each database record and chant marker points into those bytes with byte and line spans.",
            "- A provisional CP437 preview is stored for inspection. It does not replace the source bytes, and no accents, formatting markers, line wraps, or chant notation are normalized away.",
            "- Manuscript records are delimited by `[EndRec]`. The standard header is recognized from the line beginning `[:` that also contains a level-2 `|.` marker and the exact level-3 `|s1` marker. One library-reference block in `MSS-P.34S` has no standard manuscript head and is preserved as such.",
            "- The candidate term in `MSS-0000.ASC` is only the first non-whitespace byte sequence on a line. It is not asserted to be a complete or normalized name parser.",
            "- Chant `|F_`, `|.`, and `|g` markers are represented as ordered hierarchical nodes. Service-token mismatches are flagged rather than resolved editorially.",
            "- Source archives are read directly; no source-disk archive or loose file was modified or extracted in place.",
            "",
            "## Outputs",
            "",
            "- `site/data/phase2/source-corpus.json`: canonical loss-preserving converted corpus and structural map.",
            "- `site/reports/phase2/SOURCE-DISPOSITIONS.json`: explicit disposition, size, and checksum for each archive member and loose file.",
            "- `site/reports/phase2/PARSER-WARNINGS.json`: individual unheaded manuscript block and chant parent-token mismatches for review.",
            "- `site/reports/phase2/CONVERSION-REPORT.md`: this summary and acceptance evidence.",
            "",
        ]
    )
    return "\n".join(lines)


def run(source_root: Path, data_output: Path, report_root: Path) -> dict[str, Any]:
    source_root = source_root.resolve()
    data_output = data_output.resolve()
    report_root = report_root.resolve()
    check_root_safety(source_root, data_output, report_root)
    corpus, report_bundle = build_corpus(source_root)
    summary = report_bundle["summary"]
    data_output.parent.mkdir(parents=True, exist_ok=True)
    report_root.mkdir(parents=True, exist_ok=True)
    data_output.write_bytes(json_bytes(corpus))
    (report_root / "SOURCE-DISPOSITIONS.json").write_bytes(
        json_bytes(
            {
                "schemaVersion": 1,
                "zipMembers": [item for item in report_bundle["dispositions"] if item["kind"] == "zip-member"],
                "looseFiles": [item for item in report_bundle["dispositions"] if item["kind"] == "loose-file"],
            }
        )
    )
    (report_root / "PARSER-WARNINGS.json").write_bytes(
        json_bytes(
            {
                "schemaVersion": 1,
                "warningCount": len(report_bundle["summary"]["warnings"]),
                "items": report_bundle["summary"]["warnings"],
            }
        )
    )
    (report_root / "CONVERSION-REPORT.md").write_text(
        make_report_markdown(report_bundle), encoding="utf-8", newline="\n"
    )
    print(
        f"Converted {summary['manuscriptRecordBlocks']} manuscript record blocks, "
        f"{summary['referenceIndexEntries']} index rows, and "
        f"{sum(sum(x.values()) for x in summary['chantNodeCounts'].values())} chant markers."
    )
    print(f"Corpus: {data_output}")
    print(f"Report: {report_root / 'CONVERSION-REPORT.md'}")
    return report_bundle


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=SOURCE_ROOT)
    parser.add_argument("--data-output", type=Path, default=DATA_OUTPUT)
    parser.add_argument("--report-root", type=Path, default=REPORT_ROOT)
    args = parser.parse_args()
    run(args.source_root, args.data_output, args.report_root)


if __name__ == "__main__":
    main()
