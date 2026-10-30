"""Documented manuscript field interpretations; original strings remain separate.

CHAP-4.V2 §§403–406; CHAP-5.V2 §§507–525; HLIST.V2; QRG.V2;
APPNDCS2.ZIP!LIT-YEAR.ASC. No saint identification or date precision is guessed.
"""

import re

BOOKS = {"A": "Antiphonal", "B": "Breviary", "G": "Gradual", "M": "Missal",
         "H": "Hymnal", "NB": "Noted Breviary", "NM": "Noted Missal",
         "P": "Psalter", "Ordinal": "Ordinal", "misc": "Miscellany"}
ORDER = {"K": "Kalendar", "P": "Psalter", "T": "Temporale", "S": "Sanctorale",
         "C": "Common of Saints", "V": "Votive or Marian material"}
OCCASIONS = {"Adv": "Advent", "Nat": "Nativity", "Epi": "Epiphany", "XL": "Lent",
             "LXX": "Septuagesima", "LX": "Sexagesima", "L": "Quinquagesima",
             "Pas": "Easter", "Asc": "Ascension", "Tri": "Trinity",
             "X.CX": "Corpus Christi", "BVM.Pu": "Purification of the Blessed Virgin Mary"}
TAGS = {"f": "Folio / page reference", "K": "Calendar code or comment", "B": "Bibliographic reference",
        "h": "Reference code (literal)", "u": "Unverified information", "s": "Secondary-source information",
        "i": "Illumination / initial", "r": "Rubric", "=": "Liturgical information"}


def enclosed(text, opening=0):
    """Return balanced delimiter content and closing offset, or None.

    Nested parentheses/brackets/braces remain in the content. A mismatch is
    retained as unparsed material, not treated as an indexed suffix.
    """
    pairs = {"(": ")", "[": "]", "{": "}"}
    if opening >= len(text) or text[opening] not in pairs:
        return None
    stack = []
    quoted = False
    for i in range(opening, len(text)):
        char = text[i]
        if char == '"':
            quoted = not quoted
            continue
        if quoted:
            continue
        if char in pairs:
            stack.append(pairs[char])
        elif char in ")]}" and stack:
            if char != stack.pop():
                return None
            if not stack:
                return text[opening + 1:i], i + 1
    return None


def tag_content(body):
    match = re.match(r"^(64|[2-9]|[usi=BfhKrP<>])", body)
    if not match:
        return None
    tag = match[0]
    rest = body[len(tag):]
    if tag.isalpha() and rest and not rest[0].isspace() and not (tag == "f" and rest[0] == "."):
        return None  # (illum.) is not an (i ...) field
    return tag, rest.strip().lstrip(".") if tag == "f" else rest.strip()


def metadata_details(value, indexed):
    details = []
    for match in re.finditer(r"(?<!\S)2\.([A-Za-z]+)([+\-]?)((?:\.[A-Za-z]+)*)", indexed):
        code, qualifier, suffix = match.groups()
        details.append({"label": "Book-type code", "value": BOOKS.get(code, code),
                        "code": match[0], "status": "documented" if code in BOOKS else "unexpanded",
                        "qualification": {"+": "extended", "-": "abbreviated"}.get(qualifier, "") if code == "A" else qualifier,
                        "unexpanded_suffix": suffix, "reference": "CHAP-5.V2 §517; QRG.V2"})
    for match in re.finditer(r"(?<!\S)2-([A-Z]+)(?=\s|$)", indexed):
        details.append({"label": "Indexed section order", "value": " → ".join(ORDER.get(c, f"{c} (unexpanded)") for c in match[1]),
                        "code": match[0], "status": "documented components; unrecognized letters retained",
                        "reference": "CHAP-5.V2 §§508, 517"})
    leaves = re.search(r"(?<!\w)(\d+)\s*(ff?\.?)(?=\W|$)", value)
    if leaves:
        details.append({"label": "Reported folio count", "value": leaves[1], "code": leaves[0],
                        "status": "source wording; uncertainties remain in original field", "reference": "CHAP-5.V2 §518"})
    dimensions = re.search(r"\b(\d+)\s*[x×]\s*(\d+)\b", value)
    if dimensions:
        details.append({"label": "Reported dimensions", "value": f"{dimensions[1]} × {dimensions[2]} (units not inferred)",
                        "code": dimensions[0], "status": "source wording", "reference": "CHAP-5.V2 §518"})
    return details


def inventory_details(text):
    annotations = []
    i = 0
    quoted = False
    while i < len(text):
        if text[i] == '"':
            quoted = not quoted
        if quoted:
            i += 1
            continue
        if text[i] == "(":
            group = enclosed(text, i)
            if group:
                body, end = group
                tagged = tag_content(body)
                if tagged and tagged[0] in TAGS:
                    tag, value = tagged
                    annotations.append({"label": TAGS[tag], "value": value,
                                        "code": text[i:end], "questioned": "?" in body,
                                        "reference": "CHAP-5.V2 §§523–525; HLIST.V2"})
                i = end
                continue
        i += 1
    code = re.match(r"^([^\s(\[]+)", text)
    occasion = code[0] if code else ""
    interpretation = ""
    if occasion in OCCASIONS:
        interpretation = OCCASIONS[occasion]
    else:
        advent = re.fullmatch(r"Adv\.([1-4])(?:,(ii|iii|iv|v|vi|vii))?", occasion)
        if advent:
            day = {None: "Sunday", "ii": "Monday", "iii": "Tuesday", "iv": "Wednesday",
                   "v": "Thursday", "vi": "Friday", "vii": "Saturday"}[advent[2]]
            interpretation = f"Advent, week {advent[1]}, {day}"
    return {"occasion_code": occasion, "occasion_label": interpretation,
            "occasion_reference": "LIT-YEAR.ASC; QRG.V2" if interpretation else "Unexpanded source code",
            "annotations": annotations}
