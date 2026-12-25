"""(0.111, package 1.5 of the release rules: "the way back tried on a copy") The way back to an older version as the last part of a
gauntlet: `way_back` among --dangers.

0.110 has played this copy for a while. Then its keeper is stopped, brain/way_back.py lets go what only this version would
(as docs/overnight.md tells the owner to), and the fort is judged by the game's own fields (lua/ai-scenario-scenes.lua,
`held`: no record of the AI is asked), against how they stood when the copy was loaded:

    fail  something is left by way_back's own word; a dwarf on "only assigned jobs" who was not before; a bridge up that was
          not; somebody cut off; the alarm up
    told  zones asleep, burrows with people, forbidden things: before and after

The game is saved then. With --older FOLDER (a test slot with the older code, scenario_bench.py make-slot) that code plays
`smoke` on this very save afterwards, in a game of its own: five days, no error, no alarm. That is the older version's own word.
"""

from __future__ import annotations

from util import as_list as _l

DAYS = 10


def against(before: dict, after: dict) -> tuple[list[str], list[str]]:
    """(what is held that was not before, what is told beside it)."""
    bad, said = [], []
    unread = [k for k in ("only_assigned", "bridges_up", "cut", "alarm") if after.get(k) is None]
    if unread:
        bad.append(f"could not be read: {', '.join(unread)}")
    new = [i for i in _l(after.get("only_assigned")) if i not in _l(before.get("only_assigned"))]
    if new:
        bad.append(f"{len(new)} dwarf(s) still on \"only assigned jobs\" ({', '.join(map(str, new[:6]))})")
    up = [i for i in _l(after.get("bridges_up")) if i not in _l(before.get("bridges_up"))]
    if up:
        bad.append(f"bridge(s) {', '.join(map(str, up))} still up")
    if (after.get("cut") or 0) > (before.get("cut") or 0):
        bad.append(f"{after['cut']} of the fort's own cut off ({before.get('cut') or 0} before)")
    if after.get("alarm") is True:
        bad.append("the alarm is up")
    for k, words in (("zones_asleep", "zones asleep"), ("forbidden", "things forbidden"), ("burrows", "in burrows")):
        if before.get(k) != after.get(k):
            said.append(f"{words}: {before.get(k)} before, {after.get(k)} now")
    return bad, said


def play(game, before: dict | None) -> dict:
    """The part's row. `game`: the Gauntlet (its slot, its log)."""
    import way_back
    s, lines = game.slot, []

    def say(text):
        lines.extend(str(text).splitlines())
        game.log(str(text))
    row = {"name": "way_back", "outcome": "void", "reasons": [], "lines": lines}
    s.stop_ai()
    code = s.way_back(say) if hasattr(s, "way_back") else way_back.run(s.bridge, True, DAYS, say=say)
    after = s.ask("held", args={})
    if after.get("ok") is not True or not isinstance(before, dict) or before.get("ok") is not True:
        row["reasons"] = [f"what the fort holds could not be read ({after.get('error') or 'nor when it was loaded'})"]
        return row
    bad, said = against(before, after)
    if code == 2:
        row["reasons"] = ["the way back did not run: " + (lines[-1] if lines else "nothing said")]
        return row
    if code == 1:
        bad.insert(0, "something is left by its own word: " + "; ".join(x.strip() for x in lines[-4:]))
    row.update(outcome="fail" if bad else "pass", reasons=bad or ["nothing is held any more, by its own word and by the game's own fields"],
               told=said, before=before, after=after)
    save = s.save_now("the-way-back")
    if save:
        row["kept"] = str(save)                      # (for the older version, or a look: never deleted by the bench)
    return row
