"""f_mood_guard (0.109): a strange mood in its last day is guarded by the game's own look
(lua/ai-mood-guard.lua, run by lua/ai-berserk.lua): two armed soldiers near him, the
workshops round him still, his door locked when his materials can't be had; all let go when
the mood succeeds. DF's clock (unit.job.mood_timeout) says when; which madness it will be
nobody can know. Here only the switch (`mood_guard_on`; f_safety.hold_rule tells the game) and the note.
Its state: the bridge's section insane_spared.berserk.guard (lua/ai-feat-safety.lua).
"""

from __future__ import annotations

CONFIG = {
    "mood_guard_on": True,            # a strange mood in its last day: two armed soldiers near, the others kept away
}


def _d(v) -> dict:
    return v if isinstance(v, dict) else {}


def _l(v) -> list:
    return v if isinstance(v, list) else []


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def guard_words(g: dict) -> str:
    men = _l(g.get("posts"))
    does = [f"{len(men)} armed soldier(s) stand near" if men else f"no soldier stands near ({g.get('why') or 'not yet'})"]
    if g.get("jobs"):
        does.append("the workshops round him stand still")
    if g.get("shut"):
        does.append("his room is locked")
    return (f"{g.get('name') or 'a dwarf'}'s strange mood ends in {g['left']} ticks"
            + (", its materials not to be had" if g.get("hopeless") else "")
            + f", and he may go berserk: {'; '.join(does)}. All let go at once if it succeeds")


def guard_rule(s, ctx, proposals, notes) -> None:
    """What the game's guard does, said."""
    g = _d(_d(_d(s.get("insane_spared")).get("berserk")).get("guard"))
    if _int(g.get("id")) and _int(g.get("left")):
        notes.append(guard_words(g))


FEATURE = {
    "name": "mood_guard",
    "config": CONFIG,
    "rules": [("safety", guard_rule)],
    "classes": {"mood_guard": "defence"},
    "words": {"mood_guard": "soldiers near a strange mood about to fail"},
    "themes": {"mood_guard": "the berserk kept from the others"},
    "limit_exempt": ["mood_guard"],
}
