"""(r138 G2) The cavern seal acts in time.

Overnight 28-29 Nov the seal (planner_threats _cavern_beasts, lua/ai-threats-
seal.lua seal_cavern) was refused 43 times "X is down in all caverns: not
sealed while a dwarf is on the far side", most just before a lethal burst:

  * the far side per layer: the bridge refuses only for a citizen in a great
    beast's own cavern layer, or one it can walk to (A 09:13: a dwarf in
    Cavern1, the beast in Cavern2). The planner sends the beasts' layers'
    levels (beast_zs) and ids (their walk groups); a beast whose layer can't
    be told sends none (the whole range, as before);
  * shut_out: the far side not waited on (whoever is below is let back in by
    their gate once no great danger is in the caverns: the seal opens then,
    and the stranded rule opens the AI's cavern gate, open_entrance cavern_ok)
    when the alarm cap is hit, when a beast flies or breaks buildings, or once
    the far-side wait has lasted SEAL_WAIT_TICKS;
  * a far-side refusal raises the alarm at once and is asked again at once
    (no 2-day back-off): the bridge's seal watcher repeats it every 50 ticks;
  * no early reopen: the seal stays while any great danger or forgotten beast
    is on the map (any layer, seen or not), and a quiet hold after the last.

(r140 G7) B, 29 Nov 15:46: the forgotten beast Crawledace (a building
destroyer) came up B's one cavern way, door 609, locked by the seal three
times and found unlocked before each, and killed 21; the alarm came only once
it was inside. A building destroyer near a way down: the seal says its doors
may not hold (`destroyer` in the seal call: a drawbridge on the way raised
too, `holds: false` on the seal's record) and the alarm sounds at once with
the seal (beast_destroyer, seal_may_not_hold).

(fb-round workers, 29 Nov) The dwarves below called up before the lock. F6:
in seven of the worst bursts the first victims worked in Cavern1, and a
building destroyer (every forgotten beast) had the seal lock at once "no wait
for the dwarves below" (D 18:19 a miner, B 19:06 a scribe, then a diagnoser,
shut out in the beast's layer). Now every citizen on a cavern tile is called
up by the seal itself (lua/ai-cavern-recall.lua: a burrow of the fort's
inside, no whole-fort alarm; they stay burrowed until the seal opens, so no
new cavern work), and the seal waits for them `recall_ticks`: RECALL_TICKS_NEAR
when a beast can come at one of them (its layer, its walk, a layer that can't
be told), RECALL_TICKS_FAR otherwise; it locks at once when a beast comes
within RECALL_NEAR_TILES of a way down (the seal watcher every 50 ticks).
"""

from __future__ import annotations

from digest import _d, _l
from util import is_num as _num

__all__ = ["SEAL_WAIT_TICKS", "SEAL_QUIET_TICKS", "seal_book", "beast_far_side", "beast_breaks_out",
           "great_on_map", "far_side_refused", "wait_since", "quiet_left", "note_seen", "unseen_flier_walks",
           "DESTROYER_ALARM_TILES", "beast_destroyer", "seal_may_not_hold",
           "RECALL_TICKS_NEAR", "RECALL_TICKS_FAR", "RECALL_NEAR_TILES", "RECALLING", "recall_ticks",
           "recall_refused", "recall_words", "NOT_HELD", "not_held_refused"]

SEAL_WAIT_TICKS = 200       # a far-side refusal this old: sealed with shut_out (lua SEAL_WAIT_TICKS)
SEAL_QUIET_TICKS = 400      # the seal opens no sooner after the last great danger was on the map
FAR_SIDE = "on the far side"
GREAT_KINDS = ("forgotten beast", "titan", "megabeast", "demon")
DESTROYER_ALARM_TILES = 40  # (r140 G7) a building destroyer this near a dwarf: the alarm with the seal
RECALL_TICKS_NEAR = 300     # (fb-round) the dwarves below waited on this long when a beast can come at them
RECALL_TICKS_FAR = 1200     # ... and this long when none can (another layer; ~1 game day)
RECALL_NEAR_TILES = 25      # a beast this near a way down (a level counts 3): the seal locks now
RECALLING = "called up;"    # the bridge's words for a seal waiting on a recall (lua/ai-threats-seal.lua)
NOT_HELD = "NOT HELD"       # (G1) the bridge's words for a cavern way its door alone guards (lua/ai-cavern-plug.lua)


def seal_book(memory) -> dict:
    """memory.cavern_seal ({wait, seen}), made when missing; {} without memory."""
    if memory is None:
        return {}
    b = getattr(memory, "cavern_seal", None)
    if not isinstance(b, dict):
        b = {}
        try:
            memory.cavern_seal = b
        except AttributeError:
            pass
    return b


def beast_far_side(great: list, caverns: list):
    """(beast_zs, beast_ids): each great beast's cavern layer's levels [lo, hi]
    and the ids; beast_zs None when any beast's layer isn't a known cavern
    layer (the far side then the whole range, as before)."""
    rng = {}
    for c in caverns:
        if isinstance(c, dict) and _num(c.get("z_top")) and _num(c.get("z_bottom")):
            rng[c.get("name")] = [int(min(c["z_top"], c["z_bottom"])), int(max(c["z_top"], c["z_bottom"]))]
    zs, ids, unknown = [], [], False
    for b in great:
        b = _d(b)
        if isinstance(b.get("id"), int) and not isinstance(b.get("id"), bool):
            ids.append(b["id"])
        r = rng.get(b.get("layer"))
        if r is None:
            unknown = True                       # (0.111: the ids of those after it all the same)
        elif r not in zs:
            zs.append(r)
    return (None if unknown else zs or None), ids


def _row(s: dict, bid) -> dict:
    for o in _l(_d(s.get("others_on_map")).get("threats")):
        if isinstance(o, dict) and bid is not None and o.get("id") == bid:
            return o
    return {}


def beast_breaks_out(s: dict, great: list) -> str:
    """Why no door or wait holds it: 'X flies' / 'X breaks buildings', or ''."""
    for b in great:
        b = _d(b)
        r = _row(s, b.get("id"))
        name = b.get("name") or r.get("name") or "a great beast"
        if any(x.get("flier") or x.get("flies") for x in (b, r)):
            return f"{name} flies"
        if any(x.get("destroyer") for x in (b, r)):
            return f"{name} breaks buildings"
    return ""


def great_on_map(s: dict) -> list:
    """Every loose great danger or forgotten beast on the map, any layer but
    the underworld's (its demons live there for good), seen or not: deep
    dangers and unseen, a forgotten beast among the threats rows, the hidden
    great. A beast a lure pocket holds is cut off: left out."""
    held = set(_l(_d(s.get("lures")).get("held_beasts")))
    d, o = _d(s.get("deep")), _d(s.get("others_on_map"))
    out, ids = [], set()

    def add(x):
        if x.get("id") in held or x.get("caged") or str(x.get("layer") or "") == "Underworld":
            return
        if x.get("id") is not None:
            if x["id"] in ids:
                return
            ids.add(x["id"])
        out.append(x)
    for x in _l(d.get("dangers")) + _l(d.get("unseen")):
        if isinstance(x, dict) and x.get("kind") in GREAT_KINDS:
            add(x)
    for x in _l(o.get("threats")):
        if isinstance(x, dict) and "ForgottenBeast" in _l(x.get("kinds")):
            add(x)
    for x in _l(o.get("hidden_great")):
        if isinstance(x, dict):
            add(x)
    return out


def far_side_refused(memory, now) -> int | None:
    """A seal refused for a dwarf on the far side: the refusal's tick (the
    earliest), and the refusal dropped so the seal is asked again at once (no
    back-off: the bridge's watcher repeats it meanwhile). None if none."""
    refs = getattr(memory, "refusals", None) if memory is not None else None
    if not isinstance(refs, dict):
        return None
    at = None
    for k in [k for k, r in refs.items() if isinstance(k, str) and k.startswith("seal_cavern:")
              and isinstance(r, dict) and FAR_SIDE in str(r.get("why") or "")]:
        t = refs.pop(k).get("at")
        if isinstance(t, int) and not isinstance(t, bool):
            at = t if at is None else min(at, t)
        elif at is None:
            at = now
    return at


def wait_since(memory, now, refused_at=None, start=False):
    """The far-side wait's first tick (kept in memory.cavern_seal["wait"]):
    begun by a refusal (refused_at) or by the planner (start: citizens down
    where the beast is). None when no wait runs."""
    b = seal_book(memory)
    w = b.get("wait")
    w = w if isinstance(w, int) and not isinstance(w, bool) and isinstance(now, int) and w <= now else None
    for t in (refused_at, now if start else None):
        if isinstance(t, int):
            w = t if w is None else min(w, t)
    if w is not None and memory is not None:
        b["wait"] = w
    return w


def wait_over(memory, now, refused_at=None, start=False, ticks=None) -> bool:
    """The far-side wait has run `ticks` (SEAL_WAIT_TICKS when not given; a
    recall's own wait is recall_ticks)."""
    w = wait_since(memory, now, refused_at, start)
    limit = ticks if _num(ticks) and not isinstance(ticks, bool) else SEAL_WAIT_TICKS
    return w is not None and isinstance(now, int) and now - w >= limit


def recall_ticks(risk: bool, cfg=None) -> int:
    """(fb-round) How long the seal waits for the dwarves it called up:
    `seal_recall_near_ticks` when a beast can come at one of them (risk),
    `seal_recall_far_ticks` otherwise."""
    c = _d(cfg)
    v = c.get("seal_recall_near_ticks", RECALL_TICKS_NEAR) if risk else c.get("seal_recall_far_ticks", RECALL_TICKS_FAR)
    return int(v) if _num(v) and not isinstance(v, bool) and v >= 0 else (RECALL_TICKS_NEAR if risk else RECALL_TICKS_FAR)


def recall_refused(memory) -> int:
    """(fb-round) The seal's "called up; ..." answers (it waits on a recall,
    the seal watcher repeats it every 50 ticks) dropped from the refusals, so
    the planner asks again at once (no back-off) and raises no alarm for them.
    How many were dropped."""
    refs = getattr(memory, "refusals", None) if memory is not None else None
    if not isinstance(refs, dict):
        return 0
    keys = [k for k, r in refs.items() if isinstance(k, str) and k.startswith("seal_cavern:")
            and isinstance(r, dict) and RECALLING in str(r.get("why") or "")]
    for k in keys:
        refs.pop(k, None)
    return len(keys)


def not_held_refused(memory, now=None) -> int:
    """(G1, 2 Dec) The seal's answers that the cavern way would not hold ("NOT
    HELD": no working drawbridge, its door alone; the bridge walls it shut
    then, lua/ai-cavern-plug.lua) dropped from the refusals, so the seal is
    asked again at once (no back-off while the plug is built), and the tick
    kept in memory.cavern_seal["not_held"] (the plug's emergency,
    planner_cavern_plug). How many were dropped."""
    refs = getattr(memory, "refusals", None) if memory is not None else None
    if not isinstance(refs, dict):
        return 0
    keys = [k for k, r in refs.items() if isinstance(k, str) and k.startswith("seal_cavern:")
            and isinstance(r, dict) and NOT_HELD in str(r.get("why") or "")]
    for k in keys:
        refs.pop(k, None)
    if keys and isinstance(now, int):
        seal_book(memory)["not_held"] = now
    return len(keys)


def recall_words(result: dict) -> str:
    """(fb-round) A seal result's recall line: who was called up, how many
    were still below at the lock, how long the seal waited ("" if none)."""
    r = _d(_d(result).get("recall"))
    if not r:
        return ""
    names = [str(x) for x in _l(r.get("names")) if x][:4]
    out = f"{r.get('below', 0)} citizen(s) in the caverns called up"
    if names:
        out += f" ({', '.join(names)})"
    if _num(r.get("waited")):
        out += f", the seal waited {int(r['waited'])} ticks"
    if r.get("lock_why"):
        out += f" ({r['lock_why']})"
    left = _d(result).get("left_below")
    if _num(left) and left:
        out += f"; {int(left)} still below at the lock, let back in by their gate once the caverns hold no great danger"
    return out


def note_seen(memory, now) -> None:
    """A great danger is on the map now (the quiet hold runs from the last)."""
    if memory is not None and isinstance(now, int):
        seal_book(memory)["seen"] = now


def quiet_left(memory, now, cfg=None) -> int:
    """Ticks of the quiet hold still to run since a great danger was last on
    the map (0: none on record, or over)."""
    hold = _d(cfg).get("seal_quiet_ticks", SEAL_QUIET_TICKS)
    seen = seal_book(memory).get("seen")
    if not isinstance(seen, int) or isinstance(seen, bool) or not isinstance(now, int) or seen > now:
        return 0
    return max(0, int(hold) - (now - seen))


def unseen_flier_walks(x: dict, caverns: list, open_way: bool) -> bool:
    """An unseen great beast counts as one that can walk to the dwarves when it
    can, or when it flies and a way into the caverns stands open (E 10:50)."""
    if x.get("can_reach_dwarves") is True:
        return True
    return bool(x.get("flier") or x.get("flies")) and open_way and any(_d(c).get("open") for c in caverns)


def beast_destroyer(s: dict, great: list, caverns: list, cfg=None) -> str:
    """(r140 G7) The name of the first great beast below that breaks buildings
    and is near enough to come up a way down ("" if none): its threats row's
    distance to the nearest dwarf within `seal_destroyer_alarm_tiles`, or (no
    distance read) its layer one with a way down on record (`open`), or a
    layer that can't be told (a forgotten beast in the fort's own levels)."""
    near = _d(cfg).get("seal_destroyer_alarm_tiles", DESTROYER_ALARM_TILES)
    ways = {_d(c).get("name") for c in caverns if _d(c).get("open")}
    known = {_d(c).get("name") for c in caverns}
    for b in great:
        b = _d(b)
        r = _row(s, b.get("id"))
        if not any(x.get("destroyer") for x in (b, r)):
            continue
        name = str(b.get("name") or r.get("name") or "a great beast")
        dist = r.get("distance_to_nearest_dwarf")
        if _num(dist) and not isinstance(dist, bool):
            if dist <= near:
                return name
            continue
        layer = b.get("layer") or r.get("layer")
        if layer in ways or layer not in known:
            return name
    return ""


def seal_may_not_hold(t: dict) -> str:
    """(r140 G7) The building destroyer a seal on record may not hold against
    ("" if every seal holds): the threats report's sealed rows (`holds` false)."""
    for row in _d(_d(t).get("sealed")).values():
        if isinstance(row, dict) and row.get("holds") is False:
            return str(row.get("destroyer") or "a building destroyer")
    return ""
