"""Readable titles from source-linked catalogue headings, not guessed sigla.

CHAP-5.V2 §§510–514 documents shared headings; HLIST.V2, Handlist C,
documents $ as Saint in place/library names. Original citations stay separate.
"""

import re
from typing import Any

from interpret_manuscript_fields import enclosed


def manuscript_title(parsed: dict[str, Any], fallback: str) -> str:
    identity = parsed.get("identity", {})
    if parsed.get("status") == "unheaded" or identity.get("collective_description"):
        return fallback
    place = identity.get("description_context", {}).get("holding_institution", {}).get("value", "")
    citation = identity.get("citation", "")
    siglum = identity.get("library_siglum", "")
    call_number = identity.get("readable_call_number", "")
    # Only replace a complete recognized citation prefix. Do not invent call
    # numbers from indexes or attach a town-only heading to an unknown library.
    if not place or not call_number or citation != f"{siglum} ms {call_number}":
        return fallback
    # Long/questioned headings can be explanatory paragraphs rather than names.
    # Balanced brace annotations may clarify the institution: retain them
    # verbatim, rather than suppressing the entire source-supplied name.
    if len(place) > 140 or any(char in place for char in "[]?\n") or "<0x" in place:
        return fallback
    i = 0
    while i < len(place):
        if place[i] == "{":
            group = enclosed(place, i)
            if group is None:
                return fallback
            i = group[1]
        elif place[i] == "}":
            return fallback
        else:
            i += 1
    town, separator, institution = place.partition(",")
    if town.isupper():
        town = town.title()
    place = town + (separator + institution if separator else "")
    place = re.sub(r"\$(?=[A-Za-zÀ-ž])", "St ", place)
    return f"{place} — MS. {call_number}"
