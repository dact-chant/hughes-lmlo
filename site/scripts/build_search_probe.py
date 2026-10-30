#!/usr/bin/env python3
"""Build approved-baseline search documents for measuring FlexSearch.

The search projection uses the accepted initial Phase 3 baseline. It removes
DOS control/format delimiter bytes as whitespace and otherwise retains
CP437-decoded source characters, punctuation, codes, and notation. Exact
musical-symbol/pitch behavior still requires dedicated tests.
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPOSITORY_ROOT = SCRIPT_DIR.parents[1]
DEFAULT_CORPUS = REPOSITORY_ROOT / "site" / "data" / "phase2" / "source-corpus.json"


def candidate_search_text(raw: bytes) -> str:
    chars: list[str] = []
    for value in raw:
        if value < 0x20 or value == 0x7F or value in (0xAE, 0xAF):
            chars.append(" ")
        elif value >= 0x80:
            chars.append(bytes([value]).decode("cp437"))
        else:
            chars.append(chr(value))
    return re.sub(r"\s+", " ", "".join(chars)).strip()


def span_text(raw: bytes, start: int, end: int) -> str:
    return candidate_search_text(raw[start:end])


def build_documents(corpus: dict[str, Any]) -> list[dict[str, Any]]:
    documents: list[dict[str, Any]] = []

    for source_file in corpus["manuscriptFiles"]:
        raw = base64.b64decode(source_file["rawBytesBase64"], validate=True)
        source = source_file["source"]
        if source_file["kind"] == "manuscript-data":
            for record in source_file["records"]:
                text = span_text(raw, record["byteStart"], record["byteEndExclusive"])
                documents.append(
                    {
                        "id": record["id"],
                        "collection": "manuscript-sources",
                        "kind": record["unitType"],
                        "sourceFileId": source_file["id"],
                        "source": {
                            "archive": source["archive"],
                            "member": source["member"],
                            "byteStart": record["byteStart"],
                            "byteEndExclusive": record["byteEndExclusive"],
                            "lineStart": record["lineStart"],
                            "lineEndExclusive": record["lineEndExclusive"],
                        },
                        "text": text,
                    }
                )
        elif source_file["kind"] == "reference-index":
            for row in source_file["indexEntries"]:
                text = span_text(raw, row["byteStart"], row["byteEndExclusive"])
                documents.append(
                    {
                        "id": f"{source_file['id']}-row-{row['ordinal']:04d}",
                        "collection": "manuscript-reference-index",
                        "kind": "reference-index-row",
                        "sourceFileId": source_file["id"],
                        "source": {
                            "archive": source["archive"],
                            "member": source["member"],
                            "byteStart": row["byteStart"],
                            "byteEndExclusive": row["byteEndExclusive"],
                            "lineStart": row["lineNumber"],
                            "lineEndExclusive": row["lineNumber"] + 1,
                        },
                        "text": text,
                    }
                )

    for source_file in corpus["chantFiles"]:
        raw = base64.b64decode(source_file["rawBytesBase64"], validate=True)
        source = source_file["source"]
        nodes = {node["id"]: node for node in source_file["nodes"]}
        for node in source_file["nodes"]:
            if node["nodeType"] not in ("office", "occasion"):
                continue
            ancestor_tokens: list[str] = []
            parent_id = node["parentId"]
            while parent_id:
                parent = nodes[parent_id]
                ancestor_tokens.append(parent["markerToken"])
                parent_id = parent["parentId"]
            context = " ".join(reversed(ancestor_tokens))
            body = span_text(raw, node["scopeStartByte"], node["scopeEndByteExclusive"])
            text = " ".join(part for part in (context, node["markerToken"], body) if part)
            documents.append(
                {
                    "id": node["id"],
                    "collection": source_file["collection"],
                    "kind": node["nodeType"],
                    "sourceFileId": source_file["id"],
                    "source": {
                        "archive": source["archive"],
                        "member": source["member"],
                        "byteStart": node["scopeStartByte"],
                        "byteEndExclusive": node["scopeEndByteExclusive"],
                        "lineStart": node["scopeStartLine"],
                        "lineEndExclusive": node["scopeEndLineExclusive"],
                    },
                    "text": text,
                }
            )

    return documents


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--output", type=Path, help="write JSON here instead of stdout")
    args = parser.parse_args()
    corpus = json.loads(args.corpus.read_text(encoding="utf-8"))
    result = {
        "schemaVersion": 1,
        "normalization": "approved Phase 3 baseline: CP437; C0/DEL/0xAE/0xAF become spaces; punctuation, accents, and notation retained",
        "documents": build_documents(corpus),
    }
    rendered = json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(rendered)


if __name__ == "__main__":
    main()
