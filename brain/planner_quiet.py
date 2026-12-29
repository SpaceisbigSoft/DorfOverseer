"""(0.105.147, Phase 14 §5 step 0) The quiet-rule check: a target the fort
keeps missing while the rule that owns it has not acted for QUIET_DAYS game
days. No tokens.

Why (A's AI year, judged 29 Nov, Work\\ai-year-A-judgement.md): the
strategist's three real findings in 236,566 tokens were all one kind of gap,
a rule gone quiet while its target stayed unmet: 0 bolts at war (`arms`
quiet 43 game days), 26-30 dwarves barefoot (`comfort` quiet ~150 days), 0
books in the library. This check would have caught all three for nothing,
and its lines are the offline rule-writer's input (handoff-ai.md §5).

Each target: an id, the rules that own it (memory.last_fired: the last tick
each acted or was refused), and a check(s, cfg) -> words when unmet, else
"". A target unmet with every owner quiet QUIET_DAYS (since the later of
"first seen unmet" and the owners' last act) gives one note a cycle,
"quiet rule: ...", and its record in memory.quiet_rules {id: {since,
told}} (`told`: the tick it was first said, for the journal and the
rule-writer's reader). Met again: the record goes.

    quiet_notes(s, memory, cfg, notes) -> list of {id, rules, days, why}
"""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick

QUIET_DAYS = 14


def _bolts(s: dict, cfg: dict) -> str:
    """A crossbow squad with under half its bolts."""
    mil = _d(s.get("military"))
    g = _d(mil.get("gear"))
    if "bolts" not in g:
        return ""
    from planner_bolt_supply import fight_lack        # (0.117) the range is supplied for itself, a few at a time: 0.109's
    lack = fight_lack(s, cfg)                         # forts shot 1,300 lots away and stood at 61 to 241 of 400 to 500 all the while
    if lack is not None:
        return lack
    members = sum(int(q.get("members") or 0) for q in _l(mil.get("squads"))
                  if isinstance(q, dict) and "crossbow" in str(q.get("ai_uniform") or "").lower())
    if members <= 0:
        return ""
    want = members * int(cfg.get("bolts_per_soldier", 50))
    from planner_bolt_store import available
    have = available(g)
    if have * 2 >= want:
        return ""
    return f"{have} bolts for {members} crossbow soldiers ({want} wanted)"


def _shoes(s: dict, cfg: dict) -> str:
    """Barefoot citizens over the comfort rule's own bar."""
    cl = _d(_d(s.get("needs")).get("clothing"))
    if not cl:
        return ""
    citizens = max(1, int(cl.get("citizens") or _d(s.get("dwarves")).get("total") or 1))
    barefoot = int(_d(cl.get("without")).get("shoes") or 0)
    if barefoot < max(3, citizens * float(cfg.get("barefoot_share", 0.05))):
        return ""
    return f"{barefoot} of {citizens} citizens barefoot"


def _books(s: dict, cfg: dict) -> str:
    """A library with no books."""
    rows = [e for e in _l(_d(s.get("locations")).get("list")) if isinstance(e, dict)
            and e.get("type") == "LIBRARY" and not e.get("inactive")]
    # (0.109.1) `books_out`: read, and lying where the reader put them down
    if not rows or any(e.get("books") or e.get("books_out") for e in rows) or "books" not in rows[0]:
        return ""
    # (0.109.4) books_out misses a written quire, both miss a work in hand (A held 6, 2 its own; shelves bare in 44 of 63 reports):
    # works by the fort's citizens or its scribes, wherever they lie, are books
    w = _d(_d(s.get("paper")).get("writing"))
    if w.get("own") or w.get("copies"):
        return ""
    return "the library has no books"


TARGETS = (
    {"id": "bolts", "rules": ("arms", "arms_bolts", "bolts"), "check": _bolts},
    # (0.109.1) f_gear renames bolts behind the forge's orders arms_bolts, f_homes and planner_clothes the clothes'
    # orders minds_cloth and homes_sew: the same work
    # (0.117) 86 season reports of A, B, C, F: the barefoot are the soldiers whose uniform asks for boots the fort hasn't got, to a man
    # or two. stores_dress puts them back in their own shoes; more shoes sewn never did
    # (item17) cloth is the shoes' supply chain: its orders are the comfort rule's work
    {"id": "shoes", "rules": ("comfort", "cloth", "homes_sew", "minds_cloth", "stores_dress"), "check": _shoes},
    # (item17) kiln (the quire's lye/ash) and staff (the scribes) act for books too, and
    # a library takes a season to fill: books has its own window (days, per target)
    {"id": "books", "rules": ("paper", "paper_press", "paper_shop", "paper_pile", "scholars", "kiln", "staff",
                              "library_first", "taverns_study"),       # (0.117) the scholars' weeks off
     "check": _books, "days": 84},
)


def quiet_notes(s: dict, memory, cfg: dict, notes: list) -> list:
    """The targets unmet while their rules stayed quiet QUIET_DAYS: a note each."""
    if memory is None:
        return []
    try:
        now = abs_tick(s)
    except (KeyError, TypeError):
        return []
    if not isinstance(now, int):
        return []
    rec = getattr(memory, "quiet_rules", None)
    if not isinstance(rec, dict):
        rec = {}
    fired = _d(getattr(memory, "last_fired", None))
    days_bar = cfg.get("quiet_rule_days", QUIET_DAYS)
    out = []
    for t in TARGETS:
        try:
            why = t["check"](s, cfg)
        except Exception:  # noqa: BLE001  (a check never stops the cycle)
            why = ""
        if not why:
            rec.pop(t["id"], None)
            continue
        r = rec.setdefault(t["id"], {"since": now})
        if not isinstance(r.get("since"), int) or r["since"] > now:
            r["since"] = now
        acts = [fired.get(x) for x in t["rules"] if isinstance(fired.get(x), int) and fired.get(x) <= now]
        start = max([r["since"]] + acts)
        days = (now - start) // TICKS_PER_DAY
        bar = max(days_bar, int(t.get("days") or 0))
        if days < bar:
            continue
        r.setdefault("told", now)
        rules = ", ".join(t["rules"])
        notes.append(f"quiet rule: {why}, and {rules} {'has' if len(t['rules']) == 1 else 'have'} not acted "
                     f"for {days} game days (the rule-writer's input; nothing is done about it here)")
        out.append({"id": t["id"], "rules": list(t["rules"]), "days": days, "why": why})
    memory.quiet_rules = rec
    return out
