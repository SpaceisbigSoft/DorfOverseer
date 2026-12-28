"""(item10) Training benches: a skill cap on the AI's second workshop of a kind.

The `benches` report (lua/ai-benches.lua): for each kind the AI may cap
(carpenters, masons, craftsdwarfs, jewellers, clothiers, leatherworks,
bowyers, mechanics), the AI's own built workshops of it (those standing in
its projects' areas; every other workshop is the player's and is never
touched), oldest first, each with its skill range (`max_level`, `min_level`),
named workers, jobs, and `capped` (the cap is the AI's); and `skills`: the
skill ratings of the citizens holding the kind's labour, best first.

  * bench_caps: two or more of the AI's own of a kind, none capped yet, at
    least `bench_learners_min` workers below `bench_training_max_level` and
    one at or above it: the newest untouched one gets that max skill level,
    so novices learn there and the masters work the oldest (the good one);
  * bench_caps release: the cap lifted again when nobody under it holds the
    labour any more (the bench would stand idle) or the AI is down to one
    workshop of the kind;
  * (0.119) ... and when an order of the AI's has stood STOOD_DAYS at that very
    bench without a piece made (Monastery, 28 Dec: a statue, a bookcase and a
    table order given up after 54 to 56 days, "only skill 0 to 5 may work at
    its bench"); that kind has no training bench for REST_DAYS then.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import AGENDA_THEMES, Proposal, TICKS_PER_DAY, stamp_tick

__all__ = ["_bench_caps_rule", "BENCH_SKILL_WORDS"]

AGENDA_THEMES.update({"bench_caps": "training benches for the novices"})

# df.skill_rating's words for the levels the cap is likely set at
BENCH_SKILL_WORDS = {1: "Novice", 2: "Adequate", 3: "Competent", 4: "Skilled", 5: "Proficient", 6: "Talented",
                     7: "Adept", 8: "Expert", 9: "Professional", 10: "Accomplished", 11: "Great", 12: "Master"}


def _untouched(shop: dict) -> bool:
    return not shop.get("max_level") and not shop.get("min_level") and not shop.get("workers")


STOOD_DAYS, REST_DAYS = 14, 112


def _stood(s: dict, memory, ids: set) -> tuple | None:
    """(0.119) (recipe, days) of the AI's order that has waited longest at one of these benches, STOOD_DAYS at least."""
    watch, now, out = _d(getattr(memory, "order_watch", None)), stamp_tick(s.get("date")), []
    if now is None:
        return None
    for o in _l(s.get("orders")):
        j, w = _d(_d(o).get("jobs")), _d(watch.get(str(_d(o).get("id"))))
        if not _d(o).get("by_ai") or j.get("at_id") not in ids or not j.get("max_skill") or j.get("working"):
            continue
        if isinstance(j.get("n"), int) and isinstance(j.get("suspended"), int) and 0 < j["n"] <= j["suspended"]:
            continue                                 # (suspended, for want of stone or wood: no novice could do it)
        at = [w[k] for k in ("since", "worked") if isinstance(w.get(k), int)]
        if at and now - max(at) >= STOOD_DAYS * TICKS_PER_DAY:
            out.append(((now - max(at)) // TICKS_PER_DAY, str(o.get("recipe") or o.get("job"))))
    return max(out)[::-1] if out else None


def _bench_caps_rule(s: dict, cfg: dict, proposals: list, notes: list, memory=None) -> None:
    b = _d(s.get("benches"))
    if not b or "error" in b:
        return
    now = stamp_tick(s.get("date"))                  # (None: a report without a date, no bench judged by days)
    ext = getattr(memory, "ext", None)
    opened = ext.setdefault("bench_opened", {}) if isinstance(ext, dict) else {}
    level = int(cfg["bench_training_max_level"])
    word = BENCH_SKILL_WORDS.get(level, str(level))
    for kind, k in sorted(_d(b.get("kinds")).items()):
        k = _d(k)
        shops = [x for x in _l(k.get("shops")) if isinstance(x, dict)]
        skills = [int(r) for r in _l(k.get("skills")) if isinstance(r, (int, float)) and not isinstance(r, bool)]
        learners = sum(1 for r in skills if r < level)
        masters = len(skills) - learners
        capped = [x for x in shops if x.get("capped")]
        if capped:
            stood = _stood(s, memory, {x.get("id") for x in capped})
            if learners == 0 or len(shops) < 2 or stood:
                if stood:
                    opened[kind] = now                  # (asked again while it is capped: counted from the last time)
                why = (f"the {stood[0].replace('_', ' ')} order has stood there {stood[1]} days and no novice came"
                       if stood else"nobody holding the labour is below the cap any more" if learners == 0
                       else "the AI is down to one workshop of the kind")
                proposals.append(Proposal("bench_caps", {"type": "bench_caps", "kind": kind, "release": True},
                                          f"the {kind} training bench ({word} and under): {why}: lift the cap", 4))
            continue
        if isinstance(opened.get(kind), int) and now is not None and 0 <= now - opened[kind] < REST_DAYS * TICKS_PER_DAY:
            continue
        if len(shops) < 2 or not any(_untouched(x) for x in shops[1:]):
            continue
        if learners >= cfg["bench_learners_min"] and masters >= 1:
            proposals.append(Proposal("bench_caps", {"type": "bench_caps", "kind": kind, "level": level},
                                      f"{len(shops)} {kind} workshops of the AI's, {learners} worker(s) below "
                                      f"{word} and {masters} at or above: the newest becomes a training bench "
                                      f"(skill {word} and under), the masters work the oldest", 6))
