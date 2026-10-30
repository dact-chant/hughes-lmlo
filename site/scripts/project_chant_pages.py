"""Compact Hugo projection of the reviewed A/B models, not a second parser."""

from collections import Counter
import re

from parse_chant_structure import parse_structure
from parse_chant_music import interpret_music

REASONS = {
    "unresolved_accidental_scope": "The source has an accidental whose scope is unresolved.",
    "chant_accidental_context_requires_review": "Accidental context elsewhere in this chant also requires review.",
    "missing_verified_final": "No verified final pitch name is available.",
    "qualified_extreme_pitch_requires_review": "An extreme pitch has a qualification that requires review.",
    "unsupported_musical_material": "Some musical material is not yet interpreted.",
    "payload_source_mapping_failed": "The musical payload could not be mapped safely to source bytes.",
    "incomplete_source_block": "The source block has an incomplete delimiter.",
    "no_chantwords": "No complete chantwords were recognized.",
    "syllable_without_pitch": "A syllable has no verified pitch.",
    "ornament_without_preceding_pitch": "An ornament could not be attached to a pitch.",
    "repercussion_without_preceding_pitch": "A repeated-pitch sign has no preceding pitch.",
    "outside_volpiano_range": "The chosen display register exceeds the supported font range.",
}
FIELD_LABELS = {"service_label": "Service", "genre_label": "Genre", "mode": "Mode",
                "final": "Final pitch", "conventional_tone_code": "Conventional tone code",
                "canticle_context": "Canticle", "item_number": "Item number",
                "unexpanded_suffix": "Unexpanded source suffix"}
BLOCK_LABELS = {"melodywords": "Melodywords", "melismas": "Melismas",
                "searchable_melody": "Searchable melody", "chantwords": "Chantwords and LMLO pitch codes"}


def reading_display(text):
    """Show explicit placeholders, never undecoded bytes, in reading fields.

    Exact encoded strings and source positions remain in technical inspection.
    """
    text = re.sub(r"<0xAE>.*?<0xAF>", "[unresolved formatting; inspect encoding]", text)
    return re.sub(r"<0x[0-9A-F]{2}>|▌", "[unresolved source marker; inspect encoding]", text)


def project(raw, nodes, record_id):
    structure = parse_structure(raw, nodes, record_id)
    music = interpret_music(raw, structure)
    by_id = {chant["id"]: chant for chant in music["chants"]}
    units, search, snippets = [], [], []
    inventory, warnings = Counter(), Counter()
    for unit in structure["units"]:
        role = unit["role"]
        inventory[role] += 1
        warnings.update(unit["warnings"])
        label = unit.get("label", {"information": "General information", "proper_names": "Proper-name index"}.get(role, unit["code"]))
        if role == "office":
            name = re.search(r"\(X\s+([^)]*)\)", unit["header"])
            if name:
                label = f"{name[1]} ({unit['code']})"
        texts = []
        for block in unit["blocks"]:
            warnings.update(block["warnings"])
            if block["kind"] == "text" and role == "chant":
                texts.append({"text": reading_display(block["reading"]), "variant": block["role"] == "variant",
                              "tag": block.get("closing_tag", ""), "stanza": block.get("stanza"),
                              "line": block["source"]["line_start"]})
        if role == "chant" and texts:
            main = next((b for b in unit["blocks"] if b["kind"] == "text" and b["role"] != "variant"), None)
            if main:
                end = next((a["word_index"] + 1 for a in main["annotations"] if a["type"] == "encoded_line_end"), 6)
                label = " ".join(main["reading"].split()[:min(end, 12)])
                label = label[:1].upper() + label[1:]
                snippets.append(reading_display(main["reading"]))
        label = reading_display(label)
        fields = [{"label": FIELD_LABELS[key], "value": value["value"],
                   "status": value["status"], "reference": value["reference"]}
                  for key, value in unit["fields"].items() if key in FIELD_LABELS]
        notes = []
        for note in unit["notes"]:
            if "syllabification" in note:
                s = note["syllabification"]
                text = f"{s['word']}: {s['reported_syllables']} syllables, plus the enclitic -{s['additional_enclitic']}."
            elif any(m["type"] == "folio" and m["source"] == note["source"] for m in unit["metadata"]):
                continue  # folio is displayed once as metadata; diagnostic remains in inspection
            elif "unresolved_source_marker" in note["warnings"]:
                continue
            else:
                text = note["content"]
            notes.append({"text": reading_display(text), "line": note["source"]["line_start"]})
        blocks = []
        for block in by_id.get(unit["id"], {}).get("blocks", []):
            render = block["rendering"]
            inventory[render["status"]] += 1
            warnings.update(render["reasons"])
            notation = render["volpiano"][4:].split("---") if render["volpiano"] else []
            words = []
            for index, word in enumerate(block["words"]):
                words.append({"text": word["text"],
                              "notation": (("1---" if index == 0 else "") + notation[index]) if notation else "",
                              "pitches": " ".join(e["pitch"]["name"] for e in word["events"] if "pitch" in e)})
            blocks.append({"line": block["source"]["line_start"], "status": render["status"],
                           "reasons": [REASONS.get(reason, reason) for reason in render["reasons"]],
                           "display_final": render["display_final"], "words": words,
                           "variant": block["role"] == "variant", "stanza": block["stanza"],
                           "accidental_reading": render.get("accidental_reading", "")})
        accidental_info = by_id.get(unit["id"], {}).get("accidentals", {"status": "none"})
        if accidental_info["status"] != "none":
            inventory[f"accidentals_{accidental_info['status']}"] += 1
            warnings.update(accidental_info.get("reasons", []))
        checks = by_id.get(unit["id"], {}).get("ancillary_checks", [])
        for check in checks:
            inventory[f"{check['type']}_{check['status']}"] += 1
        # Full event/word/syllable graphs remain in the review model. Publish
        # only source payloads, compact results, and source-linked inspection.
        inspection = [{"kind": BLOCK_LABELS.get(b["kind"], b["kind"]), "text": b["encoded"],
                       "line": b["source"]["line_start"], "byte_start": b["source"]["byte_start"],
                       "byte_end": b["source"]["byte_end_exclusive"], "warnings": b["warnings"]}
                      for b in unit["blocks"] if b["kind"] not in ("blank", "formatting")]
        melismas = [{"word": c["word"], "syllable": c["syllable"], "pitches": c["reported_pitch_count"],
                     "status": c["status"]} for c in checks if c["type"] == "melisma"]
        problems = [{"type": c["type"], "status": c["status"], "word": c.get("word", "")}
                    for c in checks if c["status"] != "match"]
        units.append({"id": unit["id"], "parent_id": unit["parent_id"], "role": role,
                      "title": label, "line": unit["source"]["line_start"], "code": unit["code"],
                      "fields": fields, "metadata": unit["metadata"], "notes": notes, "texts": texts,
                       "music": blocks, "inspection": inspection, "melismas": melismas,
                      "problems": problems, "warnings": unit["warnings"],
                      "accidental_review": accidental_info.get("reasons", [])})
        # Small, documented vocabulary additions only; original encoded search
        # remains authoritative and is retained separately by the site builder.
        search.extend([label] + [f"{f['label']} {f['value']}" for f in fields])
        search.extend(t["text"] for t in texts)
        search.extend(f"{m['type']} {m['value']}" for m in unit["metadata"])
    context = [c["code"].replace("_", " ") for c in structure["context"]]
    search.extend(context)
    return {"schema_version": 1, "units": units, "context": context,
            "search_text": " ".join(dict.fromkeys(search)),
            "snippet": " ".join(snippets)[:180],
            "inventory": dict(inventory), "warnings": dict(warnings)}
