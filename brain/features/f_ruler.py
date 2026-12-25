"""Feature `ruler` (0.109): the token AI as the fort's ruler (brain/ruler_loop.py, docs/ruler-catalog.md).

`ruler_mode` is "off" by default: nothing is read, chosen, called or written, and every plan is as
before. "scripted" and "frozen" choose for nothing; "live" asks the model on the subscription, within
the PC's token cap. config.json may hold any `ruler_...` key (read when the overseer starts).
"""

from __future__ import annotations

import ruler_hurry
import ruler_loop as loop
import ruler_stance
import ruler_works

ERROR = ""


def _config() -> dict:
    """The defaults, the catalogue's own keys, then config.json's (a value of another kind is not taken)."""
    global ERROR
    out = {}
    try:
        cat = loop.catalogue()
        out.update(getattr(cat, "RULER_CONFIG", None) or {})
    except Exception as e:  # noqa: BLE001  (the ruler rests, the fort doesn't)
        ERROR = f"rule ruler_catalog failed ({type(e).__name__}: {str(e)[:160]}); the ruler chooses nothing"
    out.update(loop.CONFIG)
    try:
        from dfhack import read_config
        for k, v in read_config().items():
            if type(v) is float and type(out.get(k)) is int and v.is_integer():
                v = int(v)                   # 0.0 is 0, not "not a number of leases"
            if k in out and (type(v) is type(out[k]) or {type(v), type(out[k])} == {int, float}):
                out[k] = v
    except Exception:  # noqa: BLE001
        pass
    if out["ruler_mode"] not in loop.MODES:
        out["ruler_mode"] = "off"
    return out


def note_cycle(s, memory, cfg):
    notes = loop.cycle(s, memory, cfg)
    return notes + [ERROR] if ERROR and loop.mode_of(cfg) != "off" else notes


def ruler(s, ctx, proposals, notes):
    loop.push(s, ctx, proposals, notes)


def record(action, reply, memory, now):
    ruler_works.record(action, reply, memory)
    ruler_hurry.record(action, reply, memory)
    if loop.LIVE["run"] is not None:
        ruler_stance.sent(action, reply, memory, now)
    if loop.LIVE["honest"]:
        loop.taboo_word(action, reply, memory)
    if loop.LIVE["pushed"]:
        loop.record(action, reply, memory, now)


def off(s, ctx, proposals, notes):
    """`ruler_on` False: a call under way is stopped (loop.cycle does no more in mode "off")."""
    loop.cycle(s, ctx.memory, dict(ctx.cfg, ruler_on=False))


def journal(s, memory):
    return loop.drain()


FEATURE = {
    "name": "ruler",
    "config": _config(),
    "rules": [("filter", ruler)],        # after every rule and pass of the fort's own: it only adds
    "classes": {"ruler": "expansion", "stance_bench": "expansion"},   # a crisis or a recovery holds it like any other new work
    "note_cycle": note_cycle,
    "record": record,
    "journal": journal,
    "off": off,
}
