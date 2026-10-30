#!/usr/bin/env python3
"""Build a conservative, reversible display projection for LMLO chant spans."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import audit_sources  # noqa: E402
import convert_source_data  # noqa: E402


NORMALIZED_FINAL = "h"
PITCH_TO_VOLPIANO = {
    "0": "g",
    "1": "h",
    "2": "j",
    "3": "k",
    "4": "l",
    "5": "m",
    "6": "n",
    "7": "o",
    "8": "p",
    "9": "q",
    "*": "e",
}


def _descends_from(node: dict[str, Any], ancestor_id: str, by_id: dict[str, dict[str, Any]]) -> bool:
    parent_id = node.get("parentId")
    while parent_id:
        if parent_id == ancestor_id:
            return True
        parent = by_id.get(parent_id)
        parent_id = parent.get("parentId") if parent else None
    return False


def _context_headers(
    node: dict[str, Any], by_id: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    ancestors: list[dict[str, Any]] = []
    parent_id = node.get("parentId")
    while parent_id:
        parent = by_id.get(parent_id)
        if parent is None:
            break
        if parent.get("nodeType") in ("occasion", "office", "service"):
            ancestors.append(
                {
                    "type": parent["nodeType"],
                    "token": parent.get("markerToken", ""),
                    "source_line": parent.get("lineNumber"),
                    "raw": parent.get("markerLinePreview", ""),
                }
            )
        parent_id = parent.get("parentId")
    ancestors.reverse()
    return ancestors


def _parse_text_line(line: str, source_line: int) -> dict[str, Any]:
    variant = ""
    content = line.strip()
    variant_match = re.search(r"/\s*\(v\s+([^)]*)\)\s*$", content)
    if variant_match:
        variant = variant_match.group(1).strip()
        content = content[: variant_match.start()].rstrip()
    else:
        content = re.sub(r"/\(\)\s*$", "", content).rstrip()

    segments: list[str] = []
    if content.startswith("/"):
        segments = [part.strip() for part in content[1:].split("/") if part.strip()]

    return {
        "source_line": source_line,
        "variant": variant,
        "segments": segments,
        "text": " / ".join(segments),
    }


def _pitch_syllable(code: str) -> dict[str, Any]:
    """Map documented numeric pitch symbols; leave unsupported symbols literal."""
    notes: list[dict[str, Any]] = []
    errors: list[str] = []
    ligature_breaks: list[int] = []
    ornaments: list[str] = []
    last_note: dict[str, Any] | None = None

    for symbol in code:
        if symbol in PITCH_TO_VOLPIANO:
            last_note = {
                "source_symbol": symbol,
                "volpiano": PITCH_TO_VOLPIANO[symbol],
                "flat": False,
            }
            notes.append(last_note)
        elif symbol == "=":
            if last_note is None:
                errors.append("repercussive marker without a preceding pitch")
            else:
                repeated = dict(last_note)
                repeated["source_symbol"] = f"={last_note['source_symbol']}"
                notes.append(repeated)
        elif symbol == "<":
            if last_note is None:
                errors.append("flat marker without a preceding pitch")
            else:
                last_note["flat"] = True
        elif symbol == "'":
            ligature_breaks.append(len(notes))
        elif symbol == ",":
            if last_note is None:
                errors.append("plica marker without a preceding pitch")
            else:
                ornaments.append("plica")
        elif symbol == "≈":
            if last_note is None:
                errors.append("quilisma marker without a preceding pitch")
            else:
                ornaments.append("quilisma")
        else:
            errors.append(f"unsupported pitch symbol {symbol!r}")

    return {
        "source": code,
        "notes": notes,
        "ligature_breaks": ligature_breaks,
        "ornaments": ornaments,
        "errors": errors,
    }


def _volpiano_syllable(parsed: dict[str, Any]) -> str:
    parts: list[str] = []
    breaks = set(parsed["ligature_breaks"])
    for index, note in enumerate(parsed["notes"]):
        if index in breaks:
            parts.append("-")
        if note["flat"]:
            # Keep the LMLO accidental visible without guessing a Volpiano
            # accidental glyph's staff position or the manuscript's final.
            parts.append("♭")
        parts.append(note["volpiano"])
    if len(parsed["notes"]) in breaks:
        parts.append("-")
    return "".join(parts)


def _parse_chantword(token: str, source_line: int) -> dict[str, Any] | None:
    token = token.strip()
    dot = token.find(".")
    if dot <= 0 or dot == len(token) - 1:
        return None

    word = token[:dot]
    encoded = token[dot + 1 :]
    trailing_markers = ""
    while encoded and encoded[-1] == ";":
        trailing_markers = encoded[-1] + trailing_markers
        encoded = encoded[:-1]
    syllable_codes = encoded.split(".")
    if not syllable_codes or any(not code for code in syllable_codes):
        return None

    syllables = [_pitch_syllable(code) for code in syllable_codes]
    errors = [error for syllable in syllables for error in syllable["errors"]]
    ornaments = list(dict.fromkeys(ornament for syllable in syllables for ornament in syllable["ornaments"]))
    return {
        "source_line": source_line,
        "text": word,
        "pitch_code": encoded,
        "syllable_count": len(syllables),
        "trailing_markers": trailing_markers,
        "volpiano": "--".join(_volpiano_syllable(syllable) for syllable in syllables)
        if not errors
        else "",
        "pitch_errors": errors,
        "unrendered_ornaments": ornaments,
    }


def _parse_main_chant_line(line: str, source_line: int) -> list[dict[str, Any]]:
    payload = line.strip()[1:]
    payload = re.sub(r"\\\(\)\s*$", "", payload).strip()
    chant_lines: list[dict[str, Any]] = []
    for segment in payload.split("\\"):
        segment = segment.strip()
        if not segment:
            continue
        tokens = segment.split()
        parsed_tokens = [
            (token, _parse_chantword(token, source_line)) for token in tokens
        ]
        words = [word for _token, word in parsed_tokens if word is not None]
        unparsed_tokens = [
            token
            for token, word in parsed_tokens
            if word is None and token not in ("^", ":", "$")
        ]
        chant_lines.append(
            {
                "source_line": source_line,
                "words": words,
                "volpiano": "---".join(word["volpiano"] for word in words)
                if words
                and all(word["volpiano"] for word in words)
                and not unparsed_tokens
                else "",
                "pitch_errors": [
                    {"word": word["text"], "error": error}
                    for word in words
                    for error in word["pitch_errors"]
                ],
                "unparsed_tokens": unparsed_tokens,
            }
        )
    return chant_lines


def _ancillary_payload(line: str, kind: str) -> str:
    payload = line.strip()[2:]
    if kind == "melodywords":
        return re.sub(r"\s*\.\(\)\s*$", "", payload).strip()
    if kind == "melismas":
        return re.sub(r"\s*#\(\)\s*$", "", payload).strip()
    return re.sub(r"`\(\)\s*$", "", payload).strip()


def _parse_melismas(payload: str) -> list[dict[str, Any]]:
    tokens = payload.split()
    result: list[dict[str, Any]] = []
    for index, token in enumerate(tokens):
        if not token.startswith("#"):
            continue
        value = token[1:]
        if re.fullmatch(r"[0-9*%><=!',.-]+", value):
            item: dict[str, Any] = {"pitch_code": value}
            if index + 1 < len(tokens) and tokens[index + 1].startswith("#"):
                word_match = re.fullmatch(r"#([^,]+),(\d+)\.(\d+)", tokens[index + 1])
                if word_match:
                    item["word"] = word_match.group(1)
                    item["syllable"] = int(word_match.group(2))
                    item["pitch_count"] = int(word_match.group(3))
            result.append(item)
    return result


def _parse_searchable_melody(payload: str) -> dict[str, Any]:
    tokens = payload.split()
    header = tokens[0] if tokens and tokens[0].startswith(".") else ""
    return {
        "header": header,
        "tokens": tokens[1:] if header else tokens,
    }


def parse_chant_record(
    raw_bytes: bytes,
    nodes: list[dict[str, Any]],
    record_id: str,
) -> dict[str, Any] | None:
    """Parse recognized chant layers beneath one office/occasion node.

    The CP437 preview and exact byte spans remain authoritative. This result is
    only an additional display projection; unrecognized lines are returned
    literally and never discarded from the source passage.
    """
    by_id = {node["id"]: node for node in nodes}
    record = by_id.get(record_id)
    if record is None:
        return None
    genre_nodes = [
        node
        for node in nodes
        if node.get("nodeType") == "genre-index" and _descends_from(node, record_id, by_id)
    ]
    genre_nodes.sort(key=lambda node: (node["scopeStartByte"], node["scopeEndByteExclusive"]))
    if not genre_nodes:
        return None

    entries: list[dict[str, Any]] = []
    search_terms: list[str] = []
    for genre_node in genre_nodes:
        chunk = raw_bytes[
            genre_node["scopeStartByte"] : genre_node["scopeEndByteExclusive"]
        ]
        entry: dict[str, Any] = {
            "genre_code": genre_node.get("markerToken", ""),
            "source_line": genre_node["scopeStartLine"],
            "source_line_end_exclusive": genre_node["scopeEndLineExclusive"],
            "header": genre_node.get("markerLinePreview", ""),
            "context_headers": _context_headers(genre_node, by_id),
            "text_lines": [],
            "chant_lines": [],
            "melodywords": [],
            "melismas": [],
            "searchable_melodies": [],
            "preserved_lines": [],
        }
        for local_line, _start, _end, content in convert_source_data.iter_byte_lines(chunk):
            source_line = genre_node["scopeStartLine"] + local_line - 1
            line = audit_sources.cp437_preview(content)
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("|"):
                continue
            if stripped.startswith("/"):
                parsed_text = _parse_text_line(stripped, source_line)
                entry["text_lines"].append(parsed_text)
                if parsed_text["text"]:
                    search_terms.append(parsed_text["text"])
                continue
            if stripped.startswith("\\."):
                payload = _ancillary_payload(stripped, "melodywords")
                entry["melodywords"].append(
                    {
                        "source_line": source_line,
                        "tokens": payload.split(),
                    }
                )
                continue
            if stripped.startswith("\\#"):
                payload = _ancillary_payload(stripped, "melismas")
                entry["melismas"].append(
                    {
                        "source_line": source_line,
                        "entries": _parse_melismas(payload),
                    }
                )
                continue
            if stripped.startswith("\\`"):
                payload = _ancillary_payload(stripped, "searchable_melody")
                entry["searchable_melodies"].append(
                    {
                        "source_line": source_line,
                        **_parse_searchable_melody(payload),
                    }
                )
                continue
            if stripped.startswith("\\"):
                parsed_lines = _parse_main_chant_line(stripped, source_line)
                entry["chant_lines"].extend(parsed_lines)
                for chant_line in parsed_lines:
                    search_terms.extend(word["text"] for word in chant_line["words"])
                continue
            entry["preserved_lines"].append(
                {"source_line": source_line, "text": stripped}
            )

        for chant_line in entry["chant_lines"]:
            chant_line["normalized_final"] = NORMALIZED_FINAL if chant_line["volpiano"] else ""
            if chant_line["volpiano"]:
                chant_line["volpiano"] = f"1---{chant_line['volpiano']}"
        entries.append(entry)

    unique_terms = list(dict.fromkeys(search_terms))
    return {
        "status": "parsed",
        "notice": (
            "Parsed text and notation are a reversible aid, not a replacement for the source. "
            "Codes not confidently interpreted remain literal below and in the source preview. "
            "Volpiano renders supported pitch contours; source articulations and some ornaments "
            "are not represented by this font projection. "
            "Volpiano uses an arbitrary normalized anchor: LMLO pitch 1 is placed at note h; "
            "it does not recover the manuscript's absolute pitch or opening clef."
        ),
        "normalization": {
            "type": "relative-transposition",
            "source_final": "not encoded as an absolute pitch",
            "lmlo_pitch_1_volpiano_note": NORMALIZED_FINAL,
            "lmlo_pitch_map": "0=g, 1=h, 2=j, 3=k, 4=l, 5=m, 6=n, 7=o, 8=p, 9=q; *=e",
            "unmapped_range_symbols": "% (fifth or more below the final), > (tenth or more above the final)",
            "volpiano_clef": "1--- (non-transposing treble clef; chosen only for display)",
        },
        "entries": entries,
        "search_text": " ".join(unique_terms),
    }
