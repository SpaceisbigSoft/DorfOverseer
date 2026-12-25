"""(item7) The great dangers below that the fort hasn't seen yet.

Why (B, 24 Nov): three forgotten beasts lived in B's caverns (Bonephantom in
Cavern1, Paddlecrevice and Lonelyweird, both fliers, in Cavern2), every one on
tiles the fort had not revealed. The bridge leaves such units out of `deep`
dangers and `others_on_map` threats (the fort can't see them), so the seal
rule saw no beast at all: a seal put on while one showed would have been
opened again "no forgotten beast left in the caverns" with three below, and a
beast that could walk into the fort was not sealed out until it came into
sight. The bridge now sends them apart (`deep.unseen`: kind, layer, whether
it can walk to the dwarves, flier), and the seal rule (planner_threats
_cavern_beasts) uses them:

  * one that can walk to the dwarves is sealed out as a seen one is (no kill
    plan for it: a fight waits until it is seen);
  * any of them keeps the ways down locked (no "no beast left" opening);
  * the rest are said in a note (none can walk to the dwarves).

(item12) C (5 Dec): Knotechoes, a forgotten beast, came hidden into Cavern2
while planters worked Cavern1; for 14 game days nothing was done (it could
not walk to them), then it could, the seal was refused for the dwarves
below, and three civilians were killed. Now an unseen great beast on the map
with citizens in the caverns starts the seal's recall at once (unseen_recall:
the recall burrow calls them up, nothing locked, nobody shut out, no alarm),
held on a Switch ("cavern_recall") while one lives and let go only after the
seal's quiet hold once none is left; and no new cavern work (farm plots,
cavern logging) is begun while one lives.
"""

from __future__ import annotations

from digest import _d, _l

__all__ = ["unseen_great", "unseen_words", "unseen_recall", "recall_on", "recall_release"]

UNSEEN_KINDS = ("forgotten beast", "titan", "megabeast", "demon")   # planner_threats GREAT_KINDS


def unseen_great(s: dict) -> list:
    """The unseen great dangers in the caverns (a forgotten beast anywhere),
    less any held in a lure pocket."""
    held = set(_l(_d(s.get("lures")).get("held_beasts")))
    out = []
    for x in _l(_d(s.get("deep")).get("unseen")):
        if not isinstance(x, dict) or x.get("kind") not in UNSEEN_KINDS or x.get("id") in held:
            continue
        if str(x.get("layer") or "").startswith("Cavern") or x.get("kind") == "forgotten beast":
            out.append(x)
    return out


def unseen_words(rows: list, most: int = 3) -> str:
    """'Bonephantom (forgotten beast, Cavern1), Paddlecrevice (forgotten beast, flies, Cavern2)'"""
    out = []
    for x in rows[:most]:
        name = str(x.get("name") or "a great beast")
        bits = [str(x.get("kind") or "great beast")] + (["flies"] if x.get("flier") else []) + (
            [str(x["layer"])] if x.get("layer") else [])
        out.append(f"{name} ({', '.join(bits)})")
    more = len(rows) - most
    return ", ".join(out) + (f" and {more} more" if more > 0 else "")


def recall_on(s: dict):
    """The bridge's recall burrow holds dwarves now (threats.cavern_recall.on):
    True/False, None when not reported."""
    r = _d(_d(s.get("threats")).get("cavern_recall"))
    return r.get("on") if isinstance(r.get("on"), bool) else None


def unseen_recall(s, cfg, memory, unseen, down, caverns, sealed, proposals, notes, all_caverns="all caverns") -> bool:
    """(item12) A great beast the fort hasn't seen is on the map (none of them
    can walk to the dwarves: the seal rule's own case comes first): every
    citizen below is called up by the seal's recall and nothing is locked
    (seal_cavern recall_only). Renewed each cycle while one lives (the
    bridge's plan would go stale and let them go); no alarm (it can't reach
    them: the alarm flapped for that before). True if proposed."""
    from planner_cavern_ways import recall_for
    unseen = recall_for(s, unseen, down)          # (0.111) not for one parted by rock from where they all are
    if not unseen or all_caverns in sealed:
        return False
    import planner_cavern_seal as pcs
    from planner_core import Proposal
    from planner_switch import Switch
    pcs.note_seen(memory, _abs(s))                # the quiet hold runs from the last one seen
    on = recall_on(s)
    if not down and on is not True:
        return False
    sw = Switch(memory, "cavern_recall", cfg=cfg)
    sw.decide(True, s, observed=on, emergency=True)     # a call up is never held
    act = {"type": "seal_cavern", "layer": all_caverns, "openings": True, "recall": True, "recall_only": True,
           "recall_ticks": pcs.recall_ticks(False, cfg)}
    zs = [(c["z_bottom"], c["z_top"]) for c in caverns
          if isinstance(c, dict) and _isint(c.get("z_top")) and _isint(c.get("z_bottom"))]
    if zs:
        act["z1"], act["z2"] = int(min(min(z) for z in zs)), int(max(max(z) for z in zs))
    who = ", ".join(f"{_d(x).get('name')}" for x in down[:3]) + (f" and {len(down) - 3} more" if len(down) > 3 else "")
    proposals.append(Proposal("seal_cavern", act,
                              f"{unseen_words(unseen)} below the fort, not yet seen: "
                              + (f"call the {len(down)} citizen(s) in the caverns up ({who}) "
                                 if down else "keep the citizens called up out of the caverns ")
                              + "(the recall burrow; nothing locked, no alarm: it can't walk to them yet)", 1))
    sw.expect("seal_cavern", {"type": "seal_cavern", "recall_only": True})
    return True


def recall_release(s, cfg, memory, sealed, proposals, notes, all_caverns="all caverns") -> None:
    """(item12) No great beast left, seen or not, and the caverns not sealed:
    a recall the bridge still holds is let go (seal_cavern open: nothing
    sealed, the plan and the recall dropped) after the seal's quiet hold and
    the Switch's hold."""
    if all_caverns in sealed or recall_on(s) is not True:
        return
    import planner_cavern_seal as pcs
    from planner_core import Proposal
    from planner_switch import Switch
    wait = pcs.quiet_left(memory, _abs(s), cfg)
    if wait > 0:
        notes.append(f"no great beast left on the map: the dwarves called up from the caverns may go down again "
                     f"after a quiet hold ({wait} ticks more)")
        return
    sw = Switch(memory, "cavern_recall", cfg=cfg)
    sw.decide(False, s, observed=True)
    if sw.held:
        notes.append(f"no great beast left: the cavern recall is let go soon ({sw.held_words()})")
        return
    proposals.append(Proposal("seal_cavern", {"type": "seal_cavern", "layer": all_caverns, "open": True},
                              "no great beast left on the map: the dwarves called up from the caverns may go "
                              "down again (the recall let go; nothing was sealed)", 3))
    sw.expect("seal_cavern", {"type": "seal_cavern", "open": True})


def _isint(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _abs(s):
    from planner_core import abs_tick
    return abs_tick(s)
