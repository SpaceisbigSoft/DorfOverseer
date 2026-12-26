"""(0.104.168) Disease and care, and the offices the dead held.

Teacheroar, 1 Nov: 142 citizens, 77 walking about with infected wounds, two
with a treatment asked, twelve hospital staff with little to do, and dwarves
dying of infection months after the fights. In DF a doctor treats only a
diagnosed patient, and a dwarf up and working is never diagnosed: the bridge
(lua/ai-health.lua) puts the idle infected to bed in the hospital (as DFHack's
dwarfvet does for animals) and the doctors take it from there. A hospital
gets a second doctor's post when the treatments asked outrun the dwarves who
can diagnose. Infections are no contagion in DF (each comes from a dwarf's
own wounds), so nobody is kept apart.

And the spirals' dead held offices: the militia commander and a squad's
captain are filled again (lua/ai-nobles.lua), the elected, inherited and
monarch-appointed ones left to DF.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import (AGENDA_THEMES, PLANNER_CONFIG, Proposal, TICKS_PER_DAY, abs_tick, care_waiting,
                          player_rules, refusal_key)

__all__ = ["_infection_rule", "_doctor_post_rule", "_offices_refill_rule", "MILITARY_OFFICES", "_traction_rest_rule"]

MILITARY_OFFICES = ("MILITIA_COMMANDER", "MILITIA_CAPTAIN")

# (0.105.35) nothing waits for the player: the labours the infected wait on
# (cleaning, diagnosis) given by the AI (assign_labor), a week apart
for _k in ("care_clean", "care_diagnose"):
    PLANNER_CONFIG.setdefault(f"{_k}_cooldown_ticks", 7 * TICKS_PER_DAY)
    AGENDA_THEMES.setdefault(_k, "care for the infected")


def _infection_rule(s: dict, cfg: dict, proposals: list, notes: list, memory=None) -> None:
    """Who walks about infected, why nobody treats them, and the idle ones
    put to bed in a free hospital bed (the worst first), unless DF kept none
    of the last ones sent resting."""
    inf = _d(s.get("infection"))
    n = inf.get("infected")
    if inf.get("error") or not isinstance(n, int) or n <= 0:
        return
    untreated, bleeding = int(inf.get("untreated") or 0), int(inf.get("bleeding") or 0)
    worst = [w for w in _l(inf.get("worst")) if isinstance(w, dict)]
    from planner_infection import split
    still, words = split(s, memory, cfg)
    if words:                                    # (0.111) old ones that stand still are no patients
        notes.append(words)
        rows = {w.get("id"): w for w in worst}   # (one DF treats was never among the untreated)
        out = [r for r in (_d(rows.get(i)) for i in still) if not r.get("asked")]
        n, untreated = n - len(still), max(0, untreated - len(out))
        worst = [w for w in worst if w.get("id") not in still]
        if n <= 0:
            return
    text = (f"{n} citizens have infected wounds, {untreated} with no treatment asked (a doctor treats a dwarf "
            "only once diagnosed, and one up and working never is)")
    if bleeding:
        text += f"; {bleeding} bleed from the infection (load 300 or more): they die of it unless treated"
    if worst:
        text += "; worst: " + ", ".join(f"{w.get('name') or w.get('id')} ({w.get('load')})" for w in worst[:3])
    # (0.105.94) B (probe-beds-who): every infected wound already diagnosed,
    # needs_healthcare false: DF counts them treated, so no doctor sees them
    # and the bed rule (it takes DF's patients only) can't send them
    chronic, not_pat = int(inf.get("chronic") or 0), int(inf.get("not_patients") or 0)
    if still:
        out = [r for r in out if not r.get("patient")]
        not_pat = max(0, not_pat - len(out))
        chronic = max(0, chronic - sum(1 for r in out if not r or r.get("diagnosed")))
    if not_pat:
        text += (f"; {not_pat} of them DF doesn't count as patients"
                 + (f" ({chronic} with every infected wound already diagnosed: DF counts them treated)"
                    if chronic else "")
                 + ", so no doctor sees them"
                 + (" (the AI's re-diagnosis trial puts the heaviest to bed, one at a time: the bed-rest note)"
                    if isinstance(inf.get("bed"), dict) else " and the AI can't put them to bed"))
    notes.append(text)
    if inf.get("cleaners") == 0:
        # (0.105.35) given by the AI (was a Needs you): the work detail's own
        # "nobody does this" is left alone by the bridge
        if proposals is not None:
            proposals.append(Proposal("care_clean", {"type": "assign_labor", "job": "CLEAN", "count": 2},
                                      f"{n} dwarves have infected wounds and no civilian has the cleaning labour "
                                      "(patients' wounds are cleaned with soap and water by it): two dwarves "
                                      "given it", 3))
        else:
            notes.append(f"{n} dwarves have infected wounds and no civilian has the cleaning labour: the AI "
                         "gives it to two")
    if proposals is None or not untreated:
        return
    if inf.get("diagnosers") == 0 and inf.get("hospital_zones"):
        # (0.110) before the give-up below: with nobody to diagnose, no rest could have helped anyone
        proposals.append(Proposal("care_diagnose", {"type": "assign_labor", "job": "DIAGNOSE", "count": 1},
                                  f"{untreated} infected dwarves wait and nobody outside the military can "
                                  "diagnose: the best civilian at it given the labour", 3))
        return
    # (review) the give-up: of those put to bed lately, none got a treatment
    # asked (each got up after rest_days, or DF ended the rest): the bridge
    # remembers them 28 days, and the AI waits until then
    failed, helped = int(inf.get("failed") or 0), int(inf.get("helped") or 0)
    if failed >= cfg["infected_rest_give_up"] and helped == 0:
        notes.append(f"the {failed} infected dwarves the AI put to bed in the hospital lately were never diagnosed "
                     f"(got up after {inf.get('rest_days') or 3} days, or DF ended their rest): it stops putting "
                     "them to bed for 4 weeks")
        return
    if not inf.get("hospital_zones"):
        return                                 # the hospital rules build one
    free = int(inf.get("free_beds") or 0)
    idle = int(inf.get("idle_untreated") or 0)
    if not free:
        notes.append(f"{untreated} infected dwarves wait for the doctors and every hospital bed is taken")
        return
    if not idle:
        return
    # (review) at most infected_rest_cap of the AI's undiagnosed sleepers at
    # once, and infected_rest_keep_free beds left for DF's own patients
    sleeping = int(inf.get("sleeping") or 0) + int(_d(inf.get("bed")).get("sleeping") or 0)     # (0.118) bed_rest's share the cap
    m = min(cfg["infected_rest_max"], idle, cfg["infected_rest_cap"] - sleeping,
            free - cfg["infected_rest_keep_free"])
    if m <= 0:
        return
    proposals.append(Proposal("infected_rest", {"type": "rest_infected", "max": m,
                                                "cap": cfg["infected_rest_cap"],
                                                "keep_free": cfg["infected_rest_keep_free"]},
                              f"{untreated} dwarves walk about with infected wounds DF asks no treatment for"
                              + (f" ({bleeding} bleeding from it)" if bleeding else "")
                              + f" and {free} hospital bed(s) are free: the {m} worst of the idle (or badly infected) put to bed "
                                "there, for the doctors to diagnose and clean", 2 if bleeding else 4))


def _traction_rest_rule(s: dict, cfg: dict, proposals: list, notes: list, memory=None) -> None:
    """(0.105.24) Teacheroar: a farmer waited 759-828 days "for immobilize,
    traction" with a traction bench in the hospital and splints in store. DF
    lays a patient who needs traction on a bench only when it picks where he
    rests: one already in an ordinary bed stays there. While such a patient
    has waited traction_rest_wait_days and a finished bench stands free in a
    hospital zone, the bridge gets him up (lua/ai-health.lua traction_rest)
    so DF lays him again; the reasons it can't are said."""
    tr = _d(_d(s.get("infection")).get("traction"))
    if not tr or not int(tr.get("waiting") or 0):
        return
    now = abs_tick(s)
    since = _d(getattr(memory, "patient_since", None)) if memory is not None else {}
    waits = [p for p in _l(_d(s.get("health")).get("patients")) if isinstance(p, dict)
             and "traction" in _l(p.get("needs"))]
    long = [p for p in waits if isinstance(since.get(str(p.get("id"))), int)
            and (now - since[str(p.get("id"))]) // TICKS_PER_DAY >= cfg["traction_rest_wait_days"]]
    if not long:
        return
    in_bed, free = int(tr.get("in_bed") or 0), int(tr.get("benches_free") or 0)
    if not int(tr.get("benches") or 0):
        notes.append(f"{tr.get('waiting')} patient(s) wait for traction and no finished traction bench stands in a "
                     "hospital zone (the traction rule orders and places one)")
        return
    if in_bed and free and proposals is not None:
        who = long[0].get("name") or long[0].get("id")
        proposals.append(Proposal("traction_rest", {"type": "traction_rest", "max": 1},
                                  f"{in_bed} patient(s) needing traction lie in an ordinary bed ({who} waited "
                                  f"{(now - since[str(long[0].get('id'))]) // TICKS_PER_DAY} days) while {free} "
                                  "traction bench(es) stand free: get one up, so the game lays him on the bench", 3))
    elif in_bed and not free:
        notes.append(f"{in_bed} patient(s) needing traction lie in an ordinary bed and every traction bench is taken")


def _doctor_post_rule(s: dict, cfg: dict, proposals: list) -> None:
    """More treatments asked than the doctors can give: a hospital whose
    posts are all filled gets a second doctor's post (a doctor does every
    treatment); the staffing rule seats the dwarf best at it."""
    if proposals is None:
        return
    waiting = care_waiting(s)
    diag = _d(s.get("infection")).get("diagnosers")
    if not isinstance(diag, int):        # an older bridge: the hospitals' staff who diagnose
        diag = sum(1 for h in _l(_d(s.get("health")).get("hospital")) if isinstance(h, dict)
                   for st in _l(h.get("staff")) if "DIAGNOSE" in _l(_d(st).get("labors")))
    if waiting <= cfg["doctor_post_per_diagnoser"] * max(1, diag):
        return
    for e in _l(_d(s.get("locations")).get("list")):
        if not isinstance(e, dict) or e.get("type") != "HOSPITAL" or e.get("id") is None:
            continue
        jobs = _d(e.get("jobs"))
        if any(int(_d(j).get("filled") or 0) < int(_d(j).get("posts") or 0) for j in jobs.values()):
            continue                         # a post still empty: the staffing rule fills it first
        if int(_d(jobs.get("DOCTOR")).get("posts") or 0) >= 2:
            continue
        proposals.append(Proposal("doctor_post", {"type": "add_doctor_post", "location_id": e["id"]},
                                  f"{waiting} dwarves wait for a treatment and {diag} can diagnose: "
                                  "a second doctor's post at the hospital", 3))
        return


def _offices_refill_rule(s: dict, cfg: dict, notes: list, proposals: list, memory=None) -> None:
    """The militia commander's office, and a captain's whose squad has lost
    him, filled again (the commander first: he appoints the captains); the
    other offices the fort could fill and the AI doesn't are said. Elected
    (the mayor), inherited and monarch-appointed offices are DF's."""
    offices = _d(_d(s.get("offices")).get("offices"))
    if not offices:
        return
    # (review) the last try found nobody fit to lead: the post stays empty, said
    ref = _d(_d(getattr(memory, "refusals", None)).get(
        refusal_key(Proposal("appoint", {"type": "appoint"}, "", 3))))
    if "nobody fits to lead" in str(ref.get("why") or ""):
        notes.append(str(ref["why"]))
    appoint = player_rules(s)["appoint_nobles"] and proposals is not None
    cmd = _d(offices.get("MILITIA_COMMANDER"))
    cmd_vacant = bool(cmd) and int(cmd.get("vacant") or 0) > 0 and not _l(cmd.get("held"))
    if appoint and cmd_vacant and cmd.get("appointable") is not False:
        proposals.append(Proposal("appoint", {"type": "appoint", "office": "MILITIA_COMMANDER"},
                                  "nobody is militia commander (the squads' head, who appoints the captains): "
                                  "appoint the best-suited dwarf", 3))
        return
    cap = _d(offices.get("MILITIA_CAPTAIN"))
    from planner_squad_life import captain_due                    # (0.111) none for a squad sent home whole
    due = captain_due(s, cfg, cap)
    if (appoint and due > 0 and cap.get("appointable") is not False
            and not cmd_vacant):
        proposals.append(Proposal("appoint", {"type": "appoint", "office": "MILITIA_CAPTAIN"},
                                  f"{due} squad(s) have lost their captain: appoint the "
                                  "best-suited dwarf to lead", 3))
        return
    left = sorted(code for code, o in offices.items()
                  if isinstance(o, dict) and o.get("appointable") is True and not o.get("ai")
                  and int(o.get("vacant") or 0) > 0 and not _l(o.get("held")))
    if left:
        notes.append("the fort may fill these offices and the AI doesn't: "
                     + ", ".join(c.lower().replace("_", " ") for c in left) + " (the nobles screen)")
