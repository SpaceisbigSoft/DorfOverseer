"""(0.111) When is a switch on for one run? The bench's own answer: `--switches-on`, `--switches-off` and an entry's `config`,
for the overseer this run starts and nobody else. A fort's config.json is only read.

    python brain\\scenario_bench.py run --scenario goblins --switches-on defence_refuge_on ...
    python brain\\scenario_bench.py gauntlet --switches-off alarm_relief_on ...
    a job of a night: "args": ["--switches-on", "defence_line_on"]; a long run: "config": {"switches_on": [...]}

Any switch of the AI's (a name that ends in _on), not only those on trial (switches_off.TRIAL): the copy is thrown away.
Asked on here, it is on though the slot's config.json has it in switches_off. A name nobody knows ends the run before the save is copied: it
would test nothing. What a run played with stands in its result (`switches`) and in the overseer's first lines.
"""

from __future__ import annotations


RULES = "rules."         # (0.117) a scene's config may name one of the Rules tab's too, for its own overseer: "rules.attack_policy"


def names(v) -> list[str]:
    """--switches-on a b, or a,b."""
    out: list[str] = []
    for part in v or []:
        out += [n for n in str(part).replace(";", ",").split(",") if n.strip()]
    return list(dict.fromkeys(n.strip() for n in out))


def unknown(on, off, config=None) -> list[str]:
    """Names no switch or setting of the AI has. (Loads the planner: call it once the run's log folder is set.)"""
    import overseer  # noqa: F401  (every setting is there once it is loaded)
    import features
    import switches_off
    from planner_core import PLANNER_CONFIG
    features.load()
    bad = [n for n in [*on, *off] if not (n.endswith("_on") and (isinstance(PLANNER_CONFIG.get(n), bool) or n in switches_off.ELSEWHERE))]
    from planner_core import player_rules
    tab = player_rules({})
    return bad + [k for k in config or {} if (k[len(RULES):] not in tab if k.startswith(RULES) else k not in PLANNER_CONFIG)]


def settings(config: dict | None, on, off, theirs: dict) -> tuple[dict, dict]:
    """(what is laid over the planner's settings, what is laid over config.json) for one run. `theirs`: the slot's
    config.json, whose switches_off is read last by the overseer (switches_off.apply)."""
    if set(on) & set(off):
        raise ValueError(f"on and off at once: {', '.join(sorted(set(on) & set(off)))}")
    plan = {**(config or {}), **{n: True for n in on}}
    for n in off:
        plan.pop(n, None)                        # (the entry's own: the hand's word wins)
    had = theirs.get("switches_off") if isinstance(theirs.get("switches_off"), list) else []
    wanted = {k for k, v in plan.items() if v is True}
    now = [n for n in had if n not in wanted] + [n for n in off if n not in had]
    return plan, {"switches_off": now} if now != had else {}


def told(plan: dict, over: dict) -> dict | None:
    """For the result's JSON."""
    out = {k: v for k, v in (("on", sorted(k for k, v in plan.items() if v is True)), ("off", over.get("switches_off")),
                             ("settings", {k: v for k, v in plan.items() if v is not True})) if v}
    return out or None
