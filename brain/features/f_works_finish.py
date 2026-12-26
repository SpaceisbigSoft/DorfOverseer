"""(0.110 3.5) Works that finish (lua/ai-feat-works_finish.lua).

The night of 24 Dec: C's irrigation was dug for 220 days and given up behind a workshop put on its plug; B's stood at
"digging" 290 days with 35 tiles left; A's well at 49 of 59 tiles after 877.

  ground   the tiles of every work are kept out of every search for a site (the bridge's side)
  digging  the crew takes a work's tiles before a level's, those of one that has stood `works_finish_first_days` before all;
           a tile the game took the mark off is marked again
  stale    (0.114) all other marked digging nobody touches: found, its cause said and mended (brain/dig_stale.py)
  line     every work under way: stage, days since anything of it moved, what it waits for; said from
           `works_finish_say_days` on, and in the journal once at `works_finish_stand_days`
The list for others: s["_works"] = [{id, name, stage, left, days, blocker}].
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick
from util import int_or_none as _int

CONFIG = {
    "works_finish_on": True,
    "works_finish_first_days": 7,         # nothing of it moved so long: its digging goes before all other
    "works_finish_say_days": 7,
    "works_finish_stand_days": 28,
    "works_finish_stale_on": True,        # (0.114) any other marked digging nobody touches (brain/dig_stale.py)
    "works_finish_touch_days": 5,         # untouched so long: one level sooner; so again, to 2; then two of its tiles "do now"
    "works_finish_move_days": 14,         # a defence work nobody can get to, or whose stone DF refuses: another place
    "works_finish_end_days": 84,          # (0.111) a landmark's lower level nobody can get into, the one above long done: given up
}
STAGED = ("well", "landmark", "way_in")       # levels with rules of their own: dig_owner says nothing of them
OVER = ("done", "retired", "running", "none", "refused", "built", "ready", "capped", "bridge_given_up")
FREE = {"Floodgate": "floodgates_free", "Lever": "mechanisms_free", "Hatch": "hatches_free", "GrateWall": "grates_free"}
WAY_WORDS = {"lever_building": "its lever is not built", "hatch_building": "its hatch is not built", "linking": "nobody has linked its lever",
             "door_building": "its door is not built", "bridge_building": "its drawbridge is not built",
             # (0.112) to be placed yet: the step is asked for when its parts and the cavern allow it
             "lever": "its lever is to be placed", "hatch": "its hatch is to be placed", "link": "its lever waits for mechanisms or a linker",
             "bridge": "its drawbridge is to be placed", "bridge_lever": "its drawbridge's lever is to be placed",
             "bridge_link": "its drawbridge's lever waits for mechanisms or a linker",
             "bridge_lever_building": "its drawbridge's lever is not built", "bridge_linking": "nobody has linked its drawbridge"}


def _sec(s: dict, k: str) -> dict:
    v = _d(s.get(k))
    return {} if "error" in v or k in _d(s.get("_errors")) else v


def why_no_digging(s: dict, cfg: dict) -> str:
    """What keeps the miners from a work's tiles, as far as the report tells."""
    from dig_keepers import digs_on
    lb, crew = _sec(s, "labor"), _sec(s, "dig_crew")
    if s.get("civ_alert") is True:
        return "the alarm keeps the miners in the shelter"
    if lb.get("picks") == 0:
        return "the fort has no pick a civilian may use"
    if lb.get("miners") == 0:
        return "nobody in the fort is a miner"
    if not digs_on(s, cfg):
        return "drink or meals are short: the miners brew, plant and cook"
    if _int(crew.get("reach")) == 0 and _int(crew.get("waiting")):
        return "no dig job is in the crew's reach"
    return "no miner has taken its tiles"


def _parts(row: dict) -> str:
    wait = [str(k) for k in _l(row.get("build_wait"))]
    if not wait:
        return ""
    none = [k for k in wait if row.get(FREE.get(k, "")) == 0]
    return ("no " + " and no ".join(sorted(set(none))).lower() + " free for it" if none
            else "nobody has built its " + ", ".join(sorted(set(wait))).lower())


def furnish_wait(s: dict, p: dict) -> str:
    """(0.112) What a level's pieces wait for, by the watch over what is built (25 Dec: two wells stood 20 to 30 days
    with "its pieces are being built" while nobody had come)."""
    from features.f_finished import unbuilt
    fur = _d(p.get("furnish"))
    rows = [r for r in unbuilt(s) if r["level"] == p.get("id") and r["cause"] != "building"]
    if rows:
        r = max(rows, key=lambda r: r["days"])
        why = {"parts": f"waits for a {r['thing']}", "workers": f"nobody has the labour {r['thing']}", "reach": "no dwarf can get to it",
               "mark": "a smoothing mark lies under it"}.get(r["cause"], r["thing"] or r["cause"])
        if s.get("civ_alert") is True and r["cause"] == "idle":
            why = "the alarm keeps the builders in the shelter"
        return f"{len(rows)} piece(s) unbuilt, the {r['kind']} for {r['days']} days: {why}"
    if s.get("civ_alert") is True:
        return "the alarm keeps the builders in the shelter"
    left = (_int(fur.get("placed")) or 0) - (_int(fur.get("done")) or 0)
    return f"{left} of its pieces are being built" if left > 0 else "it is closed at the next look"


def breach_wait(s: dict, cfg: dict, way: dict) -> str:
    """(0.112) What the last tile into the cavern waits for, as planner_cavern_way asks it."""
    from planner_cavern_plug import breach_held
    from planner_cavern_way import _held_below
    from planner_cavern_ways import breach_waits
    held = _held_below(s, way)
    if held:
        return str(held)
    if breach_held(way):
        return "its drawbridge is not built and linked"
    if way.get("doors_free") == 0:
        return "no door is free for its end"
    return str(breach_waits(s, cfg, way) or "its last tile is to be marked")


def works(s: dict, cfg: dict) -> list:
    """Every big work under way: {id, name, stage, left, blocker, sig}."""
    from planner_slots import cut_off
    from planner_water import STAGE_WORDS, WORK_WORDS
    out = []

    def add(id_, name, stage, left, blocker, *more):
        out.append({"id": id_, "name": name, "stage": stage, "left": left, "blocker": blocker,
                    "sig": "|".join(str(x) for x in (stage, left, *more))})
    ww = _sec(s, "waterworks").get("works")
    for id_, r in sorted(_d(ww).items()):
        if not isinstance(r, dict) or r.get("stage") in OVER:
            continue
        stage, left = str(r.get("stage")), _int(r.get("dig_left"))
        if r.get("shut"):
            why = f"its floodgate was shut ({r['shut']})"
        elif r.get("why"):
            why = str(r["why"])
        elif stage == "digging" and left:
            why = f"the game took the mark off {r['dig_again']} of its tiles" if _int(r.get("dig_again")) else why_no_digging(s, cfg)
        elif stage == "building":
            why = _parts(r) or "its pieces"
        else:
            why = STAGE_WORDS.get(stage, stage)
        name = f"the {r['shop']} over the magma" if r.get("shop") else WORK_WORDS.get(r.get("kind"), str(id_))
        add(str(id_), name, stage, left if stage == "digging" else _int(r.get("build_left")), why, r.get("depth"), r.get("wet"), r.get("gate"))
    cis = _d(_sec(s, "water").get("cistern_status"))
    if cis.get("stage") and cis["stage"] not in OVER:
        left = _int(cis.get("dig_left"))
        why = (str(cis.get("link_why") or cis.get("why") or "") or (why_no_digging(s, cfg) if left else "")
               or ("no floodgate free for it" if cis.get("floodgates_free") == 0 and cis["stage"] == "build" else "its next step"))
        add("cistern", "the cistern", str(cis["stage"]), left, why, cis.get("level"), cis.get("depth"))
    lake = _sec(s, "lake_cistern")
    if lake.get("stage") and lake["stage"] not in OVER:
        left = _int(lake.get("dig_left"))
        add("lake_cistern", "the sealed cistern by the cavern lake", str(lake["stage"]), left,
            str(lake.get("why") or "") or (why_no_digging(s, cfg) if left else "its next step"))
    way = _sec(s, "cavern_way")
    if way.get("state") and way["state"] not in OVER:
        left = _int(way.get("dig_left"))
        try:
            last = breach_wait(s, cfg, way) if way["state"] == "breach" else ""
        except Exception:  # noqa: BLE001  (an odd report: only its words are lost)
            last = ""
        why = str(way.get("why") or "") or last or WAY_WORDS.get(way["state"]) or (why_no_digging(s, cfg) if way["state"] in ("dig", "digging") else "its next step")
        add("cavern_way", "the way into the cavern", str(way["state"]), left, why)
    des = _sec(s, "descent")
    if des.get("state") in ("working", "blocked"):
        left = (_int(des.get("steps")) or 0) - (_int(des.get("steps_done")) or 0)
        add("descent", "the stair past the cavern", des["state"], left, str(des.get("why") or "") or why_no_digging(s, cfg))
    home = _d(_sec(s, "mansions").get("now"))
    if home.get("stage"):                       # (0.118) 40 days at its first stage in the eighth game, and no line said so
        add("mansion", "the larger home", str(home["stage"]), None, str(home.get("waits") or "its next step"))
    for p in _l(_sec(s, "projects").get("open")):
        if not isinstance(p, dict) or p.get("kind") not in STAGED or _int(p.get("id")) is None:
            continue
        dig = _d(p.get("dig"))
        if p.get("phase") == "dig":
            left = max(0, (_int(dig.get("total")) or 0) - (_int(dig.get("dug")) or 0))
            waiting = [str(w) for w in _l(dig.get("waiting"))]
            chk = dig.get("well_check")                  # ({cause, text}, not words: 25 Dec the note showed the raw table)
            chk = chk.get("text") or chk.get("cause") if isinstance(chk, dict) else chk
            fill = _d(p.get("filling"))
            why = (str(chk)[:160] if chk else
                   # (0.115)
                   f"it is dug, and filled by bucket ({_int(fill.get('depth')) or 0}/7)" if fill else
                   # (0.111) B's Deep Tombs: 73 days at 0 of 145, one of two building slots, and no line said so
                   "its stair is lost and is marked again" if _int(dig.get("redig_due")) else
                   "its way down is marked and nobody has cut it yet" if dig.get("way_waits") else
                   "no dwarf can get to where its digging starts" if cut_off(p, dig, waiting) else
                   f"{dig['held']} of its tiles are held back till the shaft under them is safe" if _int(dig.get("held")) and _int(dig.get("held")) >= left else
                   f"DF calls its digging off ({waiting[0]})" if waiting and all("damp" in w or "warm" in w for w in waiting) else
                   why_no_digging(s, cfg))
        else:
            left = sum(n for n in _d(_d(p.get("furnish")).get("waiting")).values() if isinstance(n, int))
            why = "waits for " + ", ".join(sorted(_d(_d(p.get("furnish")).get("waiting")))) if left else furnish_wait(s, p)
        kind = p["kind"]
        name = {"well": "the well", "landmark": f"the landmark {_d(p.get('summary')).get('landmark') or ''}".rstrip()
                + (f", level {_d(p.get('summary')).get('level')}" if _int(_d(p.get('summary')).get("level")) else ""),
                "way_in": "the way in"}[kind]
        add(f"{kind}:{p['id']}", f"{name} (project {p['id']})", str(p.get("phase")), left, why, dig.get("dug"), *([_d(p.get("filling")).get("depth")] if p.get("filling") else []), *(["way"] if dig.get("way_waits") else []))
    return out


def follow(s: dict, ext: dict, now: int, cfg: dict) -> list:
    """The works with `days`: since anything of them moved."""
    was, new = _d(ext.get("at")), {}
    rows = works(s, cfg)
    for r in rows:
        w = _d(was.get(r["id"]))
        t = w.get("t") if w.get("sig") == r["sig"] and isinstance(w.get("t"), int) and w["t"] <= now else now
        new[r["id"]] = {"sig": r["sig"], "t": t, "told": w.get("told") is True and t == w.get("t")}
        r["days"] = (now - t) // TICKS_PER_DAY
    # (a section not read this once: its clock is kept, not begun anew)
    broken = {"waterworks", "water", "cavern_way", "descent", "projects", "lake_cistern", "mansions"} & {
        k for k in set(_d(s.get("_errors"))) | {k for k in s if isinstance(s.get(k), dict) and "error" in s[k]}}
    if broken:
        new = {**was, **new}
    ext["at"] = new
    s["_works"] = [{k: v for k, v in r.items() if k != "sig"} for r in rows]
    return rows


def line(r: dict) -> str:
    left = f", {r['left']} left" if r.get("left") else ""
    return f"{r['name']}: {r['stage'].replace('_', ' ')}{left}, nothing moved for {r['days']} days: {r['blocker']}"


def shut_out(s: dict, cfg: dict, rows: list, proposals: list) -> None:
    """A landmark's level with nothing dug and no way in, though none of its landmark is dug any more: its way down
    could not be cut again. It held one of two building slots for 336 days (A 84, B 87 on 24 Dec)."""
    from planner_slots import cut_off
    open_ = {p["id"]: p for p in _l(_sec(s, "projects").get("open")) if isinstance(p, dict) and _int(p.get("id")) is not None}
    for r in rows:
        p = open_.get(int(r["id"].split(":")[1])) if r["id"].startswith("landmark:") and r["days"] >= cfg["works_finish_end_days"] else None
        dig = _d(_d(p).get("dig"))
        if not p or p.get("phase") != "dig" or _int(dig.get("dug")) != 0 or _int(dig.get("redig_due")) or dig.get("way_waits") or not cut_off(p, dig, []):
            continue
        name = _d(p.get("summary")).get("landmark")
        if any(q is not p and q.get("kind") == "landmark" and q.get("phase") == "dig" and _d(q.get("summary")).get("landmark") == name
               for q in open_.values()) or any(_d(q.action).get("project_id") == p["id"] for q in proposals):
            continue
        proposals.append(Proposal("works_end", {"type": "cancel_project", "project_id": p["id"]},
                                  f"{line(r)}, and nothing else of it is being dug: given up, its building slot goes to what waits", 5))


def well_stays(cfg: dict, rows: list, proposals: list) -> None:
    """(0.112) A well dug and not built is no well: closed "to free its slot" (it holds none, it is a small need's), it was
    forgotten and the next one dug beside it, unbuilt likewise (25 Dec, 94 and 97 at x68 and x69). It stays on the list,
    its cause said and its piece built first, for works_finish_end_days."""
    young = {int(r["id"].split(":")[1]) for r in rows if r["id"].startswith("well:") and r["stage"] == "furnish"
             and r["days"] < cfg["works_finish_end_days"]}
    proposals[:] = [q for q in proposals if not (_d(q.action).get("type") == "finish_project" and _d(q.action).get("stalled")
                                                 and _d(q.action).get("project_id") in young)]


def finish_rule(s, ctx, proposals, notes) -> None:
    cfg = {**ctx.cfg, **{k: ctx.cfg.get(k, v) for k, v in CONFIG.items()}}
    ext, sec = ctx.memory.ext["works_finish"], _sec(s, "works_finish")
    rows = sorted(follow(s, ext, ctx.now, cfg), key=lambda r: (-r["days"], r["id"]))
    notes.extend(line(r) for r in rows if r["days"] >= cfg["works_finish_say_days"])
    shut_out(s, cfg, rows, proposals)
    well_stays(cfg, rows, proposals)
    if not isinstance(sec.get("mode"), bool):
        return                                      # (an older game script: only told)
    first = sorted(r["id"] for r in rows if r["days"] >= cfg["works_finish_first_days"] and r["left"]
                   and r["stage"] in ("digging", "dig", "working") and ":" not in r["id"].replace("magma:", ""))[:8]
    # (0.114) `wanted` only for a game script that tells it
    want = {"wanted": bool(cfg["works_finish_stale_on"])} if isinstance(sec.get("wanted"), bool) else {}
    if want.get("wanted"):
        import dig_stale
        dig_stale.rule(s, ctx.memory, cfg, ctx.now, proposals, notes, why_no_digging(s, cfg))
    if sec["mode"] is not True or sorted(str(x) for x in _l(sec.get("first"))) != first or want and want["wanted"] != sec["wanted"]:
        proposals.append(Proposal("works_mode", {"type": "works_mode", "on": True, "first": first, **want},
                                  "the digging of " + ", ".join(r["name"] for r in rows if r["id"] in first) + " goes before all other: it stands still"
                                  if first else "the ground of the big works is kept out of every search for a site (works_finish_on)", 4))


MONTH = 28                        # days between two counts of what was dug


def dig_month(s: dict, ext: dict, now: int) -> list:
    """(0.117) How many tiles were dug in 28 days, by whom, and which levels stood: nothing counted it, so the aim of 1,000 a
    year (release 1.9) could only be guessed from the levels' sizes."""
    sec = _sec(s, "works_finish")
    n = _int(sec.get("dug"))
    if n is None:
        return []
    b = ext.get("dug") if isinstance(ext.get("dug"), dict) else {}
    if not isinstance(b.get("from"), int) or b["from"] > now:                     # (first count, or an older save)
        ext["dug"] = {"from": now, "sum": 0, "last": n}
        return []
    last = _int(b.get("last")) or 0
    b.update(sum=(_int(b.get("sum")) or 0) + (n - last if n >= last else n), last=n)       # (loaded again: counted from nought)
    ext["dug"], days = b, (now - b["from"]) // TICKS_PER_DAY
    if days < MONTH:
        return []
    crew = _sec(s, "dig_crew")
    looks = _d(crew.get("looks"))
    share = round(100 * (_int(looks.get("dig")) or 0) / looks["all"]) if _int(looks.get("all")) else None
    stood = sorted(((c.get("days", 0), c.get("id"), c.get("cause")) for c in _l(s.get("_dig_causes")) if isinstance(c, dict)), reverse=True)[:4]
    others = [{"job": str(o.get("job")), "n": _int(o.get("n"))} for o in _l(crew.get("others")) if isinstance(o, dict)][:3]
    row = {"kind": "dig_month", "others": others, "days": days, "tiles": b["sum"], "marks": _int(sec.get("marks")), "crew": _int(crew.get("n")), "digs_pct": share,
           "stands": [{"id": i, "days": d, "cause": c} for d, i, c in stood],
           "text": f"dug in {days} days: {b['sum']} tiles; {_int(sec.get('marks')) or 0} are marked; the digging crew of {_int(crew.get('n')) or 0}"
                   + (f" dug at {share}% of the looks" if share is not None else "")
                   + (f" (its other work: {', '.join(o['job'] for o in others)})" if others else "")
                   + ("; without a tile: " + ", ".join(f"project {i} {d} days ({c})" for d, i, c in stood) if stood else "")}
    ext["dug"] = {"from": now, "sum": 0, "last": n}
    return [row]


def journal(s, memory) -> list:
    """A work that has stood works_finish_stand_days, once each time; every four weeks what was dug."""
    ext = _d(_d(getattr(memory, "ext", None)).get("works_finish"))
    at = _d(ext.get("at"))
    out = dig_month(s, ext, abs_tick(s)) if isinstance(s.get("date"), dict) else []
    for r in _l(s.get("_works")):
        if len(out) >= 6:                       # (the rest next time: told once, never dropped)
            break
        k = at.get(r.get("id"))
        if isinstance(k, dict) and r.get("days", 0) >= CONFIG["works_finish_stand_days"] and not k.get("told"):
            k["told"] = True
            out.append({"kind": "work", "state": "stands", "id": r["id"], "stage": r["stage"], "days": r["days"],
                        "blocker": r["blocker"], "text": line(r)})
    return out[:6]


def off(s, ctx, proposals, notes) -> None:
    if _sec(s, "works_finish").get("mode") is True:
        proposals.append(Proposal("works_mode", {"type": "works_mode", "on": False}, "works_finish_on is off", 6))


def record(action, reply, memory, now) -> None:
    import dig_stale
    dig_stale.record(action, reply, memory, now)


FEATURE = {
    "name": "works_finish",
    "config": CONFIG,
    "rules": [("works", finish_rule)],
    "off": off,
    "record": record,
    "journal": journal,
    "classes": {"works_mode": "survival", "works_end": "expansion", "dig_stale": "expansion"},
    "sections": {"works_finish": {}},
    "words": {"works_mode": "keep the big works' ground free and dig them first", "dig_stale": "dig sooner what nobody has touched"},
    "themes": {"works_mode": "works that finish", "dig_stale": "works that finish"},
    "limit_exempt": ["works_mode"],
}
