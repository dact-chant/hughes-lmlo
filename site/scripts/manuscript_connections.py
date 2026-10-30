"""Exact, source-backed index-to-inventory connections (not saint resolution)."""

from collections import defaultdict
from typing import Any

from interpret_manuscript_fields import enclosed
from manuscript_titles import manuscript_title


def index_tokens(text: str) -> list[str]:
    """Keep literal whitespace-delimited terms outside notes and quotations.

    Do not follow [see ...], infer aliases from prose, strip code punctuation,
    split slash-separated feasts, or use calendar dates as identity keys.
    """
    plain = []
    i = 0
    while i < len(text):
        char = text[i]
        if char in "([{":
            group = enclosed(text, i)
            if group is None:
                break  # malformed notes cannot supply identity terms
            plain.append(" ")
            i = group[1]
        elif char == '"':
            end = text.find('"', i + 1)
            if end < 0:
                break
            plain.append(" ")
            i = end + 1
        else:
            plain.append(char)
            i += 1
    return list(dict.fromkeys("".join(plain).split()))


def inventory_index(parsed_records: dict[str, dict[str, Any]],
                    selected_ids: set[str]) -> dict[str, list[dict[str, Any]]]:
    """Group exact leading inventory codes, retaining record and source order."""
    by_code = defaultdict(list)
    for record_id, parsed in parsed_records.items():
        if record_id not in selected_ids or parsed.get("status") == "unheaded":
            continue
        identity = parsed["identity"]
        entries = parsed["inventory_intro"] + [entry for section in parsed["sections"]
                                                for entry in section["entries"]]
        for entry in entries:
            code = entry.get("occasion_code", "")
            if not code:
                continue
            by_code[code].append({
                "record_id": record_id,
                "title": manuscript_title(parsed, identity["citation"]),
                "citation": identity["citation"],
                "url": f"records/manuscript-sources/{record_id}/#ms-entry-{entry['source_byte_start']}",
                "code": code,
                "text": entry["text"],
                "source_line": entry["source_line"],
                "source_byte_start": entry["source_byte_start"],
                "source_byte_end_exclusive": entry["source_byte_end_exclusive"],
            })
    return dict(by_code)


def connections(text: str, by_code: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    codes = [token for token in index_tokens(text) if token in by_code]
    records = {}
    for code in codes:
        for match in by_code[code]:
            record_id = match["record_id"]
            record = records.setdefault(record_id, {
                "record_id": record_id, "title": match["title"],
                "citation": match["citation"], "matches": [],
            })
            record["matches"].append({key: value for key, value in match.items()
                                      if key not in ("record_id", "title", "citation")})
    for record in records.values():
        record["matches"].sort(key=lambda match: match["source_byte_start"])
    return {"codes": codes, "records": list(records.values())}
