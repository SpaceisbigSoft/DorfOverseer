"""(0.110, split out of planner_missions) Each mission followed out and home: the journal, the
chronicle, the counts and the digest's line."""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import TICKS_PER_DAY, abs_tick
from planner_messenger import _q, note_messenger_trips, note_send_runs
from planner_missions_base import JOURNAL_MAX, MISSION_WORDS, TRACK_MAX, _away_squads, _m, _seen
from planner_missions_stops import note_unreachable
from planner_missions_way import note_departures
from util import int_or_none as _int


def _fort_missions_out(s: dict) -> list:
    """The fort's missions out but the messenger's (DIPLOMACY): a controller
    with the fort's squads, or a squad under a controller. (0.105.48, K9) A
    squad with no controller is never a mission out, whatever its `away`
    says (the audit: 'away: 1' with nobody out blocked every mission)."""
    ms = _m(s)
    away = _away_squads(s)
    out = [c for c in _l(ms.get("controllers")) if isinstance(c, dict) and c.get("goal") != "DIPLOMACY"
           and (any(x in away for x in _l(c.get("squads"))) or (_int(c.get("away")) or 0) > 0)]
    if not out:
        out = [q for q in away.values() if _int(q.get("controller")) is not None]
    return out


# --- following a mission to its return -----------------------------------------------

LISTED_MAX = 10          # lua/ai-missions.lua MAX_CONTROLLERS
GOAL_FROM_DF = (("RESCUE", "rescue"), ("ARTIFACT", "recover_artifact"), ("EXPLORE", "explore"),
                ("TRIBUTE", "tribute"), ("RAID", "raid"), ("PILLAGE", "pillage"), ("CONQUER", "conquer"))
# (0.105.39 review) a SITE_INVASION's intent (invasion_intent_type, the
# report's controllers[].intent) -> our goal
INTENT_GOAL = {"EXPLORE": "explore", "RAID": "raid", "PILLAGE": "pillage", "DEMAND_TRIBUTE": "tribute",
               "TRIBUTE": "tribute", "TAKE_OVER_SITE": "conquer", "CONQUER": "conquer"}


def _goal_of(c: dict, send: dict) -> str:
    """Our goal name for a controller: the sender's run that made it, else from
    DF's goal name (a SITE_INVASION by its intent), else a run to the same
    site, else 'invasion' or DF's name in lower case."""
    runs = [_d(o) for o in (_d(send.get("last_by_goal")) or {"_": send.get("last")}).values()]
    runs = [o for o in runs if o.get("result") == "sent" and o.get("goal")]
    for o in runs:                   # (0.110) the run that made this very controller
        if o.get("sent_ac") is not None and o.get("sent_ac") == c.get("id"):
            if o.get("intent_mismatch") and (g := INTENT_GOAL.get(str(c.get("intent") or "").upper())):
                return g             # (0.118) DF sent them on other orders than were asked: told as what it is
            return str(o["goal"])
    df = str(c.get("goal") or "")
    if "INVASION" in df.upper():
        g = INTENT_GOAL.get(str(c.get("intent") or "").upper())
    else:
        g = next((g for k, g in GOAL_FROM_DF if k in df.upper()), None)
    if g:
        return g
    for o in runs:                   # DF's own words say nothing: a run to the same site
        if o.get("site_id") == c.get("site_id"):
            return str(o["goal"])
    if "INVASION" in df.upper():
        return "invasion"
    return game_text(df.lower() or "unknown", 24)


def note_missions(s: dict, memory, cfg=None) -> list[str]:
    """(0.105.39; planner.note_cycle, before planning) Each of the fort's
    missions followed out and back: counted when first seen, and when its
    controller is gone or its squads are home again, a journal entry and a
    chronicle line from the reports and spoils that came back (game text,
    quoted, cut short); rescues and recoveries counted when the citizen or
    artifact it went for is no longer a target. Returns notes."""
    if memory is None:
        return []
    import chronicle
    ms = _m(s)
    seen = _seen(memory)
    note_unreachable(s, memory)          # (0.105.47) DF's INACCESSIBLE remembered per site
    from planner_raids import note_raids
    note_raids(s, memory)                # (0.105.47, J17) sites first seen, traders, the last attack
    dep_notes = note_departures(s, memory)   # (0.105.47) set out yet? (before `out` is updated below)
    # (0.105.47) a way opened for a set-up mission (the gate hold "ac <id>"): once per mission
    tried = seen.get("way_opened")
    if not isinstance(tried, list):
        tried = seen["way_opened"] = []
    for h in _l(_d(ms.get("way_out")).get("holds")):
        k = str(_d(h).get("key") or "")
        if k.startswith("ac ") and k[3:] not in tried:
            tried.append(k[3:])
    del tried[:-2 * TRACK_MAX]
    track = seen.setdefault("out", {})
    for k in ("missions_sent", "missions_back", "rescued", "artifacts_recovered"):
        if not isinstance(seen.get(k), int):
            seen[k] = 0
    send = _d(ms.get("send"))
    reports, spoils = _d(ms.get("reports")), _d(ms.get("spoils"))
    targets = [t for t in _l(ms.get("targets")) if isinstance(t, dict)]
    away = _away_squads(s)
    notes: list[str] = []
    pending = seen.setdefault("journal", [])
    done = seen.setdefault("done", [])      # controllers already followed home (DF may keep them listed a while)
    now = abs_tick(s)
    notes += note_send_runs(s, seen, pending)          # (R29) each World-screen run, step by step
    notes += note_messenger_trips(s, seen, pending, now, memory, cfg)   # (R29) the messenger's Make contact out and back
    # (0.110) a list that wasn't read, or not to its end (the report's ten), brings nobody home
    listed = ms.get("controllers")
    if "missions" in _d(s.get("_errors")) or not isinstance(listed, list) \
            or any("army_controllers" in str(u) for u in _l(ms.get("unknown"))):
        del pending[:-JOURNAL_MAX]
        return dep_notes + notes
    import planner_mission_outcomes as OC      # (0.112) who fell, what came of it, how the peoples stand since
    for line, entry in OC.note_late(s, memory, cfg) + OC.note_watch(s, memory, cfg):
        pending.append(entry)
        chronicle.add(memory, s, "mission", line)
        notes.append(line)
    current = {}
    for c in listed:
        if not isinstance(c, dict) or _int(c.get("id")) is None or c.get("goal") == "DIPLOMACY" \
                or str(c["id"]) in done:
            continue
        sq = [x for x in _l(c.get("squads")) if x in away]
        if not sq and not (_int(c.get("away")) or 0):
            continue                 # not the fort's own squads: someone else's army
        current[str(c["id"])] = (c, sq)
    for cid, (c, sq) in current.items():
        t = track.get(cid)
        n_away = sum(_int(_d(away.get(x)).get("away")) or 0 for x in sq) or (_int(c.get("away")) or 0)
        if t is None:
            if len(track) >= TRACK_MAX:
                continue
            goal = _goal_of(c, send)
            t = {"goal": goal, "site_id": c.get("site_id"), "site": _q(c.get("site"), 40) if c.get("site") else None,
                 "squads": sq, "since": now, "reports": _int(reports.get("n")) or 0,
                 "spoils": _int(spoils.get("n")) or 0, "seen_away": n_away > 0}
            for x in targets:
                if x.get("site_id") == c.get("site_id") and x.get("goal") == goal:
                    for k in ("hf_id", "artifact_id"):
                        if _int(x.get(k)) is not None:
                            t[k] = x[k]
                    break
            track[cid] = t
            OC.set_out(s, memory, t, sq, cfg)
            seen["missions_sent"] += 1
            pending.append({"event": "out", "goal": goal, "site": t["site"], "site_id": t["site_id"], "squads": sq})
            notes.append(f"a mission went out: {MISSION_WORDS.get(goal, goal)}"
                         + (f" {t['site']}" if t["site"] else ""))
            continue
        if n_away > 0:
            t["seen_away"] = True
        elif t.get("seen_away"):
            current[cid] = None      # its squads are home again: back
    for cid in list(track):
        if current.get(cid) is not None:
            continue
        if cid not in current and len(listed) >= LISTED_MAX and any(
                _d(away.get(x)).get("controller") is not None or (_int(_d(away.get(x)).get("away")) or 0) > 0
                for x in _l(track[cid].get("squads"))):
            continue
        t = track.pop(cid)
        seen["missions_back"] += 1
        done.append(cid)
        goal = t.get("goal")
        by = seen.get("home_by") if isinstance(seen.get("home_by"), dict) else {}
        seen["home_by"] = {**by, str(goal): (_int(by.get(str(goal))) or 0) + 1}      # (0.118: ruler_offers counts his sorts)
        e = {"event": "back", "goal": goal, "site": t.get("site"), "site_id": t.get("site_id"),
             "days": max(0, (now - int(t.get("since") or now)) // TICKS_PER_DAY)}
        words = [f"the mission to {MISSION_WORDS.get(goal, goal)}" + (f" {t['site']}" if t.get("site") else "")
                 + " came back"]
        if (_int(reports.get("n")) or 0) > int(t.get("reports") or 0):
            # (0.112) this mission's own report: the messenger's may have come in after it
            title = (OC.report_of(s, goal, t.get("site"), t.get("reports")) or _d(reports.get("last"))).get("title")
            if title:
                e["report"] = game_text(title, 60)
                words.append(f'its report: "{e["report"]}"')
        if (_int(spoils.get("n")) or 0) > int(t.get("spoils") or 0):
            last = _d(spoils.get("last"))
            e["spoils"] = {"kind": game_text(last.get("kind") or "spoils", 12), "items": _int(last.get("items"))}
            words.append(f"{e['spoils']['kind']}: {e['spoils']['items'] if e['spoils']['items'] is not None else 'some'} "
                         "item(s)")
        # (0.105.39 review) a rescue or recovery counted only when the report
        # says so: the citizen home, the artifact at the fort (missions.status_of);
        # never from a target merely gone from a partial or failed list
        so = _d(ms.get("status_of"))
        trusted = not ms.get("targets_partial") and "missions" not in _d(s.get("_errors"))
        if goal == "rescue" and _int(t.get("hf_id")) is not None:
            st = _d(so.get("hf")).get(str(t["hf_id"])) if trusted else None
            if st == "home":
                seen["rescued"] += 1
                e["outcome"] = "rescued"
                words.append("the citizen is home again")
            else:
                e["outcome"] = "unknown" if st in (None, "unknown") else st
                words.append("whether the citizen came home isn't known" if st in (None, "unknown")
                             else f"the citizen is {'still held' if st == 'held' else st}")
        if goal == "recover_artifact" and _int(t.get("artifact_id")) is not None:
            st = _d(so.get("artifact")).get(str(t["artifact_id"])) if trusted else None
            if st == "fort":
                seen["artifacts_recovered"] += 1
                e["outcome"] = "recovered"
                words.append("the artifact is back in the fort")
            else:
                e["outcome"] = "unknown" if st in (None, "unknown") else "not recovered"
                words.append("whether the artifact came back isn't known" if st in (None, "unknown")
                             else "the artifact is still away")
        words += OC.came_home(s, memory, t, e, cfg)
        pending.append(e)
        line = "; ".join(words)
        chronicle.add(memory, s, "mission", line)
        notes.append(line)
    OC.note_gone(s, memory, cfg)
    del pending[:-JOURNAL_MAX]
    del done[:-2 * TRACK_MAX]
    return dep_notes + notes


def mission_journal(memory) -> list[dict]:
    """The mission entries note_missions kept for the journal, taken (the
    overseer writes them with the fort and the date)."""
    seen = getattr(memory, "missions_seen", None) if memory is not None else None
    if not isinstance(seen, dict) or not seen.get("journal"):
        return []
    out = [x for x in seen["journal"] if isinstance(x, dict)]
    seen["journal"] = []
    return out


def mission_line(s: dict) -> str:
    """(the digest) MISSIONS: targets and missions out, no coordinates; ""
    with no targets and nothing out."""
    ms = _m(s)
    targets = [t for t in _l(ms.get("targets")) if isinstance(t, dict)]
    out = _fort_missions_out(s) if ms else []
    if not targets and not out:
        return ""
    parts = []
    if targets:
        parts.append("targets " + "; ".join(
            f"{t.get('goal')} {game_text(t.get('site') or 'site ' + str(t.get('site_id')), 30)}"
            + (f" ({game_text(t.get('civ'), 24)})" if t.get("civ") else "")
            + (f" d{t['dist']}" if _int(t.get("dist")) is not None else "")
            + (" hostile" if t.get("hostile") or t.get("at_war") else "")
            for t in targets[:5]) + (f" +{len(targets) - 5} more" if len(targets) > 5 else ""))
    if out:
        parts.append(f"out {len(out)}: " + ", ".join(
            game_text(c.get("goal") or "squad", 20).lower() + (f" to {game_text(c.get('site'), 30)}" if c.get("site") else "")
            + (" (returning)" if c.get("returning") else "") for c in out[:3]))
    return "MISSIONS " + " | ".join(parts)
