"""Classify source index rows without changing canonical row spans or IDs."""

import re

from interpret_manuscript_fields import enclosed
from reference_readings import expansion, calendar_fields


def reference_texts(text):
    """Extract explicit source ‘see’ instructions, not inferred name aliases."""
    references = []
    for group in re.finditer(r"\[([^\[\]]*)\]|\(([^()]*)\)", text):
        body = group[1] if group[1] is not None else group[2]
        match = re.search(r"\bsee(?:\s+also)?(?:\s+(.*)|$)", body, re.IGNORECASE)
        if match is None:
            continue
        target = (match[1] or "").strip()
        if not target:  # [see] Arnulf
            remainder = text[group.end():].strip().split()
            target = remainder[0] if remainder else ""
        if target:
            references.append(target)
    return list(dict.fromkeys(references))


def normalized_name(text):
    # Source compound names use .&. where a see-reference can spell ‘ & ’.
    return re.sub(r"[.\s]+", " ", text).strip()


def resolve_reference(target, rows, current_ordinal):
    candidates = [(ordinal, row) for ordinal, row in rows.items()
                  if row["role"] == "names" and ordinal != current_ordinal]
    exact = [(ordinal, row) for ordinal, row in candidates
             if normalized_name(row["lookup_term"]) == normalized_name(target)]
    method = "exact name"
    if not exact:
        # The source sometimes gives both an abbreviation and full name, e.g.
        # ‘see Hdrn Hadrian’. Accept only if every space-delimited term exists.
        tokens = target.split()
        alternatives = [(ordinal, row) for ordinal, row in candidates
                        if row["lookup_term"] in tokens]
        if len(tokens) > 1 and all(any(row["lookup_term"] == token for _, row in alternatives)
                                   for token in tokens):
            exact = alternatives
            method = "explicit alternative names"
    if not exact and re.fullmatch(r"[A-Z][a-z]{2,}", target):
        # ‘see Preiectus’ points to Preiectus.&.Amarinus in this source.
        # Only a whole named component of an explicit compound qualifies.
        # Never reinterpret alphabetic instructions like ‘I ... see J’ as
        # single-letter components of saint abbreviations such as Ph.&.J.
        exact = [(ordinal, row) for ordinal, row in candidates
                 if ".&." in row["lookup_term"] and normalized_name(target) in
                 [normalized_name(part) for part in row["lookup_term"].split(".&.")]]
        method = "component of compound entry"
    return {"text": target, "method": method if exact else "unresolved",
            "targets": [{"ordinal": ordinal, "title": row["title"],
                         "source_text": row["source_text"]} for ordinal, row in exact]}


def parse_source_file(raw, rows):
    section = "names"
    result = {}
    for row in rows:
        text = raw[row["byteStart"]:row["byteEndExclusive"]].decode("cp437").strip()
        group = enclosed(text) if text.startswith("[") else None
        heading = group is not None and group[1] == len(text)
        if heading:
            title = group[0].rstrip(":").strip()
            if "shortforms are no longer used" in title.lower():
                section = "obsolete"
            elif title.lower() == "other useful abbreviations":
                section = "reproduction"
            title = title[:1].upper() + title[1:]
            role = "heading"
            note = "Source section heading. This page preserves the original wording and provenance; the heading is excluded from browse and search results."
        else:
            title = row["candidateLookupTerm"]
            role = section
            note = ""
            if role == "obsolete":
                title += " — Obsolete shortform"
                note = "The source lists this entry among obsolete shortforms. Inventory links use the code as printed."
            elif role == "reproduction":
                title += " — Reproduction / collection code"
                note = "Reproduction / collection reference from the source's ‘other useful abbreviations’ section."
        result[row["ordinal"]] = {"role": role, "title": title, "note": note,
                                  "lookup_term": row["candidateLookupTerm"], "source_text": text,
                                  "expanded_name": expansion(text, row["candidateLookupTerm"], role),
                                  "calendar": calendar_fields(text) if role == "names" else []}
    for ordinal, row in result.items():
        row["references"] = [resolve_reference(target, result, ordinal)
                             for target in reference_texts(row["source_text"])
                             if row["role"] != "heading"]
    return result
