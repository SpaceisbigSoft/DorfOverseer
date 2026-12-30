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
    "thrower_fire": {
        "about": "an army in front of an AI bolt thrower with the gates shut and everyone inside",
        "stage": ("thrower_fire", {"count": 20}), "when": {"day": 1}, "days": 6, "ask": {"scenes": True},
        "rule": {"kind": "thrower_fire"}},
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


def _likely_bolts(s: dict) -> bool:
    return (
        s.get("bolts_gone", 0) >= 5
        and s.get("dead_line_no_squads", 0) >= 1
        and not s.get("squads_out_looks")
        and not s.get("squads_unread")
        and not s.get("dead_squads_unread")
        and s.get("traps_in_line") == 0
        and not s.get("traps_unread")
    )


def _fire_facts(s: dict) -> list[str]:
    hurt, dead = s.get("own_bolt_hurt"), s.get("own_bolt_dead")
    rows = [
        f"{s.get('looks_firing', 0)} firing looks, {s.get('operator_looks', 0)} with an operator at it",
        f"{s.get('bolts_gone', 0)} bolts gone from the engine between firing looks",
        f"{s.get('invaders_dead', 0)} invaders dead, {s.get('dead_without_squads', 0)} first seen dead with no squads out",
        f"our own hurt by its bolts: {hurt if hurt is not None else 'unread'}, "
        f"dead by its bolts: {dead if dead is not None else 'unread'}",
    ]
    if s.get("dead_line_no_squads") is not None or s.get("traps_in_line") is not None:
        traps = s.get("traps_in_line")
        rows.append(
            f"{s.get('dead_line_no_squads', 0)} dead outside in line with no squads out; "
            f"traps in line: {traps if traps is not None else 'unread'}"
        )
    if s.get("worker") is not None:
        rows.append(f"last worker {s['worker']}, at least {s['worker_steps']} steps away when last seen"
                    if s.get("worker_steps") is not None else f"last worker {s['worker']}")
    if s.get("worker_status"):
        rows.append(s["worker_status"])
    if s.get("hand_reason"):
        rows.append(s["hand_reason"])
    # (0.120) What the bench supplied.
    if s.get("made"):
        rows.append("the bolt thrower was built by the bench")
    if s.get("fed"):
        rows.append(f"{s['fed']} bolts were put in it by the bench")
    return rows


def _thrower_fire(tr, rule, final):
    if not final:
        return None
    scene = _d(tr.last.get("scene"))
    s = _d(scene.get("scene"))
    if scene.get("op") != "thrower_fire" or s.get("over") is None:
        return "void", ["the firing scene was not read through day six"]
    rows = _fire_facts(s)
    if (s.get("own_bolt_hurt") or 0) + (s.get("own_bolt_dead") or 0):
        return "fail", ["one of ours was hurt or killed by the engine's bolts", *rows]
    if s.get("watch_unread"):
        return "void", ["some fire watch readings were missing", *rows]
    if not s.get("looks_firing"):
        return "fail", [f"never set to fire. {s.get('reason') or 'the watch gave no reason'}", *rows]
    if not s.get("operator_looks"):
        return "fail", ["nobody came", *rows]
    shots = s.get("shots")
    gone = s.get("bolts_gone", 0)
    if shots == 0 or shots is None and not gone and s.get("ammo_pairs") and not s.get("ammo_unread"):
        return "fail", ["no bolt left it at the watched looks", *rows]
    kills = s.get("bolt_kills")
    if shots and kills == 0:
        return "fail", ["shot but nobody hit fatally", *rows]
    if not s.get("invaders_dead") and s.get("dead_unread") == 0:
        why = "shot but nobody hit fatally" if shots else "bolts left it and no invader fell"
        if gone or shots:
            return "fail", [why, *rows]
    if shots is None or kills is None or s.get("own_bolt_hurt") != 0 or s.get("own_bolt_dead") != 0:
        if _likely_bolts(s):
            return "pass", [
                f"{gone} bolts gone, {s['dead_line_no_squads']} invader(s) dead outside in line, "
                "no squads out and no traps there: very likely by bolts",
                *rows,
            ]
        return "void", ["the engine's shots and their casualties could not be attributed", *rows]
    return "pass", [f"{shots} bolts shot, {kills} invaders killed and nobody of ours hurt", *rows]


KINDS = {"thrower": _judged(_thrower), "thrower_fire": _thrower_fire}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None

    def at(d):
        return zero + int(d * DAY) if t - zero >= d * DAY else None
    if name == "thrower_fire":
        s = {"engine": 9, "over": at(6), "looks_firing": 32, "operator_looks": 0, "bolts_gone": 0,
             "invaders_dead": 0, "dead_without_squads": 0, "dead_unread": 0}
        if play in ("pass", "void"):
            s.update(operator_looks=12, bolts_gone=4, invaders_dead=1, dead_without_squads=1)
        if play == "pass":
            s.update(shots=4, bolt_kills=1, own_bolt_hurt=0, own_bolt_dead=0)
        return {"op": name, "scene": s}
    row = {"looks": 90, "job": 60, "jobs": 3, "worker": 0, "near": 100, "lying": 80, "link": "nobody takes its job: every bolt in its reach is claimed"}
    loaded = at(6) if play == "pass" else None
    return {"op": "thrower", "scene": {"engine": 9, "phases": {n: row for n in (STRETCHES[:3] if play == "pass" else STRETCHES)}, "by": loaded and "freed",
                                       "loaded": loaded and 25, "loaded_at": loaded, "gone_at": at(1) if play == "void" else None, "over": at(10)}}
