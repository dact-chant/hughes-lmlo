#!/usr/bin/env python3
"""Read-only Phase 1 audit of the LMLO source-disk archives.

The script reads ZIP members directly and writes a reproducible inventory and
three representative, byte-preserving samples. It never extracts into the
source-disk directories.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = REPOSITORY_ROOT / "source-disks"
OUTPUT_ROOT = REPOSITORY_ROOT / "site" / "reports" / "phase1"

SAMPLE_SPECS = (
    {
        "id": "manuscript-bregenz",
        "kind": "manuscript source excerpt",
        "archive": "LMLO2/MSS-DATA/MSS-ABCD.ZIP",
        "member": "MSS-ABCD.34S",
        "start": b"(:AUSTRIA) :A",
        "end": b"[EndRec]",
        "end_inclusive": True,
        "source_label": ":ABregM ms s.n.",
        "boundary_note": (
            "Begins at the country heading that provides context for the Bregenz "
            "entry; ends at its first explicit [EndRec] marker."
        ),
    },
    {
        "id": "humbert-advent-1",
        "kind": "Humbert's Antiphonal occasion excerpt",
        "archive": "CHANTS/HUMBERTS.ANT/CH-D-ALL.ZIP",
        "member": "CH-D-1.40",
        "start": b"[Adv.1]",
        "end": b"[Adv.2]",
        "end_inclusive": False,
        "source_label": "Advent, occasion Adv.1",
        "boundary_note": (
            "Begins at the displayed [Adv.1] occasion heading and stops before "
            "the next displayed [Adv.2] heading; this is a review excerpt, not "
            "yet a general-purpose boundary rule."
        ),
    },
    {
        "id": "rhymed-adalard",
        "kind": "rhymed office excerpt",
        "archive": "CHANTS/RHYMED.OFF/ROCHANTS.ZIP",
        "member": "CH-RO-A.V41",
        "start": b"\xaeTP0",
        "end": b"[X AN26 ANNA]",
        "end_inclusive": False,
        "source_label": "CH-A, office AD00 (Adalardus)",
        "boundary_note": (
            "Begins at the file's opening TP0 marker and stops before the next "
            "office display heading [X AN26 ANNA]. This preserves all of AD00 "
            "and the raw formatting bytes immediately preceding the next heading."
        ),
    },
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_list_entries(path: Path) -> list[dict[str, Any]]:
    """Parse the installed filename and uncompressed-size columns in CHECK.LST."""
    entries: list[dict[str, Any]] = []
    line_pattern = re.compile(r"^\s*(.*?)\s+(\d+)\s+\d{2}-\d{2}-\d{2}\s+")
    for line_number, line in enumerate(path.read_text(encoding="cp437").splitlines(), 1):
        match = line_pattern.match(line)
        if not match:
            continue
        fields = match.group(1).split()
        if len(fields) == 1:
            name = fields[0]
        elif len(fields) == 2 and "." not in fields[0]:
            name = f"{fields[0]}.{fields[1]}"
        else:
            # CHECK.LST contains a small number of already dotted names such as
            # KLIC.SAV, where the extension is part of the first field.
            name = " ".join(fields)
        entries.append(
            {
                "line": line_number,
                "name": name,
                "size": int(match.group(2)),
            }
        )
    return entries


def inventory_source(source_root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    archives: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []

    # Include installed loose files as candidates when reconciling CHECK.LST.
    for path in sorted(source_root.rglob("*")):
        if not path.is_file() or path.suffix.upper() == ".ZIP":
            continue
        data = path.read_bytes()
        candidates.append(
            {
                "name": path.name.upper(),
                "size": len(data),
                "location": path.relative_to(source_root).as_posix(),
                "sha256": sha256(data),
                "kind": "loose-file",
            }
        )

    for archive_path in sorted(source_root.rglob("*.ZIP"), key=lambda p: p.as_posix().upper()):
        archive_bytes = archive_path.read_bytes()
        archive_info: dict[str, Any] = {
            "path": archive_path.relative_to(source_root).as_posix(),
            "sha256": sha256(archive_bytes),
            "archiveBytes": len(archive_bytes),
            "members": [],
            "integrityError": None,
        }
        try:
            with zipfile.ZipFile(archive_path) as archive:
                bad_member = archive.testzip()
                if bad_member is not None:
                    archive_info["integrityError"] = f"CRC failure in {bad_member}"
                for info in sorted(archive.infolist(), key=lambda item: item.filename):
                    if info.is_dir():
                        continue
                    member_bytes = archive.read(info.filename)
                    member = {
                        "name": info.filename,
                        "size": len(member_bytes),
                        "compressedSize": info.compress_size,
                        "crc32": f"{info.CRC:08x}",
                        "sha256": sha256(member_bytes),
                    }
                    archive_info["members"].append(member)
                    candidates.append(
                        {
                            "name": Path(info.filename).name.upper(),
                            "size": len(member_bytes),
                            "location": (
                                archive_path.relative_to(source_root).as_posix()
                                + "!"
                                + info.filename
                            ),
                            "sha256": member["sha256"],
                            "kind": "zip-member",
                        }
                    )
        except (OSError, zipfile.BadZipFile, RuntimeError) as error:
            archive_info["integrityError"] = f"{type(error).__name__}: {error}"

        archive_info["memberCount"] = len(archive_info["members"])
        archive_info["uncompressedBytes"] = sum(
            item["size"] for item in archive_info["members"]
        )
        archives.append(archive_info)

    return archives, candidates


def cp437_preview(data: bytes) -> str:
    """Human-review preview; source bytes remain separately preserved exactly."""
    output: list[str] = []
    for value in data:
        if value == 0x0D:
            output.append("\r")
        elif value == 0x0A:
            output.append("\n")
        elif value == 0x09:
            output.append("\t")
        elif value in (0xAE, 0xAF):
            # These repeatedly bracket WordPerfect-style formatting commands in
            # chant files. Do not render them as ordinary CP437 punctuation.
            output.append(f"<0x{value:02X}>")
        elif value < 0x20 or value == 0x7F:
            output.append(f"<0x{value:02X}>")
        elif value >= 0x80:
            output.append(bytes([value]).decode("cp437"))
        else:
            output.append(chr(value))
    return "".join(output)


def sample_record(source_root: Path, spec: dict[str, Any]) -> dict[str, Any]:
    archive_path = source_root / spec["archive"]
    with zipfile.ZipFile(archive_path) as archive:
        data = archive.read(spec["member"])

    start = data.find(spec["start"])
    if start < 0:
        raise ValueError(f"Start anchor not found for {spec['id']}")
    end = data.find(spec["end"], start + len(spec["start"]))
    if end < 0:
        raise ValueError(f"End anchor not found for {spec['id']}")
    if spec["end_inclusive"]:
        end += len(spec["end"])
    excerpt = data[start:end]
    if not excerpt:
        raise ValueError(f"Empty sample for {spec['id']}")
    encoded_excerpt = base64.b64encode(excerpt).decode("ascii")
    if base64.b64decode(encoded_excerpt) != excerpt:
        raise AssertionError(f"Base64 round-trip failed for {spec['id']}")

    return {
        "id": spec["id"],
        "kind": spec["kind"],
        "source": {
            "archive": spec["archive"],
            "member": spec["member"],
            "memberSha256": sha256(data),
            "startOffset": start,
            "endOffsetExclusive": end,
            "sourceLabel": spec["source_label"],
            "boundaryNote": spec["boundary_note"],
        },
        "excerptBytes": len(excerpt),
        "crlfCount": excerpt.count(b"\r\n"),
        "markerByteCounts": {
            f"0x{byte:02X}": excerpt.count(bytes([byte]))
            for byte in (0x10, 0x11, 0xAE, 0xAF)
            if bytes([byte]) in excerpt
        },
        "rawBytesBase64": encoded_excerpt,
        "cp437Preview": cp437_preview(excerpt),
    }


def reconcile_check_list(
    expected: list[dict[str, Any]], candidates: list[dict[str, Any]]
) -> dict[str, Any]:
    by_name: dict[str, list[dict[str, Any]]] = {}
    for candidate in candidates:
        by_name.setdefault(candidate["name"], []).append(candidate)

    matched: list[dict[str, Any]] = []
    mismatches: list[dict[str, Any]] = []
    for entry in expected:
        possible = by_name.get(entry["name"].upper(), [])
        exact = [candidate for candidate in possible if candidate["size"] == entry["size"]]
        if exact:
            matched.append(
                {
                    **entry,
                    "locations": [candidate["location"] for candidate in exact],
                }
            )
        else:
            mismatches.append(
                {
                    **entry,
                    "sameNameCandidates": [
                        {"location": item["location"], "size": item["size"]}
                        for item in possible
                    ],
                }
            )
    return {
        "expectedCount": len(expected),
        "matchedCount": len(matched),
        "mismatchCount": len(mismatches),
        "matched": matched,
        "mismatches": mismatches,
    }


def write_json(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def build_report(
    archives: list[dict[str, Any]],
    reconciliation: dict[str, Any],
    samples: list[dict[str, Any]],
) -> str:
    archive_failures = [item for item in archives if item["integrityError"]]
    member_count = sum(item["memberCount"] for item in archives)
    uncompressed_bytes = sum(item["uncompressedBytes"] for item in archives)

    lines = [
        "# Phase 1 source-disk format audit",
        "",
        "Generated by `python3 site/scripts/audit_sources.py`. This report is "
        "deterministic; it contains no generation timestamp.",
        "",
        "## Archive inventory",
        "",
        f"- ZIP archives scanned: **{len(archives)}**",
        f"- ZIP members scanned: **{member_count}**",
        f"- Total uncompressed archive bytes: **{uncompressed_bytes:,}**",
        f"- Archive integrity failures: **{len(archive_failures)}**",
        f"- CHECK.LST entries matched by filename and uncompressed size: "
        f"**{reconciliation['matchedCount']} / {reconciliation['expectedCount']}**",
        "",
        "All inspection is read-only: members are read directly from ZIP files, "
        "not extracted into the source directories.",
        "",
        "## CHECK.LST reconciliation",
        "",
    ]
    if reconciliation["mismatches"]:
        lines.append("The following entries need review:")
        lines.append("")
        lines.append("| CHECK.LST name | Expected bytes | Candidates |")
        lines.append("|---|---:|---|")
        for mismatch in reconciliation["mismatches"]:
            candidates = ", ".join(
                f"`{item['location']}` ({item['size']} bytes)"
                for item in mismatch["sameNameCandidates"]
            ) or "none"
            lines.append(
                f"| `{mismatch['name']}` | {mismatch['size']} | {candidates} |"
            )
    else:
        lines.append(
            "Every listed CHECK.LST file matched a loose file or ZIP member by "
            "case-insensitive basename and uncompressed byte size."
        )

    if archive_failures:
        lines.extend(["", "Integrity failures:"])
        lines.extend(
            f"- `{item['path']}`: {item['integrityError']}" for item in archive_failures
        )

    lines.extend(
        [
            "",
            "## Representative samples",
            "",
            "Full, byte-preserving excerpts are in `representative-samples.json`. "
            "The JSON includes base64 source bytes, archive/member SHA-256, and an "
            "escaped CP437 preview. The preview is provisional; it is not a "
            "normalized transcription.",
            "",
            "| Sample | Archive member | Bytes | CRLF | Source boundary |",
            "|---|---|---:|---:|---|",
        ]
    )
    for sample in samples:
        source = sample["source"]
        lines.append(
            f"| `{sample['id']}` | `{source['archive']}!{source['member']}` "
            f"| {sample['excerptBytes']} | {sample['crlfCount']} "
            f"| {source['boundaryNote'].replace('|', '&#124;')} |"
        )

    lines.extend(
        [
            "",
            "## Encoding and structure observations",
            "",
            "- Source members use CRLF line endings. Preserve them in the raw-byte "
            "representation; any normalized line view must be derived and tested.",
            "- The manuscript sample contains bytes `0x10` and `0x11` around "
            "wrapped prose. Their semantics are not inferred here.",
            "- The chant samples repeatedly contain `0xAE`/`0xAF` around "
            "formatting/indexing tokens. The preview renders these bytes visibly "
            "instead of interpreting or deleting them.",
            "- CP437 is shown only as a provisional human-readable mapping for "
            "high bytes; it must be confirmed against the handbook and wider "
            "examples before it becomes a display-decoding rule.",
            "- The chant excerpts show distinct prose, encoded chant, melody, "
            "melisma, and pitch lines. The sample boundaries prove these examples "
            "only; they are not yet a complete parser for every source file.",
            "- No DOS executable was run or decompiled. The next step is review of "
            "these exact samples and any mismatches before generalizing parsers.",
            "",
            "## Output files",
            "",
            "- `source-inventory.json`: archive/member sizes, CRC values, SHA-256 "
            "checksums, integrity status, and CHECK.LST reconciliation.",
            "- `representative-samples.json`: reversible excerpts with source "
            "offsets and human-readable previews.",
            "- `FORMAT-AUDIT.md`: this summary.",
            "",
        ]
    )
    return "\n".join(lines)


def run(source_root: Path, output_root: Path) -> None:
    if output_root == source_root or source_root in output_root.parents:
        raise ValueError("Audit output must not be inside the read-only source root")
    check_list_path = source_root / "CHECK.LST"
    if not check_list_path.is_file():
        raise FileNotFoundError(f"Missing source inventory: {check_list_path}")

    archives, candidates = inventory_source(source_root)
    expected = check_list_entries(check_list_path)
    reconciliation = reconcile_check_list(expected, candidates)
    samples = [sample_record(source_root, spec) for spec in SAMPLE_SPECS]

    inventory = {
        "schemaVersion": 1,
        "scope": "source-disks",
        "zipArchiveCount": len(archives),
        "zipMemberCount": sum(item["memberCount"] for item in archives),
        "uncompressedArchiveBytes": sum(item["uncompressedBytes"] for item in archives),
        "archives": archives,
        "checkListReconciliation": reconciliation,
    }

    output_root.mkdir(parents=True, exist_ok=True)
    write_json(output_root / "source-inventory.json", inventory)
    write_json(output_root / "representative-samples.json", samples)
    (output_root / "FORMAT-AUDIT.md").write_text(
        build_report(archives, reconciliation, samples),
        encoding="utf-8",
        newline="\n",
    )

    print(f"ZIP archives: {inventory['zipArchiveCount']}")
    print(f"ZIP members: {inventory['zipMemberCount']}")
    print(
        "CHECK.LST matches: "
        f"{reconciliation['matchedCount']}/{reconciliation['expectedCount']}"
    )
    report_path = output_root / "FORMAT-AUDIT.md"
    try:
        report_label = report_path.relative_to(REPOSITORY_ROOT)
    except ValueError:
        report_label = report_path
    print(f"Report: {report_label}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-root",
        type=Path,
        default=SOURCE_ROOT,
        help="source-disks directory (read-only; defaults to this repository)",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=OUTPUT_ROOT,
        help="directory for generated audit files",
    )
    args = parser.parse_args()
    run(args.source_root.resolve(), args.output_root.resolve())


if __name__ == "__main__":
    main()
