#!/usr/bin/env python3
"""Conservatively project documented LMLO manuscript markers into fields.

The source member and its original record span remain authoritative. This
module produces a display/search projection only; it does not rewrite source
bytes or infer meanings for unknown codes.
"""

from __future__ import annotations

import re
from typing import Any

import audit_sources
from interpret_manuscript_fields import enclosed, tag_content, metadata_details, inventory_details


SECTION_TYPES = {
    "0": "Common of Saints",
    "1": "General information",
    "2": "Kalendar",
    "3": "Temporale",
    "4": "Temporale and Sanctorale",
    "5": "Miscellaneous additions",
    "6": "Psalter, Ordo, or Ordinary of Mass",
    "8": "Sanctorale",
    "9": "Votive or Marian material",
}

MARGIN_MARKERS = {
    "C": "Common of Saints",
    "D": "Dedication feast",
    "R": "Great Rubric",
    "S": "Sanctorale",
    "T": "Temporale",
    "V": "Votive or Marian material",
    "K": "Kalendar",
    "P": "Psalter, Ordo, or Ordinary of Mass",
    "H": "Hymns",
    "+": "Office of the Dead",
}

INFORMATION_TAGS = {
    "u": ("Unverified information", "unverified information"),
    "s": ("Secondary-source information", "secondary source"),
    "i": ("Illumination / initial", "illumination"),
    "=": ("Liturgical information", "liturgical information"),
    "B": ("Bibliographic reference", "bibliography"),
    "f": ("Folio / page reference", "folio reference"),
    "6": ("Musical information", "musical information"),
    "4": ("Paleographical / codicological information", "paleography"),
    "2": ("Liturgical book information", "liturgical book"),
    "3": ("Photographic reproduction information", "photographic reproduction"),
    "5": ("Ecclesiastical Use", "ecclesiastical use"),
    "7": ("Historical / biographical information", "historical information"),
    "8": ("Poetic / literary information", "literary information"),
    "9": ("Language information", "language information"),
    "r": ("Rubric", "rubric"),
    "64": (
        "Musical / paleographical information",
        "musical paleography",
    ),
}

_LEVEL1 = re.compile(rb"^\|:([^\s]+)")
_SECTION = re.compile(r"^\[([^\]\r\n]+)\]\s*\|s(\d+)(?:\s|$)")
_HEAD = re.compile(
    rb"^\[:([^\]\r\n]+)\][\t ]*\|([.]+)([^\t ]+)[\t ]+\|s(\d+)[\t ]+\|?::([^\s]+)"
)
_BOOK_CODE = re.compile(r"(?<!\S)2\.([A-Za-z0-9.?+*-]+)")
_ORDER_CODE = re.compile(r"(?<!\S)2-([A-Za-z0-9.?+*-]+)")
_DIMENSIONS = re.compile(r"\b\d+\s*[x×]\s*\d+\b", re.IGNORECASE)
_FOLIOS = re.compile(r"\b\d+\s*(?:ff?\.?|folios?)\b", re.IGNORECASE)
_FOLIO_REFERENCE = re.compile(r"\(f\.?\s*([^)]+)\)", re.IGNORECASE)
_CENTURY = re.compile(r"(?<!\w)(\d{1,2})c(?!\w)", re.IGNORECASE)


def _physical_lines(data: bytes, first_line: int, first_byte: int) -> list[dict[str, Any]]:
    """Return line records with member-relative byte and line locations."""
    result: list[dict[str, Any]] = []
    start = 0
    line_number = first_line
    while start < len(data):
        end = start
        while end < len(data) and data[end] not in (0x0A, 0x0D):
            end += 1
        content_end = end
        if end < len(data) and data[end] == 0x0D and end + 1 < len(data) and data[end + 1] == 0x0A:
            end += 2
        elif end < len(data):
            end += 1
        result.append(
            {
                "line": line_number,
                "byte_start": first_byte + start,
                "byte_end_exclusive": first_byte + end,
                "content": data[start:content_end],
            }
        )
        start = end
        line_number += 1
    return result


def _logical_lines(physical: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Join only the documented ASCII-16/CRLF/ASCII-17 wrapped-line form."""
    logical: list[dict[str, Any]] = []
    for line in physical:
        content = line["content"]
        if (
            logical
            and logical[-1]["content"].rstrip(b" \t").endswith(b"\x10")
            and content.lstrip(b" \t").startswith(b"\x11")
        ):
            previous = logical[-1]
            previous_content = previous["content"].rstrip(b" \t")[:-1].rstrip(b" \t")
            continuation = content.lstrip(b" \t")[1:].lstrip(b" \t")
            previous["content"] = previous_content + b" " + continuation
            previous["line_end"] = line["line"]
            previous["byte_end_exclusive"] = line["byte_end_exclusive"]
            previous["source_lines"].append(line["line"])
            continue
        logical.append(
            {
                "line": line["line"],
                "line_end": line["line"],
                "byte_start": line["byte_start"],
                "byte_end_exclusive": line["byte_end_exclusive"],
                "content": content,
                "source_lines": [line["line"]],
            }
        )
    return logical


def _text(line: dict[str, Any]) -> str:
    return audit_sources.cp437_preview(line["content"])


def _section_type(marker: str) -> str:
    return SECTION_TYPES.get(marker[-1:], "Unspecified section")


def _tagged_field(text: str) -> dict[str, Any] | None:
    group = enclosed(text) if text.startswith("(") else None
    if group is None:
        return None
    body, end = group
    tagged = tag_content(body)
    if tagged is None or tagged[0] not in INFORMATION_TAGS:
        return None
    tag, value = tagged
    label, search_alias = INFORMATION_TAGS[tag]
    century_terms = [
        f"{_ordinal(int(century))} century"
        for century in _CENTURY.findall(value)
        if 1 <= int(century) <= 20
    ]
    return {
        "label": label,
        "value": value,
        "index_terms": text[end:].strip(),
        "marker": f"({tag}",
        "assessment": "unverified judgement" if tag == "u" else "secondary source" if tag == "s" else "source statement",
        "questioned": "?" in body,
        "reference": "CHAP-4.V2 §§403–405; HLIST.V2",
        "search_terms": " ".join([search_alias, *century_terms]),
    }


def _metadata_field(text: str) -> dict[str, Any]:
    tagged = _tagged_field(text)
    if tagged:
        return tagged

    bracket = enclosed(text) if text.startswith("[") else None
    if bracket:
        value = bracket[0].strip()
        suffix = text[bracket[1]:].strip()
        book_codes = _BOOK_CODE.findall(suffix)
        order_codes = _ORDER_CODE.findall(suffix)
        if book_codes:
            label = "Liturgical book type"
        elif _FOLIOS.search(value) or _DIMENSIONS.search(value):
            label = "Physical description"
        else:
            label = "Descriptive note"
        terms = ["liturgical book type"] if book_codes else (
            ["physical description"] if label == "Physical description" else []
        )
        return {
            "label": label,
            "value": value,
            "index_terms": suffix,
            "marker": "brackets",
            "assessment": "bracketed source statement; brackets can also contain neutral or editorial notes",
            "questioned": "?" in value,
            "reference": "CHAP-4.V2 §§403–405; CHAP-5.V2 §§517–518",
            "search_terms": " ".join(terms),
        }

    if text.startswith("R\t"):
        return {
            "label": "Great Rubric",
            "value": text[2:].strip(),
            "index_terms": "",
            "marker": "R",
            "search_terms": "great rubric rubric",
        }

    for pattern, label in ((r"^64\.", "Musical notation code"),
                           (r"^6[.:]", "Musical information code"),
                           (r"^3\.", "Photographic reproduction index"),
                           (r"^5[.:]", "Ecclesiastical Use code"),
                           (r"^2\.", "Liturgical book code")):
        if re.match(pattern, text):
            return {"label": label, "value": text, "index_terms": text,
                    "marker": "indexed-code", "search_terms": "",
                    "reference": "HLIST.V2; CHAP-5.V2 §520", "assessment": "literal indexed source code"}

    return {
        "label": "Record note",
        "value": text.strip(),
        "index_terms": "",
        "marker": "",
        "search_terms": "",
    }


def _entry(text: str, line: dict[str, Any], indentation: int) -> dict[str, Any]:
    value = text
    marker = ""
    marker_label = ""
    if indentation == 0:
        tab_marker = re.match(r"^([A-Z+])\t(.*)$", value)
        if tab_marker and tab_marker.group(1) in MARGIN_MARKERS:
            marker = tab_marker.group(1)
            marker_label = MARGIN_MARKERS[marker]
            value = tab_marker.group(2)
        else:
            dedication = re.match(r"^(D!)(?:\s+)(.*)$", value)
            if dedication:
                marker = "D!"
                marker_label = "Dedication feast; noteworthy marker"
                value = dedication.group(2)

    folio = _FOLIO_REFERENCE.search(value)
    tags = []
    if re.search(r"\(u(?:\s|\))", value):
        tags.append("unverified information")
    if re.search(r"\(s(?:\s|\))", value):
        tags.append("secondary source")
    if re.search(r"\(i(?:\s|\))", value):
        tags.append("illumination")
    if "6.0" in value:
        tags.append("reciting tone")
    if "64.squ" in value:
        tags.append("square notation")
    if re.search(r"(?<!\w)\.o(?:\s|$)", value):
        tags.append("within octave")

    search_terms = [marker_label, *tags]
    for century in _CENTURY.findall(value):
        number = int(century)
        if 1 <= number <= 20:
            search_terms.append(f"{_ordinal(number)} century")

    return {
        "text": value.strip(),
        **inventory_details(value.strip()),
        "source_line": line["line"],
        "source_line_end": line["line_end"],
        "source_lines": line["source_lines"],
        "source_byte_start": line["byte_start"],
        "source_byte_end_exclusive": line["byte_end_exclusive"],
        "indentation": indentation,
        "marker": marker,
        "marker_label": marker_label,
        "folio_reference": folio.group(1).strip() if folio else "",
        "questioned_note": bool(re.search(r"\[[^\]]*\?[^\]]*\]", value)),
        "search_terms": " ".join(term for term in search_terms if term),
    }


def _ordinal(number: int) -> str:
    words = {
        1: "first",
        2: "second",
        3: "third",
        4: "fourth",
        5: "fifth",
        6: "sixth",
        7: "seventh",
        8: "eighth",
        9: "ninth",
        10: "tenth",
        11: "eleventh",
        12: "twelfth",
        13: "thirteenth",
        14: "fourteenth",
        15: "fifteenth",
        16: "sixteenth",
        17: "seventeenth",
        18: "eighteenth",
        19: "nineteenth",
        20: "twentieth",
    }
    return words[number]


def _parse_head(line: dict[str, Any]) -> dict[str, Any] | None:
    match = _HEAD.match(line["content"])
    if not match:
        return None
    citation = match.group(1).decode("cp437").strip()
    marker_dots = match.group(2)
    indexed_call_number = (b"." * (len(marker_dots) - 1) + match.group(3)).decode("cp437")
    section_marker = match.group(4).decode("ascii")
    library_siglum = match.group(5).decode("cp437")
    readable = re.match(r"^(\S+)(?:\s+ms\s+(.+))?$", citation, re.IGNORECASE)
    return {
        "citation": citation,
        "library_siglum": readable.group(1) if readable else library_siglum,
        "readable_call_number": readable.group(2) if readable and readable.group(2) else "",
        "indexed_call_number": indexed_call_number,
        "indexed_section": section_marker,
        "indexed_library_siglum": library_siglum,
        "collective_description": bool(re.search(r"\bmisc[ .]+mss\b", citation, re.IGNORECASE)),
        "head_qualifications": ["extra bar before indexed library word retained in source"] if b"|::" in line["content"] else [],
        "source_line": line["line"],
        "source_byte_start": line["byte_start"],
        "source_byte_end_exclusive": line["byte_end_exclusive"],
    }


def _location_context(lines: list[dict[str, Any]], inherited: str | None) -> str | None:
    context = inherited
    for line in lines:
        match = _LEVEL1.match(line["content"])
        if match:
            context = match.group(1).decode("cp437")
    return context


def parse_record(
    raw_record: bytes,
    record: dict[str, Any],
    *,
    inherited_location: str | None = None,
    inherited_description: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], str | None]:
    """Parse one [EndRec]-delimited span and return it plus updated |: context."""
    physical = _physical_lines(raw_record, record["lineStart"], record["byteStart"])
    lines = _logical_lines(physical)
    head_line = next((line for line in lines if _parse_head(line)), None)
    head = _parse_head(head_line) if head_line else None
    context_lines = [line for line in lines if head_line is None or line["byte_start"] <= head_line["byte_start"]]
    location_context = _location_context(context_lines, inherited_location)

    if record.get("standardRecordHeadCount") != 1 or head is None:
        return (
            {
                "schema_version": 2,
                "status": "unheaded",
                "notice": "Unheaded source block. No manuscript identification is assigned.",
                "location_index": location_context or "",
                "general_information": [],
                "inventory_intro": [],
                "sections": [],
                "search_text": "unheaded source block",
            },
            location_context,
        )

    location_library, separator, location_fonds = (location_context or "").partition("_")
    identity = {
        **head,
        "location_index": location_context or "",
        "location_library_siglum": location_library if location_context else head["indexed_library_siglum"],
        "location_fonds": location_fonds if separator else "",
    }
    description = dict(inherited_description or {})
    # Copy before marking inheritance: previous records must remain stable.
    description = {key: {**value, "inherited": True} for key, value in description.items()}
    preamble = []
    for line in lines:
        if line["byte_start"] >= head_line["byte_start"]:
            break
        text = _text(line).strip()
        if not text:
            continue
        provenance = {"source_line": line["line"], "source_byte_start": line["byte_start"],
                      "source_byte_end_exclusive": line["byte_end_exclusive"], "inherited": False}
        country = re.match(r"^\(:([^)]*)\)", text)
        place = re.match(r"^\(P\s+(.+)\)$", text)
        town = re.match(r"^\(;\s*(.+)\)$", text)
        if country:
            description.clear()
            description["country"] = {"value": country[1], **provenance}
        elif town:
            description.pop("holding_institution", None)
            description["town"] = {"value": town[1], **provenance}
        elif place:
            description["holding_institution"] = {"value": place[1], **provenance}
        preamble.append({"text": text, **provenance})
    if inherited_location and location_context and inherited_location.split("_")[0] != location_context.split("_")[0]:
        if description.get("holding_institution", {}).get("inherited"):
            description.pop("holding_institution", None)
        if description.get("town", {}).get("inherited"):
            description.pop("town", None)
    identity["description_context"] = description

    general_information: list[dict[str, Any]] = []
    inventory_intro: list[dict[str, Any]] = []
    sections: list[dict[str, Any]] = []
    current_section: dict[str, Any] | None = None
    in_inventory = False
    search_terms: list[str] = []
    # Shared headings apply to every book in their scope, not only the record
    # whose byte span happens to contain the heading. Keep the raw span intact
    # and add the source-linked inherited context to the search projection.
    search_terms.extend(value["value"] for value in description.values())
    if identity["location_index"]:
        search_terms.append(identity["location_index"].replace("_", " "))

    for line in lines:
        content = line["content"]
        if not content.strip(b" \t") or content.strip(b" \t") == b"[EndRec]":
            continue
        if _parse_head(line) or _LEVEL1.match(content):
            continue
        if line["byte_start"] < head_line["byte_start"]:
            continue  # shared library/country context, not a manuscript description
        text = _text(line)
        if re.match(r"^\[inventory\]$", text.strip(), re.IGNORECASE):
            in_inventory = True
            continue

        section_match = _SECTION.match(text.strip())
        if section_match:
            marker = section_match.group(2)
            label = section_match.group(1).strip()
            section = {
                "label": label,
                "marker": marker,
                "section_type": _section_type(marker),
                "source_line": line["line"],
                "source_byte_start": line["byte_start"],
                "source_byte_end_exclusive": line["byte_end_exclusive"],
                "role": "information" if marker.endswith("1") else "contents",
                "fields": [],
                "entries": [],
            }
            sections.append(section)
            current_section = section
            if section["role"] == "contents":
                in_inventory = True
            continue

        if not in_inventory or (current_section is not None and current_section["role"] == "information"):
            field = _metadata_field(text.strip())
            field["details"] = metadata_details(field["value"] if field["label"] == "Physical description" else "", field["index_terms"])
            field.update(
                {
                    "source_line": line["line"],
                    "source_line_end": line["line_end"],
                    "source_lines": line["source_lines"],
                    "source_byte_start": line["byte_start"],
                    "source_byte_end_exclusive": line["byte_end_exclusive"],
                }
            )
            if current_section is not None and current_section["role"] == "information":
                current_section["fields"].append(field)
            else:
                general_information.append(field)
            if field["label"] in {"Liturgical book type", "Physical description"} or field["marker"] in {
                "(u",
                "(s",
                "(i",
                "(=",
                "(B",
                "(f",
                "(6",
                "(4",
                "(64",
            }:
                search_terms.append(field["search_terms"] or field["label"])
            continue

        indentation = len(content) - len(content.lstrip(b"\t"))
        entry = _entry(text.lstrip("\t"), line, indentation)
        if current_section is None:
            inventory_intro.append(entry)
        else:
            current_section["entries"].append(entry)
        if entry["marker"] in {"D!", "R"}:
            search_terms.append(entry["marker_label"])
        search_terms.append(entry["search_terms"])

    unique_terms = list(dict.fromkeys(term.strip() for term in search_terms if term and term.strip()))
    return (
        {
            "schema_version": 2,
            "status": "parsed" if sections or general_information or inventory_intro else "partial",
            "notice": "Best-effort structure from documented LMLO markers. Unrecognized wording is retained; consult the source passage for exact bytes and layout.",
            "identity": identity,
            "preamble": preamble,
            "general_information": general_information,
            "inventory_intro": inventory_intro,
            "sections": sections,
            "search_text": " ".join(unique_terms),
        },
        location_context,
    )


def parse_source_file(
    raw_member: bytes, records: list[dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Parse records in order so omitted repeated |: context can be inherited."""
    parsed: dict[str, dict[str, Any]] = {}
    location_context: str | None = None
    description_context: dict[str, Any] = {}
    for record in records:
        raw_record = raw_member[record["byteStart"] : record["byteEndExclusive"]]
        result, location_context = parse_record(
            raw_record, record, inherited_location=location_context,
            inherited_description=description_context,
        )
        if result.get("identity"):
            description_context = result["identity"]["description_context"]
        else:
            description_context = {}
            location_context = None
        parsed[record["id"]] = result
    return parsed
