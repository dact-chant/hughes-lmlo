"""Revision A: source-linked semantic structure, independent of musical rendering.

References: CHAP-2.V2 §208; CHAP-8.V2 §§804–805, 813, 823–827;
CHAP-9.V2 §§900–902; QRG.V2; HLIST.V2 (services/genres).
All byte offsets refer to the original member, never to cleaned strings.
"""

from __future__ import annotations

import re
from typing import Any

import audit_sources
from convert_source_data import iter_byte_lines

FORMAT = re.compile(rb"\xae([^\xae\xaf\r\n]*)\xaf")
KNOWN_FORMAT = re.compile(rb"(?:MDBO|MDNM|MDIT|TP0|PG|FL|PN|LD[ ]*|TS[0-9,C ]+|DA[a-z/]+)")
SERVICES = {"V": "Vespers", "W": "Second Vespers", "M": "Matins", "L": "Lauds",
            "C": "Compline", "P": "Prime", "T": "Terce", "S": "Sext", "N": "None"}
GENRES = {"E": "Gospel or other special canticle antiphon", "A": "Antiphon",
          "I": "Invitatory", "R": "Responsory", "V": "Responsory verse",
          "H": "Hymn", "D": "Dialogue", "O": "Prayer", "L": "Lesson"}
BLOCK_START = re.compile(r"^(?:/[0-9]*|\\(?:[.#`]|[0-9]+)?)(?=\s|[^a-zA-Z0-9])")
ENDINGS = {"text": re.compile(r"/\(([^()]*)\)\s*$"),
           "chantwords": re.compile(r"\\\(([^()]*)\)\s*$"),
           "melodywords": re.compile(r"\.\(([^()]*)\)\s*$"),
           "melismas": re.compile(r"#\(([^()]*)\)\s*$"),
           "searchable_melody": re.compile(r"`\(([^()]*)\)\s*$")}


def span(start: int, end: int, first: int, last: int) -> dict[str, int]:
    return {"byte_start": start, "byte_end_exclusive": end,
            "line_start": first, "line_end_exclusive": last + 1}


def clean_bytes(data: bytes, start: int, first: int) -> tuple[str, list[dict[str, Any]]]:
    """Remove only recognized typography; unknown codes remain explicit diagnostics."""
    events = []
    pieces = []
    cursor = 0
    for match in FORMAT.finditer(data):
        pieces.append(data[cursor:match.start()])
        known = bool(KNOWN_FORMAT.fullmatch(match[1]))
        events.append({"kind": "formatting" if known else "unknown_formatting",
                       "code": audit_sources.cp437_preview(match[1]),
                       "byte_start": start + match.start(),
                       "byte_end_exclusive": start + match.end(),
                       "line_start": first})
        if not known:
            pieces.append(match[0])
        cursor = match.end()
    pieces.append(data[cursor:])
    text = audit_sources.cp437_preview(b"".join(pieces))
    return text.strip(), events


def field(value: Any, source: dict[str, int], reference: str, status: str = "documented") -> dict[str, Any]:
    return {"value": value, "source": source, "status": status, "reference": reference}


def header_fields(header: str, source: dict[str, int]) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    match = re.search(r"(?<!\S)=([A-Z$?])([A-Za-z$?])(\d*)([^\s()]*)", header)
    if not match:
        return fields
    service, genre, number, suffix = match.groups()
    fields["service"] = field(service, source, "HLIST.V2: services/genres")
    fields["service_label"] = field(SERVICES.get(service, service), source, "HLIST.V2: services/genres")
    fields["genre"] = field(genre, source, "HLIST.V2: services/genres")
    fields["genre_label"] = field(GENRES.get(genre.upper(), genre), source, "HLIST.V2: services/genres")
    if number:
        fields["item_number"] = field(int(number), source, "APP-7-13.ASC: =sg[n]")
    fields["identifier"] = field(match[0].strip(), source, "CHAP-8.V2 §805")
    modal = re.search(r"\.([1-8])([a-gA-Gvt])$", suffix)
    if modal:
        fields["mode"] = field(int(modal[1]), source, "CHAP-8.V2 §804")
        if modal[2] in "vt":
            fields["conventional_tone_code"] = field(modal[2], source, "CHAP-8.V2 §804")
        else:
            fields["final"] = field(modal[2].upper(), source, "CHAP-8.V2 §804")
            fields["extended_range"] = field(modal[2].isupper(), source, "CHAP-8.V2 §804")
        suffix = suffix[:modal.start()]
    if suffix:
        fields["unexpanded_suffix"] = field(suffix, source, "Literal source code; expansion unverified", "unresolved")
    return fields


def reading_text(payload: str) -> tuple[str, list[dict[str, Any]]]:
    """A reading projection, not a modernized Latin edition or syllabification."""
    annotations = []
    words = []
    for index, token in enumerate(payload.split()):
        # Do not normalize names/indexes, chantword codes, or editorial comments.
        if re.fullmatch(r"[A-Za-z]+(?:\+[A-Za-z]+)*", token):
            if len(token) > 1 and token[-1].isupper():
                annotations.append({"type": "encoded_line_end", "word_index": index,
                                    "encoded": token, "reference": "CHAP-8.V2 §823"})
            if "+" in token:
                annotations.append({"type": "enclitic", "word_index": index,
                                    "encoded": token, "reference": "CHAP-8.V2 §813"})
            if token[0].isupper():
                annotations.append({"type": "initial_capital", "word_index": index,
                                    "encoded": token, "status": "not resolved as repetenda without context"})
            token = token[0] + token[1:].lower()
            token = token.replace("+", "")
        words.append(token)
    return " ".join(words), annotations


def block_kind(text: str) -> str:
    if text.startswith("\\."):
        return "melodywords"
    if text.startswith("\\#"):
        return "melismas"
    if text.startswith("\\`"):
        return "searchable_melody"
    if text.startswith("\\"):
        return "chantwords"
    if text.startswith("/"):
        return "text"
    if text.startswith("("):
        return "apparatus"
    if text.startswith("|"):
        return "header"
    return "uninterpreted"


def logical_blocks(data: bytes, start: int, first: int) -> list[dict[str, Any]]:
    """Keep a partition of the input, including blanks, unknowns and typography.

    Delimited blocks continue across physical lines until their closing delimiter.
    An intervening header/new data block is a recovery boundary, with a warning.
    Nested comments are not confused with the closing data delimiter.
    """
    blocks: list[dict[str, Any]] = []
    pending: dict[str, Any] | None = None

    def finish() -> None:
        nonlocal pending
        if pending is None:
            return
        body = " ".join(pending.pop("parts"))
        kind = pending["kind"]
        ending = ENDINGS.get(kind)
        match = ending.search(body) if ending else None
        pending["encoded"] = body
        pending["complete"] = bool(match) if ending else True
        pending["warnings"] = []
        if ending:
            if match:
                pending["closing_tag"] = match[1].strip()
                body = body[:match.start()].rstrip()
            else:
                pending["warnings"].append("unterminated_delimited_block")
            prefix = re.match(r"^(?:/[0-9]*|\\(?:[.#`]|[0-9]+)?)\s*", body)
            if prefix:
                marker = prefix[0].strip()
                number = re.search(r"\d+$", marker)
                if number:
                    pending["stanza"] = int(number[0])
                body = body[prefix.end():]
        pending["payload"] = body
        tag = pending.get("closing_tag", "")
        pending["role"] = "variant" if re.match(r"^v(?:\s|$)", tag) else kind
        if tag and pending["role"] != "variant":
            pending["warnings"].append("uninterpreted_closing_tag")
        if kind == "text":
            pending["reading"], pending["annotations"] = reading_text(body)
        # Recognize apparatus and long-word continuations structurally, but do
        # not remove or reconstruct them in the musical payload in Revision A.
        if kind == "chantwords":
            pending["continuations"] = [
                {"encoded": m[0], "continuation": m[1], "reference": "CHAP-8.V2 §826"}
                for m in re.finditer(r"#\(#([^()]*)\)\\", body)
            ]
            pending["inline_apparatus"] = [
                {"encoded": m[0], "content": m[1], "reference": "CHAP-8.V2 §827"}
                for m in re.finditer(r"(?<!#)\(([^()]*)\)\\", body)
            ]
        if kind == "apparatus":
            pending["content"] = body[1:-1] if body.endswith(")") else body
            pending["reference"] = "CHAP-8.V2 §827"
        if kind == "uninterpreted":
            pending["warnings"].append("uninterpreted_source_block")
        if any(event["kind"] == "unknown_formatting" for event in pending["formatting"]):
            pending["warnings"].append("unknown_formatting")
        blocks.append(pending)
        pending = None

    lines = list(iter_byte_lines(data))
    wrap_starts = set()
    wrap_ends = set()
    for index in range(len(lines) - 1):
        if lines[index][3].rstrip(b" \t").endswith(b"\x10") and lines[index + 1][3].lstrip(b" \t").startswith(b"\x11"):
            wrap_ends.add(index)
            wrap_starts.add(index + 1)
    for index, (number, local_start, local_end, content) in enumerate(lines):
        line = first + number - 1
        wraps = []
        for enabled, value in ((index in wrap_ends, 0x10), (index in wrap_starts, 0x11)):
            if enabled:
                offset = content.index(bytes([value]))
                wraps.append({"kind": "line_wrap", "code": f"0x{value:02X}",
                              "byte_start": start + local_start + offset,
                              "byte_end_exclusive": start + local_start + offset + 1,
                              "line_start": line, "reference": "QRG.V2: 0x10/0x11 wrap arrows"})
                # Equal-length replacement keeps subsequent format offsets valid.
                content = content[:offset] + b" " + content[offset + 1:]
        text, formatting = clean_bytes(content, start + local_start, line)
        formatting.extend(wraps)
        new_block = text.startswith("|") or bool(BLOCK_START.match(text))
        closes_pending = pending and pending["kind"] in ENDINGS and ENDINGS[pending["kind"]].fullmatch(text)
        if pending and new_block and not closes_pending:
            finish()
        if pending is None:
            pending = {"kind": block_kind(text) if text else ("formatting" if formatting else "blank"),
                       "source": span(start + local_start, start + local_end, line, line),
                       "parts": [], "formatting": []}
        pending["parts"].append(text)
        pending["formatting"].extend(formatting)
        pending["source"]["byte_end_exclusive"] = start + local_end
        pending["source"]["line_end_exclusive"] = line + 1
        kind = pending["kind"]
        joined = " ".join(pending["parts"])
        open_note = kind == "apparatus" and joined.count("(") > joined.count(")")
        if (kind not in ENDINGS and not open_note) or (kind in ENDINGS and ENDINGS[kind].search(text)):
            finish()
    finish()
    return blocks


def parse_structure(raw: bytes, nodes: list[dict[str, Any]], record_id: str) -> dict[str, Any]:
    """Add semantics without changing canonical nodes, source spans or URLs."""
    by_id = {node["id"]: node for node in nodes}
    record = by_id[record_id]
    selected = []
    for node in nodes:
        parent = node
        while parent is not None and parent["id"] != record_id:
            parent = by_id.get(parent.get("parentId"))
        if parent is not None:
            selected.append(node)
    selected.sort(key=lambda n: (n["scopeStartByte"], n["ordinal"]))
    units = []
    for index, node in enumerate(selected):
        start = node["scopeStartByte"]
        end = selected[index + 1]["scopeStartByte"] if index + 1 < len(selected) else record["scopeEndByteExclusive"]
        first = node["scopeStartLine"]
        blocks = logical_blocks(raw[start:end], start, first)
        header = blocks[0]["encoded"] if blocks else ""
        scope = span(start, node["scopeEndByteExclusive"], first, node["scopeEndLineExclusive"] - 1)
        fields = header_fields(header, blocks[0]["source"]) if blocks else {}
        role = node["nodeType"]
        if role == "genre-index":
            # g1/g2 are information/name blocks only in their documented
            # office/occasion context, not simply because the token ends in 1/2.
            parent = by_id.get(node.get("parentId"), {})
            if parent.get("nodeType") in ("office", "occasion") and node["markerToken"] in ("1", "2") and not fields:
                role = "information" if node["markerToken"] == "1" else "proper_names"
            else:
                role = "chant" if fields or any(b["kind"] == "chantwords" for b in blocks) else "unresolved_item"
        unit: dict[str, Any] = {"id": node["id"], "parent_id": node.get("parentId"),
                                "role": role, "code": node["markerToken"], "source": scope,
                                "header": header, "fields": fields, "blocks": blocks,
                                "warnings": [],
                                "reference": "CHAP-9.V2 §§900–902"}
        if role == "service":
            code = node["markerToken"].split("=", 1)[-1]
            unit["fields"]["service"] = field(code, blocks[0]["source"], "CHAP-9.V2 §902")
            unit["label"] = SERVICES.get(code, code)
            if node.get("parentTokenMatches") is False:
                unit["warnings"].append("service_parent_token_mismatch")
        elif role in ("occasion", "office"):
            unit["label"] = node["markerToken"]
            if node["markerToken"] == '"O"s':
                unit["label"] = "O antiphons"
                unit["fields"]["label"] = field("O antiphons", blocks[0]["source"],
                                                "Occasion code and seven O-antiphon incipits", "contextual")
        if role == "chant":
            main = next((b for b in blocks if b["kind"] == "text" and b["role"] != "variant"), None)
            if main:
                # The whole first text is available; no automatic proper-name
                # capitalization or invented modern incipit authority is used.
                unit["label"] = " ".join(main["reading"].split()[:6])
                unit["text"] = [b for b in blocks if b["kind"] == "text"]
            if fields.get("service", {}).get("value") in ("V", "W") and fields.get("genre", {}).get("value") == "E":
                unit["fields"]["canticle_context"] = field("Magnificat", blocks[0]["source"],
                                                            "HLIST.V2: E; Vespers context", "contextual")
        # Preamble notes belong to this unit, not to its first child chant.
        unit["notes"] = [b for b in blocks if b["kind"] == "apparatus"]
        for note in unit["notes"]:
            syllables = re.fullmatch(r"(68!)\s+(\w+)\s+(\d+)-syll\. plus (\w+)", note["content"])
            if syllables:
                note["syllabification"] = {
                    "encoded_code": syllables[1], "word": syllables[2],
                    "reported_syllables": int(syllables[3]), "additional_enclitic": syllables[4],
                    "status": "explicit note text; code 68! not expanded",
                }
        unit["metadata"] = []
        for block in blocks:
            text = block["encoded"]
            for match in re.finditer(r"\(K\s+([^)]*)\)", text):
                unit["metadata"].append({"type": "calendar_code", **field(match[1], block["source"], "QRG.V2: (K")})
            if block["kind"] == "header" and re.search(r"(?<!\S)\.f(?=\s|$)", text):
                unit["metadata"].append({"type": "qualifier", **field("ferial", block["source"], "QRG.V2: .f")})
            folio = re.search(r"\(f\.([^\s)]+)([^)]*)\)", text)
            if folio:
                unit["metadata"].append({"type": "folio", **field(folio[1], block["source"], "QRG.V2: (f"),
                                         "location_note": folio[2].strip()})
            if "▌" in text or "<0x" in text:
                block["warnings"].append("unresolved_source_marker")
        units.append(unit)
    semantic_by_id = {unit["id"]: unit for unit in units}
    for unit in units:
        unit["children"] = [child["id"] for child in units if child["parent_id"] == unit["id"]]
        inherited = []
        inherited_fields = {}
        parent = semantic_by_id.get(unit["parent_id"])
        while parent:
            if parent["metadata"]:
                inherited.append({"from_id": parent["id"], "metadata": parent["metadata"]})
            if parent["role"] == "service" and "service" not in inherited_fields:
                inherited_fields["service"] = {"from_id": parent["id"], **parent["fields"]["service"]}
            parent = semantic_by_id.get(parent["parent_id"])
        unit["inherited_metadata"] = inherited
        unit["inherited_fields"] = inherited_fields
        explicit = unit["fields"].get("service")
        contextual = inherited_fields.get("service")
        if explicit and contextual and explicit["value"] != contextual["value"]:
            unit["warnings"].append("header_service_conflicts_with_parent")
    context = []
    parent = by_id.get(record.get("parentId"))
    while parent:
        content = raw[parent["lineStartByte"]:parent["lineEndByteExclusive"]].rstrip(b"\r\n")
        header, _events = clean_bytes(content, parent["lineStartByte"], parent["lineNumber"])
        context.append({"id": parent["id"], "role": parent["nodeType"],
                        "code": parent["markerToken"], "header": header,
                        "source": span(parent["lineStartByte"], parent["lineEndByteExclusive"],
                                       parent["lineNumber"], parent["lineNumber"])})
        parent = by_id.get(parent.get("parentId"))
    context.reverse()
    blocks = [block for unit in units for block in unit["blocks"]]
    cursor = record["scopeStartByte"]
    for block in blocks:
        if block["source"]["byte_start"] != cursor:
            raise ValueError(f"Noncontiguous source coverage in {record_id}")
        cursor = block["source"]["byte_end_exclusive"]
    if cursor != record["scopeEndByteExclusive"]:
        raise ValueError(f"Incomplete source coverage in {record_id}")
    return {"schema_version": 1, "revision": "A", "record_id": record_id,
            "music_status": "not interpreted by this structural model; Revision B pending",
            "context": context, "units": units,
            "coverage": {"byte_start": record["scopeStartByte"],
                         "byte_end_exclusive": record["scopeEndByteExclusive"],
                         "contiguous": True,
                         "uninterpreted_blocks": sum(b["kind"] == "uninterpreted" for b in blocks),
                         "block_count": sum(len(unit["blocks"]) for unit in units),
                         "warnings": sum(len(unit["warnings"]) for unit in units)
                         + sum(len(block["warnings"]) for block in blocks)}}
