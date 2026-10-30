"""Deterministic natural ordering for numbered record titles and shelfmarks."""

import re


def natural_sort_key(title: str, record_id: str = "") -> str:
    key = re.sub(r"[0-9]+", lambda match: f"{int(match[0]):020d}", title.casefold())
    return f"{key} | {record_id}"
