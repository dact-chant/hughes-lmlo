"""Narrow B-sign reading: CHAP-7.V2 §702; CHAP-8.V2 §§816–817.

This is an explicit reading convention, not an assertion about implied musica
ficta. Transposition, multiple registers, qualifiers and cross-block inheritance
are deliberately left for editorial review.
"""

import re

STANDARD_FINALS = {1: "D", 2: "D", 3: "E", 4: "E", 5: "F", 6: "F", 7: "G", 8: "G"}
B_GLYPHS = {3: ("y", "Y"), 4: ("i", "I"), 5: ("z", "Z")}
READING = ("B-sign reading: flat and square-B signs govern subsequent B pitches until the next "
           "sign in this block. Displayed accidentals are placed beside affected notes; original "
           "sign positions are retained in technical inspection. Only encoded B signs are applied.")


def resolve(unit, music):
    signs = [e for block in music for e in block["events"] if e["kind"] == "accidental"]
    if not signs:
        return {"status": "none", "signs": []}
    fields = unit["fields"]
    mode = fields.get("mode", {}).get("value")
    final = fields.get("final", {}).get("value")
    reasons = []
    if STANDARD_FINALS.get(mode) != final or not final:
        reasons.append("transposed_or_unverified_modal_context")
    if len(music) != 1 or music[0]["role"] == "variant":
        reasons.append("cross_block_or_variant_scope")
    events = sorted([e for b in music for e in b["events"]], key=lambda e: e["source"]["byte_start"])
    bs = [e for e in events if e.get("pitch", {}).get("letter") == "B"]
    registers = {e["pitch"]["display_octave"] for e in bs}
    if len(registers) != 1 or not registers.issubset(B_GLYPHS):
        reasons.append("absent_or_multiple_b_registers")
    if any(e["kind"] in ("unknown", "extreme_pitch", "clef_change") for e in events):
        reasons.append("unresolved_notation_or_clef_context")
    for sign in signs:
        local_events = next(b["events"] for b in music if any(e is sign for e in b["events"]))
        sign["placement"] = "opening" if not any("pitch" in e and e["payload_start"] < sign["payload_start"] for e in local_events) else "inline"
        following = [e for e in local_events if e["payload_start"] > sign["payload_start"] and e["kind"] in ("pitch", "repercussion", "accidental")]
        next_sign = next((e["payload_start"] for e in following if e["kind"] == "accidental"), float("inf"))
        targets = [e for e in following if e["payload_start"] < next_sign and e.get("pitch", {}).get("letter") == "B"]
        if not targets:
            reasons.append("sign_without_following_b_before_next_sign")
        elif sign["identity"] == "flat" and sign["placement"] == "inline":
            # The manuals allow both sporadic and signature-like usage. An
            # inline flat with later Bs across words/articulations does not
            # establish which duration was intended. A sole following B (as in
            # the O antiphons) does not require making that duration choice.
            last_b = targets[-1]["payload_start"]
            if len({e["word_index"] for e in targets}) > 1 or any(
                e["kind"] == "articulation" and sign["payload_start"] < e["payload_start"] < last_b
                for e in local_events
            ):
                reasons.append("inline_scope_crosses_words_or_articulations")
        # A locally attached ! can qualify a non-B accidental. Do not treat a
        # remote plica/editorial reference (e.g. Emmanuel's ad.32, !) as a sign qualifier.
        neighbors = [e for e in local_events if e["kind"] in ("pitch", "repercussion")]
        before = max((e["payload_start"] for e in neighbors if e["payload_start"] < sign["payload_start"]), default=-1)
        after = min((e["payload_start"] for e in neighbors if e["payload_start"] > sign["payload_start"]), default=float("inf"))
        if any(e["kind"] == "editorial_reference" and before < e["payload_start"] < after for e in local_events):
            reasons.append("qualified_accidental")
    comments = [e.get("content", "") for e in events if e["kind"] == "apparatus"]
    comments.extend(n.get("content", "") for n in unit.get("notes", []))
    if any(re.search(r"flat|sharp|accident|natur|b[- ]?mol|b[- ]?dur", comment, re.I) for comment in comments):
        reasons.append("accidental_apparatus_requires_review")
    if any("incomplete_source_block" in b["rendering"]["reasons"] for b in music):
        reasons.append("incomplete_source_block")
    if reasons:
        return {"status": "withheld", "reasons": sorted(set(reasons)), "signs": signs}

    active = None
    alteration = 0
    for e in events:
        if e["kind"] == "accidental":
            active = e
            alteration = -1 if e["identity"] == "flat" else 0
            e["interpretation"] = "B-flat" if alteration else "B-natural (square-B cancellation)"
            e["reference"] = "CHAP-7.V2 §702; CHAP-8.V2 §§816–817"
        elif "pitch" in e:
            p = e["pitch"]
            p.pop("status", None)
            p["alteration"] = alteration if p["letter"] == "B" else 0
            if p["letter"] == "B":
                p["uninflected_name"] = p["name"]
                p["name"] = f"B{'b' if alteration else ''}{p['display_octave']}"
                if active:
                    p["accidental_source"] = active["source"]
    for block in music:
        render = block["rendering"]
        render["reasons"] = [r for r in render["reasons"] if r not in ("unresolved_accidental_scope", "chant_accidental_context_requires_review")]
        render["accidental_reading"] = READING
    return {"status": "applied", "policy": "forward_b_signs_single_register_untransposed",
            "reference": "CHAP-7.V2 §702; CHAP-8.V2 §§816–817", "signs": signs}
