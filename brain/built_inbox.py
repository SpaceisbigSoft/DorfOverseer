"""(0.106 built) The suggestion inbox's detector for buildings ordered and never
built: the journal's kind "built" lines (planner_built.journal) as hits for
suggest_inbox.detect_fort. One entry a kind and blocker, over all forts."""

from __future__ import annotations

__all__ = ["DETECTOR", "LOOK", "inbox_hits"]

DETECTOR = "never_built"
LOOK = ("a building ordered and still not standing: the blocker is named (its part, a way there, the labour, no "
        "builder); find the rule that should supply it, or stop ordering the building where it can't be had")


def inbox_hits(fort: str, rows: list) -> list:
    from suggest_inbox import EVIDENCE, _hit
    by: dict = {}
    for t, d in rows:
        if isinstance(d, dict) and d.get("kind") == "built" and d.get("state") in ("overdue", "gone"):
            key = (str(d.get("what") or "?"), str(d.get("by") or d["state"]), str(d.get("thing") or ""))
            by.setdefault(key, []).append((t, d))
    out = []
    for (what, blocked, thing), xs in by.items():
        t, d = max(xs, key=lambda x: int(x[1].get("days") or 0))
        out.append(_hit(DETECTOR, "built", f"{what} {blocked} {thing}".strip(), str(d.get("text") or what)[:200],
                        [x[0] for x in xs],
                        [f"{x[0]:%Y-%m-%d %H:%M:%S} | {fort} | {str(x[1].get('text'))[:200]} | " for x in xs[-EVIDENCE:]],
                        fort, {"days": d.get("days"), "n": d.get("n")}))
    return out
