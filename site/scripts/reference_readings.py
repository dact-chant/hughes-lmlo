"""Source-explicit name expansions and calendar readings for the name index."""

import calendar
import re

from sort_titles import natural_sort_key


def expansion(text, lookup, role):
    if role not in ("names", "obsolete"):
        return ""
    remainder = text[len(lookup):].strip()
    if role == "obsolete":
        match = re.match(r"^\[([A-Za-zÀ-ž'-]+)\]", remainder)
        reading = match[1] if match else ""
    else:
        reading = re.split(r"[\[(]", remainder, maxsplit=1)[0].strip()
    if not re.fullmatch(r"[A-ZÀ-Þ][A-Za-zÀ-ž'-]*(?:\s+[A-ZÀ-Þ][A-Za-zÀ-ž'-]*)*", reading):
        return ""
    # Conservative recognition of a shortened name followed by its spelling.
    # Strip siglum qualifiers only for this check; preserve both display forms.
    short = re.split(r"[,;:]", lookup, maxsplit=1)[0].casefold()
    long = reading.split()[0].casefold()
    if not short.isalpha() or len(short) >= len(long):
        return ""
    letters = iter(long)
    if not all(any(char == letter for char in letters) for letter in short):
        return ""
    return reading


def calendar_fields(text):
    result = []
    for match in re.finditer(r"\(K\s+([^)]*)\)", text):
        value = match[1].strip()
        field = {"code": f"K {value}", "date_key": "", "label": "", "url": ""}
        date = re.match(r"^(\d{2})(\d{2})(?!\d)(.*)$", value)
        if date:
            month, day = int(date[1]), int(date[2])
            if 1 <= month <= 12 and 1 <= day <= calendar.monthrange(2000, month)[1]:
                key = date[1] + date[2]
                field.update(date_key=key, label=f"{day} {calendar.month_name[month]}",
                             url=f"saints/calendar/#k-{key}")
        result.append(field)
    return result


def build_saints_index(rows, available_ids):
    """List source entries, not merged or independently identified saints."""
    entries, dates = [], {}
    for record_id, row in rows.items():
        if record_id not in available_ids or row["role"] != "names":
            continue
        entry = {"record_id": record_id, "title": row["lookup_term"],
                 "expanded_name": row["expanded_name"], "source_text": row["source_text"],
                 "url": f"records/manuscript-reference-index/{record_id}/", "calendar": row["calendar"]}
        entries.append(entry)
        by_date = {}
        for field in row["calendar"]:
            if field["date_key"]:
                by_date.setdefault(field["date_key"], []).append(field["code"])
        for key, codes in by_date.items():
            day = dates.setdefault(key, {"key": key, "label": next(field["label"] for field in row["calendar"]
                                                                 if field["date_key"] == key), "entries": []})
            day["entries"].append({**entry, "matched_codes": codes})
    order = lambda entry: natural_sort_key(entry["title"], entry["record_id"])
    for day in dates.values():
        day["entries"].sort(key=order)
    return {"entries": sorted(entries, key=order), "dates": [dates[key] for key in sorted(dates)]}
