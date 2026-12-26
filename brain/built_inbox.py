"""(0.106 built) The suggestion inbox's detector for buildings ordered and never
built: the journal's kind "built" lines (planner_built.journal) as hits for
suggest_inbox.detect_fort. One entry a blocker, over all kinds and forts.

(0.117) It was one entry a kind and blocker from the first line, written after 28 days: 66 of the 215 open
entries of 24 Dec, of which the smoothing marks alone were 14. In the seven games of 26 Dec
nearly all that was said at 28 days stood within a fortnight. A line counts from NEVER_DAYS on
(planner_built says it again every 84 days), and what was taken away unbuilt from GONE_MIN on."""

from __future__ import annotations

from collections import Counter

__all__ = ["DETECTOR", "NEVER_DAYS", "GONE_MIN", "inbox_hits"]

DETECTOR = "never_built"
NEVER_DAYS = 56
GONE_MIN = 3


def inbox_hits(fort: str, rows: list) -> list:
    from suggest_inbox import EVIDENCE, _hit
    by: dict = {}
    for t, d in rows:
        if not isinstance(d, dict) or d.get("kind") != "built":
            continue
        if d.get("state") == "gone":
            by.setdefault(("taken away unbuilt", ""), []).append((t, d))
        elif d.get("state") == "overdue" and int(d.get("days") or 0) >= NEVER_DAYS:
            what = str(d.get("by") or "overdue")
            thing = "a part of it" if what == "parts" else str(d.get("thing") or "")
            by.setdefault((what, thing), []).append((t, d))
    out = []
    for (blocked, thing), xs in by.items():
        if blocked == "taken away unbuilt" and sum(1 for _, d in xs if not d.get("key")) < GONE_MIN:      # (a line with a key closes a group: its pieces have their own)
            continue
        t, d = max(xs, key=lambda x: int(x[1].get("days") or 0))
        kinds = Counter(str(x[1].get("what") or "?") for x in xs)
        title = str(d.get("text") or d.get("what") or "?")[:200]
        if len(xs) > 1:
            title += " (lines by kind: " + ", ".join(f"{k} {n}" for k, n in kinds.most_common(6)) + ")"
        out.append(_hit(DETECTOR, "built", f"{blocked} {thing}".strip(), title, [x[0] for x in xs],
                        [f"{x[0]:%Y-%m-%d %H:%M:%S} | {fort} | {str(x[1].get('text'))[:200]} | " for x in xs[-EVIDENCE:]],
                        fort, {"days": d.get("days"), "n": d.get("n")}))
    return out
