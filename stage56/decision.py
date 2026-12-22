"""Locked split and triage policies. Scores are not calibrated probabilities."""

from math import isfinite

KEEP = frozenset(
    (
        "supporting_material",
        "original_and_counterpart",
        "client_counterpart",
        "linked_counterpart",
        "ordered_pages",
        "folio_sequence",
        "same_footer_sequence",
        "matched_copy",
        "continued_folio",
        "running_terms",
        "running_sentence",
        "running_bands",
        "shared_print_code",
    )
)


def decide(base, values, images_only=False):
    raw = []
    mixed = []
    for r, q in zip(base, values, strict=True):
        if (
            not isfinite(q)
            or not 0 <= q <= 1
            or type(r["split"]) != int
            or r["split"] not in (0, 1)
        ):
            raise ValueError("input")
        old = r["split"]
        pred = int(q >= 0.5)
        raw.append(dict(split=pred, review=bool(q >= 0.2), reason="mlp"))
        keep = not old and r["reason"] in KEEP
        value = int(0.8 * q + 0.2 * old >= 0.5) if not keep else 0
        reasons = []
        if value:
            reasons.append("start")
        if pred != old:
            reasons.append("disagree")
        if 0.2 <= q <= 0.8:
            reasons.append("uncertain")
        if "missing_text" in r["flags"]:
            reasons.append("missing_text")
        if not images_only and "number_restart" in r["flags"]:
            reasons.append("restart")
        mixed.append(
            dict(
                split=value,
                review=bool(reasons),
                flags=reasons,
                reason="protected" if keep else "fusion",
            )
        )
    return raw, mixed
