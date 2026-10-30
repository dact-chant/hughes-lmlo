"""Revision B: positioned LMLO musical events and conservative pitch previews.

CHAP-8.V2 §§809, 813, 816–827, 829–832 are the interpretation authority.
Source finals name pitch classes; octave 4 is an explicit modern display choice.
Accidental identity/scope is not guessed from the preceding numeric pitch.
"""

from __future__ import annotations

import re
from typing import Any

import audit_sources
from interpret_accidentals import B_GLYPHS, resolve as resolve_accidentals

LETTERS = "CDEFGAB"
VOLPIANO = "89abcdefghjklmnopqrs"  # F3 through D6, non-transposing treble clef
# Verified against Fabian Weber's Volpiano Basic 6.01 character chart:
# https://www.fawe.de/volpiano ; clef 1, c=C4, d=D4, h=A4, j=B4.
VOLPIANO_BASE = 3 * 7 + LETTERS.index("F")
RELATIVE = {str(n): n - 1 for n in range(10)} | {"-": -2, "*": -3}
ANNOTATIONS = {"^": "clef_change", ";": "articulation", ":": "repetenda_start",
               "$": "melodic_sequence", "!": "editorial_reference",
               ",": "plica", "≈": "quilisma", "\\": "index_resume"}


def pitch(degree: int, final: str, octave: int = 4) -> dict[str, Any]:
    index = octave * 7 + LETTERS.index(final) + degree
    number, letter = divmod(index, 7)
    position = index - VOLPIANO_BASE
    return {"name": f"{LETTERS[letter]}{number}", "letter": LETTERS[letter],
            "display_octave": number,
            "volpiano": VOLPIANO[position] if 0 <= position < len(VOLPIANO) else ""}


def render_notation(words):
    """Volpiano signs are moved to affected B notes, not the preceding pitch.

    Glyphs checked against Volpiano Basic 6.01: y/Y (B3), i/I (B4), z/Z (B5).
    A natural is emitted after a previously displayed flat, never at each word.
    """
    emitted = {}
    chunks = []
    for word in words:
        syllables = []
        for syllable in word["syllables"]:
            symbols = []
            for e in syllable:
                if e["kind"] in ("pitch", "repercussion"):
                    p = e["pitch"]
                    if p["letter"] == "B":
                        octave = p["display_octave"]
                        alteration = p.get("alteration", 0)
                        if alteration != emitted.get(octave, 0):
                            symbols.append(B_GLYPHS[octave][0 if alteration == -1 else 1])
                            emitted[octave] = alteration
                    symbols.append(p["volpiano"])
                elif e["kind"] in ("neume_boundary", "incise") and symbols and symbols[-1] != "-":
                    symbols.append("-")
            syllables.append("".join(symbols).strip("-"))
        chunks.append("--".join(syllables))
    return "1---" + "---".join(chunks)


def payload_map(raw: bytes, block: dict[str, Any]) -> tuple[str, list[int]]:
    """Map the logical payload back to original bytes, failing closed on mismatch.

    Preview expansion can map several diagnostic characters to a single byte.
    Only recognized formatting/wrap events are omitted. Nothing is written back.
    """
    source = block["source"]
    skip = set()
    for event in block["formatting"]:
        if event["kind"] in ("formatting", "line_wrap"):
            skip.update(range(event["byte_start"], event["byte_end_exclusive"]))
    chars, positions = [], []
    for offset in range(source["byte_start"], source["byte_end_exclusive"]):
        if offset in skip:
            continue
        for char in audit_sources.cp437_preview(raw[offset:offset + 1]):
            if char.isspace():
                if not chars or chars[-1] == " ":
                    continue
                char = " "
            chars.append(char)
            positions.append(offset)
    normalized = "".join(chars)
    payload = re.sub(r"\s+", " ", block["payload"]).strip()
    begin = normalized.find(payload)
    if begin < 0 or not payload:
        return payload, []
    return payload, positions[begin:begin + len(payload)]


def parse_music_block(raw: bytes, block: dict[str, Any], final: str | None) -> dict[str, Any]:
    payload, offsets = payload_map(raw, block)
    issues = []
    events: list[dict[str, Any]] = []
    if not offsets:
        issues.append("payload_source_mapping_failed")

    def event(kind: str, start: int, end: int, **values: Any) -> dict[str, Any]:
        item = {"kind": kind, "encoded": payload[start:end],
                "payload_start": start, "payload_end_exclusive": end,
                "source": {"byte_start": offsets[start], "byte_end_exclusive": offsets[end - 1] + 1}
                if offsets and end > start else block["source"], **values}
        events.append(item)
        return item

    # Reassemble only the explicitly documented #(#...)\ indexing convention.
    # Each retained character still points to its original payload/byte position.
    retained = []
    cursor = 0
    control = re.compile(r"#\(#([^()]*)\)\\|\(([^()]*)\)\\")
    for match in control.finditer(payload):
        retained.extend(range(cursor, match.start()))
        if match[1] is not None:
            event("long_word_continuation", match.start(), match.end(), reference="CHAP-8.V2 §826")
            retained.extend(range(match.start(1), match.end(1)))
        else:
            event("apparatus", match.start(), match.end(), content=match[2], reference="CHAP-8.V2 §827")
            retained.append(None)  # apparatus is not a word or a phrase boundary
        cursor = match.end()
    retained.extend(range(cursor, len(payload)))
    text = "".join(payload[i] if i is not None else " " for i in retained)
    words = []
    for token_match in re.finditer(r"\S+", text):
        token = token_match[0]
        word_match = re.fullmatch(r"([#&:]?[A-Za-z][A-Za-z+?-]*)\.(.+)", token)
        word_index = len(words) if word_match else None
        if word_match:
            word = {"text": word_match[1], "encoded": token, "syllables": [[]], "events": []}
            words.append(word)
            code_start = token_match.start() + word_match.start(2)
        else:
            word = None
            code_start = token_match.start()
        last_pitch = None
        i = code_start
        while i < token_match.end():
            char = text[i]
            original = retained[i]
            end = original + 1
            values = {"word_index": word_index, "syllable_index": len(word["syllables"]) - 1 if word else None}
            if char in RELATIVE and word:
                item = event("pitch", original, end, relative_steps=RELATIVE[char], **values)
                if final:
                    item["pitch"] = pitch(RELATIVE[char], final)
                last_pitch = item
            elif char == "=" and word:
                if last_pitch is None:
                    issues.append("repercussion_without_preceding_pitch")
                    item = event("unresolved_repercussion", original, end, **values)
                else:
                    item = event("repercussion", original, end,
                                 relative_steps=last_pitch["relative_steps"], **values)
                    if final:
                        item["pitch"] = pitch(last_pitch["relative_steps"], final)
                    last_pitch = item
            elif char == "." and word:
                item = event("syllable_boundary", original, end, **values)
                word["syllables"].append([])
                last_pitch = None
            elif char == "'":
                double = i + 1 < token_match.end() and text[i + 1] == "'"
                if double:
                    end = retained[i + 1] + 1
                    i += 1
                item = event("incise" if double else "neume_boundary", original, end, **values)
            elif char in ("<", "\x15") or token.startswith("<0x15>", i - token_match.start()):
                square_b = text.startswith("<0x15>", i) or char == "\x15"
                if square_b and char != "\x15":
                    end = retained[i + 5] + 1
                    i += 5
                item = event("accidental", original, end, identity="square_b" if square_b else "flat",
                             interpretation="identity/scope unresolved; not applied to preceding pitch", **values)
                issues.append("unresolved_accidental_scope")
            elif char in ("%", ">"):
                item = event("extreme_pitch", original, end,
                             nominal_relative_steps=-4 if char == "%" else 9,
                             qualification="fifth or more below" if char == "%" else "tenth or more above", **values)
                issues.append("qualified_extreme_pitch_requires_review")
                last_pitch = None
            elif char in ANNOTATIONS:
                item = event(ANNOTATIONS[char], original, end, **values)
                if char in (",", "≈"):
                    if last_pitch is None:
                        issues.append("ornament_without_preceding_pitch")
                    else:
                        item["annotates_payload_start"] = last_pitch["payload_start"]
            else:
                item = event("unknown", original, end, **values)
                issues.append("unsupported_musical_material")
            if word:
                word["events"].append(item)
                if item["kind"] != "syllable_boundary":
                    word["syllables"][-1].append(item)
            i += 1
    if not final:
        issues.append("missing_verified_final")
    if not block["complete"]:
        issues.append("incomplete_source_block")
    if any(not s or not any(e["kind"] in ("pitch", "repercussion", "extreme_pitch") for e in s)
           for w in words for s in w["syllables"]):
        issues.append("syllable_without_pitch")
    notes = [e for e in events if e["kind"] in ("pitch", "repercussion")]
    if any(e["kind"] == "accidental" for e in events):
        for e in notes:
            if "pitch" in e:
                e["pitch"]["alteration"] = None
                e["pitch"]["status"] = "uninflected staff position; accidental scope unresolved"
    if final and any(not e["pitch"]["volpiano"] for e in notes):
        issues.append("outside_volpiano_range")
    if not words:
        issues.append("no_chantwords")
    # Accidentals anywhere in the block withhold its complete preview. Neither
    # a generic Unicode flat nor an unmarked natural contour is substituted.
    notation = ""
    if not issues:
        notation = render_notation(words)
    events.sort(key=lambda e: e["payload_start"])
    return {"source": block["source"], "role": block["role"], "stanza": block.get("stanza"),
            "words": words, "events": events,
            "rendering": {"status": "withheld" if issues else "pitch_preview", "volpiano": notation,
                          "reasons": sorted(set(issues)), "source_final": final,
                          "display_final": f"{final}4" if final else None,
                          "octave_policy": "final placed in octave 4 for modern display; not a source octave",
                          "omitted_gestures": ["plica/quilisma shape", "clef shape", "articulation and incise shape"],
                          "font_reference": "Fabian Weber, Volpiano Basic 6.01 character chart; Cantus Volpiano Protocols (hyphens)",
                          "claim": "encoded pitch-name preview, not manuscript neume reconstruction or performance edition"}}


def compare_ancillary(unit: dict[str, Any], music: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Report mismatches without using derivative indexes to repair the source."""
    checks = []
    mains = [m for m in music if m["role"] != "variant"]
    words = [w for m in mains for w in m["words"]]
    melody_blocks = [b for b in unit["blocks"] if b["kind"] == "melodywords"]
    tokens = [token for b in melody_blocks for token in b["payload"].split()]
    if melody_blocks:
        if len(tokens) != len(words):
            checks.append({"type": "melodyword_alignment", "status": "not_comparable",
                           "words": len(words), "melodywords": len(tokens)})
        else:
            for index, (word, token) in enumerate(zip(words, tokens)):
                match = re.fullmatch(r"\.([0-9*%>\-]+)(?:,(\d+))?", token)
                encoded = "".join(e["encoded"] for e in word["events"] if e["kind"] in ("pitch", "extreme_pitch"))
                if not match:
                    status = "truncated_or_unparsed"
                elif any(e["kind"] in ("unknown", "unresolved_repercussion") for e in word["events"]):
                    status = "not_comparable"
                else:
                    status = "match" if match[1] == encoded and int(match[2] or 1) == len(word["syllables"]) else "mismatch"
                checks.append({"type": "melodyword", "word_index": index, "word": word["text"],
                               "source_token": token, "status": status})
    for block in unit["blocks"]:
        if block["kind"] != "melismas":
            continue
        for match in re.finditer(r"#([^\s]+)\s+#([^,\s]+),(\d+)\.(\d+)", block["payload"]):
            code, text, syllable, count = match.groups()
            candidates = [w for w in words if w["text"].lower() == text.lower()]
            item = {"type": "melisma", "word": text, "syllable": int(syllable),
                    "reported_pitch_count": int(count), "source_code": code, "source": block["source"]}
            if len(candidates) != 1 or not 1 <= int(syllable) <= len(candidates[0]["syllables"]):
                item["status"] = "ambiguous_or_missing_word"
            else:
                events = candidates[0]["syllables"][int(syllable) - 1]
                # Source counts count encoded pitch symbols, not repercussive =.
                source_pitches = "".join(c for c in code if c in "0123456789-*%>")
                main_pitches = "".join(e["encoded"] for e in events if e["kind"] in ("pitch", "extreme_pitch"))
                item["counted_pitch_symbols"] = len(source_pitches)
                item["status"] = "match" if source_pitches == main_pitches and len(source_pitches) == int(count) else "mismatch"
            checks.append(item)
    searchable = [b for b in unit["blocks"] if b["kind"] == "searchable_melody"]
    for block in searchable:
        tokens = block["payload"].split()
        header = tokens.pop(0) if tokens and (tokens[0].startswith(".") or re.fullmatch(r"[1-8][a-gA-Gvt]", tokens[0])) else ""
        encoded = "".join(tokens)
        inverse = {value: key for key, value in RELATIVE.items()}
        symbols = "".join(inverse[e["relative_steps"]] for m in mains for e in m["events"]
                          if e["kind"] in ("pitch", "repercussion"))
        reduced = "".join(c for i, c in enumerate(symbols) if i == 0 or c != symbols[i - 1])
        comparable = (len(mains) == 1 and all(b["complete"] for b in unit["blocks"] if b["kind"] == "chantwords")
                      and not any(e["kind"] in ("unknown", "extreme_pitch", "unresolved_repercussion") for m in mains for e in m["events"])
                      and bool(re.fullmatch(r"[0-9*\-]+", encoded)))
        checks.append({"type": "searchable_melody", "source": block["source"],
                       "header": header, "encoded_segments": tokens,
                       "status": ("match" if reduced == encoded else "mismatch") if comparable else "not_comparable"})
    return checks


def interpret_music(raw: bytes, structure: dict[str, Any]) -> dict[str, Any]:
    chants = []
    for unit in structure["units"]:
        if unit["role"] != "chant":
            continue
        final = unit["fields"].get("final", {}).get("value")
        music = [parse_music_block(raw, b, final) for b in unit["blocks"] if b["kind"] == "chantwords"]
        # A block may depend on a signature/accidental in another block or stanza.
        if any(e["kind"] == "accidental" for m in music for e in m["events"]):
            for m in music:
                m["rendering"]["status"] = "withheld"
                m["rendering"]["volpiano"] = ""
                m["rendering"]["reasons"] = sorted(set(m["rendering"]["reasons"] + ["chant_accidental_context_requires_review"]))
                for e in m["events"]:
                    if "pitch" in e:
                        e["pitch"]["alteration"] = None
                        e["pitch"]["status"] = "uninflected staff position; accidental scope unresolved"
        accidentals = resolve_accidentals(unit, music)
        for block in music:
            if not block["rendering"]["reasons"]:
                block["rendering"]["status"] = "pitch_preview"
                block["rendering"]["volpiano"] = render_notation(block["words"])
        chants.append({"id": unit["id"], "label": unit.get("label", unit["code"]), "accidentals": accidentals,
                       "source_final": unit["fields"].get("final"), "blocks": music,
                       "ancillary_checks": compare_ancillary(unit, music)})
    return {"schema_version": 1, "revision": "B", "record_id": structure["record_id"], "chants": chants}
