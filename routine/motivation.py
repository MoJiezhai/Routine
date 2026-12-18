"""Only an executed tick may add contributions."""

from math import fsum
from .content import RULES as R


def bonus(score, eff):
    return (
        R.max_bonus
        * max(0, min(1, (score - R.threshold) / (1 - R.threshold)))
        * min(1, max(0, eff / R.reference_eff))
    )


def commit(w, records):
    w.motivation_bonus_by_node = {
        i: b
        for i, b in sorted(records.items())
        if b > 0 and i in w.nodes and w.nodes[i].owner
    }
    w.motivation_target = w.motivation_base * (
        1 + fsum(w.motivation_bonus_by_node.values())
    )
