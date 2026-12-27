"""(0.118) The scene `thrower`: what keeps the bolt thrower empty (merged into scenario_defs; the game's side: lua/ai-scenario-thrower.lua).

Seven reports of games 7 and 8 show it built, set KeepLoaded, 21 to 25 operators, no bolt in it; a load job stands in three of the
seven. "The squads claim every bolt" was only inferred, and as good a guess is that nobody takes the job (fort B's wooden bolts waited
28 days at a bench with 27 dwarves for it). Ten days, four stretches, one thing changed at each:

    as_is (2 days)     the fort as it stands
    claimed (3)        four stacks beside the engine, on a crossbow squad's list
    freed (3)          the same stacks, on nobody's list
    first (2)          its load job before all other work

Pass: a bolt got in, and the verdict names the stretch, so the cause. Fail: never, with the first link that did not hold in each.
"""

from __future__ import annotations

from scenario_scenes import _judged, _on
from util import as_dict as _d

DAY = 1200
STRETCHES = ("as_is", "claimed", "freed", "first")

SCENARIOS: dict[str, dict] = {
    "thrower": {
        "about": "a bolt thrower kept loaded: as the fort stands, then with bolts beside it claimed by a squad, then unclaimed, then its job first: which fills it",
        "stage": ("thrower", {}), "when": {"day": 1}, "days": 11, "ask": {"scenes": True},
        "rule": {"kind": "thrower"}},
}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def _row(name: str, p: dict) -> str:
    n = p.get("looks") or 0
    if not n:
        return f"{name}: not looked at"
    return (f"{name}: a job at {100 * (p.get('job') or 0) // n}% of {n} looks ({p.get('jobs') or 0} different), somebody on it at {100 * (p.get('worker') or 0) // n}%, "
            f"{p.get('near') or 0} bolts in reach; {p.get('link') or 'the chain was not read'}" + ("; the stacks were claimed again" if p.get("claimed_again") else ""))


def cause(s: dict) -> str:
    """What the stretch in which it was loaded says."""
    by, phases = s.get("by"), _d(s.get("phases"))
    if s.get("took_fed"):
        return "with the stack the fort itself kept for it, that no squad may claim (0.118n2): the cure works"
    if by == "as_is":
        return "it is loaded as the fort stands: slow or by luck, nothing forbids it"
    if s.get("took_claimed"):
        return "bolts a squad claims are loaded: the claim is not the cause; bolts have to lie in reach"
    if by == "claimed":
        return "loaded with bolts beside it, but not with one seen claimed: what it lacked was a bolt in reach"
    if by == "freed":
        c = _d(phases.get("claimed"))
        if (c.get("lying") or 0) * 2 < (c.get("looks") or 0):
            return "loaded with unclaimed bolts beside it; the claimed ones did not lie there long enough to compare"
        if _d(phases.get("freed")).get("claimed_again"):
            return "loaded after the claim was taken off, but the stacks were claimed again meanwhile: the cause is not shown"
        return "loaded only once no squad claimed the bolts: the claim is the cause"
    if not s.get("put_first"):
        return "loaded at the end, but no job of its was put first before that: the cause is not shown"
    return "loaded only once its job went before other work: hands are the cause"


def _thrower(tr, rule, final, s):
    phases = _d(s.get("phases"))
    rows = [_row(n, _d(phases[n])) for n in STRETCHES if n in phases]
    if s.get("alert"):
        rows.append(f"the civilians' alarm was up at {s['alert']} look(s)")
    if s.get("fed"):
        rows.append(f"a stack was kept for it at {s['fed']} look(s)")
    if s.get("wants"):
        rows.append(f"the job asks for {s['wants']}")
    if s.get("gone_at") is not None:
        return "void", [f"the engine was gone {_on(tr, s['gone_at'])}", *rows]
    if s.get("loaded_at") is not None:
        return "pass", [f"{s.get('loaded')} bolt(s) in it {_on(tr, s['loaded_at'])}: {cause(s)}", *rows]
    if s.get("over") is None:
        return ("void", ["not played to the end", *rows]) if final else None
    first = "its job first" if s.get("put_first") else "no job of its there to be put first"
    return "fail", [f"never loaded, with free bolts beside it and {first}", *rows]


KINDS = {"thrower": _judged(_thrower)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None

    def at(d):
        return zero + int(d * DAY) if t - zero >= d * DAY else None
    row = {"looks": 90, "job": 60, "jobs": 3, "worker": 0, "near": 100, "lying": 80, "link": "nobody takes its job: every bolt in its reach is claimed"}
    loaded = at(6) if play == "pass" else None
    return {"op": "thrower", "scene": {"engine": 9, "phases": {n: row for n in (STRETCHES[:3] if play == "pass" else STRETCHES)}, "by": loaded and "freed",
                                       "loaded": loaded and 25, "loaded_at": loaded, "gone_at": at(1) if play == "void" else None, "over": at(10)}}
