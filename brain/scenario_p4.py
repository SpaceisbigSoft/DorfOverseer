"""P4 depot, trade and visitor probes with identity-based verdicts."""

from scenario_probe_trade import entry, point, readings

TRIALS = {
    "p4_wagon": (1, "follow a native wagon from the edge through unloading and departure", 35),
    "p4_pack": (2, "follow a loaded merchant animal during a visit without wagons", 35),
    "p4_ban": (3, "watch a late export ban and the named children of a mixed bin", 24),
    "p4_elf": (4, "watch a native elven caravan buy a legal item while taboo goods stay", 24),
    "p4_refit": (5, "watch a trial wagon and the old depot during a two-depot handoff", 35),
    "p4_delivery": (6, "follow a resident, the named depot delivery and the return trip", 10),
    "p4_weather": (7, "compare native evil-weather traces at the approach and occupied shelter", 14),
    "p4_visitor": (8, "watch a visitor attempt the inner walk while the bridge closes", 10),
    "p4_relic": (9, "follow a displayed relic during a real visitor's inner-route attempt", 10),
}
SCENARIOS = {
    name: entry(name, f"P4.{n}", about, days, "p4",
                {"trade_live_bans_on": True, "trade_mixed_bin_on": True} if name == "p4_ban" else None)
    for name, (n, about, days) in TRIALS.items()
}


def traffic(row):
    v = row.get("traffic")
    return v if isinstance(v, list) else []


def trip(base, rows, kind, refit=False):
    arrived, visited, unloaded, departing, complete = set(), set(), set(), set(), set()
    carried = set()
    crossed = set()
    wagon_ids, prior_wagons = set(), set()
    before = base.get("unloaded")
    for r in rows:
        if refit and r.get("old_present") is False:
            if complete:
                return "pass", [f"wagon {min(complete)} finished at depot {r['depot_id']} before old depot {base['old_id']} left"]
            return "fail", ["the old depot disappeared before a complete trip through the lowered bridge was witnessed"]
        if kind == "pack" and r.get("wagons") != 0:
            return "fail", ["a wagon joined the visit being observed"]
        current = traffic(r)
        live_wagons = {u["id"] for u in current if u.get("kind") == "wagon" and u.get("dead") is False and u.get("left") is False}
        wagon_ids.update(live_wagons)
        if kind == "wagon" and len(wagon_ids) > 1:
            return "void", ["more than one wagon appeared during the visit, so the native depot unload cannot be assigned to the tracked wagon"]
        count = r.get("unloaded")
        for u in current:
            if u.get("kind") != kind or u.get("civ") != base.get("civ") or u.get("dead") is not False:
                continue
            i = u["id"]
            if u.get("left") is True:
                if i in departing:
                    complete.add(i)
                continue
            if u.get("edge") is True and u.get("depot") is False:
                arrived.add(i)
                if i in visited and (i in unloaded if kind == "wagon" else i in carried):
                    departing.add(i)
            if i in arrived and u.get("on_bridge") is True and r.get("bridge_down") is True:
                crossed.add(i)
            if u.get("depot") is True and i in arrived and (not refit or i in crossed):
                visited.add(i)
                if (kind == "wagon" and prior_wagons == live_wagons == {i}
                        and type(count) is int and type(before) is int and count == before + 1):
                    unloaded.add(i)
            if u.get("cargo", 0) > 0 and i in arrived and u.get("depot") is False:
                carried.add(i)
        if type(count) is int:
            before = count
        prior_wagons = live_wagons
        if kind == "pack" and complete and r.get("caravan_active") is False:
            return "pass", [f"merchant animal {min(complete)} carried cargo, reached depot {r['depot_id']} and left | 0 wagons sampled"]
        if kind == "wagon" and not refit and complete and r.get("caravan_active") is False:
            return "pass", [f"wagon {min(complete)} reached depot {r['depot_id']} and left | native unload count {base['unloaded']}→{count}"]


def ban(tr, base, final):
    stage = tr.staged_reply.get("probe")
    staged_at = stage.get("staged_at") if isinstance(stage, dict) else None
    fields = ("civ", "depot_id", "bin_id", "banned_id", "legal_id")
    valid_start = (type(staged_at) is int and all(type(base.get(k)) is int for k in fields)
                   and base.get("bin_at_depot") is True and base.get("same_visit") is True and base.get("ban") is False
                   and base.get("legal_inside") is True and base.get("banned_inside") is True
                   and all(base.get(k) is False for k in ("legal_banned", "legal_sold", "banned_sold", "bin_sold")))
    if not valid_start:
        return ("void", ["the named mixed bin and caravan were not staged at the same built depot"]) if final else None

    def same_visit(row):
        return isinstance(row, dict) and row.get("same_visit") is True and all(row.get(k) == base[k] for k in fields)

    late = False
    for sample in getattr(tr, "probe_samples", []):
        row, sample_tick = sample.get("facts"), sample.get("tick")
        if not same_visit(row) or type(sample_tick) is not int or not staged_at < sample_tick <= tr.now:
            continue
        if row.get("banned_sold") is True or row.get("bin_sold") is True:
            return "fail", ["the restricted child or its whole bin changed owner"]
        if row.get("bin_at_depot") is not True:
            continue
        press = row.get("press")
        witnessed = (isinstance(press, dict) and all(press.get(k) == base[k] for k in fields)
                     and type(press.get("tick")) is int and staged_at <= press["tick"] <= sample_tick
                     and press.get("selected_from_bin") == [base["legal_id"]])
        late = late or witnessed or (row.get("ban") is True and row.get("banned_inside") is True and row.get("legal_inside") is True)
        if (witnessed and row.get("ban") is True and row.get("legal_banned") is False and row.get("legal_owner") == base["civ"]
                and row.get("legal_sold") is True and row.get("legal_inside") is False and row.get("banned_inside") is True
                and row.get("banned_sold") is False and row.get("bin_sold") is False):
            return "pass", [f"late ban on item {base['banned_id']} in bin {base['bin_id']} | legal item {base['legal_id']} sold separately"]
    if not final:
        return None

    # The last watch can be absent, belong to a replacement visit, or have been deduplicated in probe_samples.
    terminal = tr.last.get("probe")
    identity = ("trial", "run", "save", "staged_at", "targets", "site_id")
    if (getattr(tr, "probe_last_tick", None) != tr.now or not isinstance(terminal, dict) or terminal.get("tick") != tr.now
            or any(terminal.get(k) != stage.get(k) for k in identity)):
        return "void", ["the final native read is missing or belongs to another copy"]
    row = terminal.get("facts")
    if not same_visit(row) or row.get("bin_at_depot") is not True:
        return "void", ["the original caravan visit and named depot bin were no longer verified"]
    if not late:
        return "void", ["no late native mandate covered the child while both items were still in the bin at the depot"]
    return "fail", ["native readings never showed the required sequence for p4_ban"]


def check(tr, rule, final):
    name = rule["trial"]
    base, rows = readings(tr)
    if name == "p4_ban":
        return ban(tr, base, final)
    if not rows:
        return ("void", ["no matching native sample after staging"]) if final else None
    if final and getattr(tr, "probe_last_tick", None) != tr.now:
        return "void", ["the final native read is missing or belongs to another copy"]
    if name in ("p4_wagon", "p4_pack", "p4_refit"):
        kind = "pack" if name == "p4_pack" else "wagon"
        result = trip(base, ([base] if name != "p4_refit" else []) + rows, kind, name == "p4_refit")
        if result:
            return result
        if final and not any(u.get("civ") == base.get("civ") for r in rows for u in traffic(r)):
            return "void", ["the named caravan traffic never arrived"]
    elif name == "p4_elf":
        for r in rows:
            if r.get("taboo_sold") is True:
                return "fail", [f"taboo goods {r['taboo_id']} changed owner"]
            if (r.get("elf_here") is True and r.get("legal_sold") is True and r.get("legal_owner") == base["civ"]
                    and r.get("legal_taboo") is False
                    and r.get("taboo_sold") is False and r.get("taboo") is True):
                return "pass", [f"elf civ {base['civ']} bought item {r['legal_id']} | taboo goods {r['taboo_id']} stayed"]
    elif name == "p4_delivery":
        haul, delivered = None, False
        for r in [base, *rows]:
            if r.get("job_id") is not None and r.get("held") is True:
                haul = r["job_id"]
            if haul is not None and r.get("at_depot") is True and r.get("delivered") is True:
                delivered = True
            if delivered and r.get("at_home") is True and point(r.get("position")):
                return "pass", [f"resident {r['unit_id']} carried item {r['item_id']} on job {haul} to depot {r['depot_id']} and returned"]
    elif name == "p4_weather":
        for r in rows:
            if r.get("occupied") is True and r.get("shelter_trace", 0) > 0:
                return "fail", [f"syndrome-bearing flow or spatter reached occupied tile of unit {r['unit_id']}"]
            if r.get("occupied") is True and r.get("shelter_trace") == 0 and r.get("outside_trace", 0) > 0:
                return "pass", [f"outside trace {r['outside_trace']} | occupied shelter trace 0 for unit {r['unit_id']}"]
        if final and not any(r.get("outside_trace", 0) > 0 for r in rows):
            return "void", ["no syndrome-bearing weather was witnessed at the named approach"]
    else:
        attempt, shut = False, None
        for r in [base, *rows]:
            if name == "p4_relic" and (r.get("displayed") is False or r.get("relic_moved") is True):
                return "fail", [f"relic {r['artifact_id']} left the named display"]
            attempt = attempt or r.get("attempt") is True
            if attempt and r.get("raised") is True and r.get("reached") is True:
                return "fail", [f"visitor {r['unit_id']} reached the home side while the inner bridge was raised"]
            if attempt and r.get("raised") is True and r.get("split") is False:
                return "fail", [f"visitor {r['unit_id']} and the home tile still share a walk group with the inner bridge raised"]
            if attempt and r.get("raised") is True and r.get("split") is True and r.get("reached") is False:
                shut = r
        if shut and rows[-1].get("reached") is False and rows[-1].get("raised") is True:
            return "pass", [f"visitor {shut['unit_id']} attempted bridge {shut['bridge_id']} | raised with separate walk groups"
                            + (f" | relic {shut['artifact_id']} remained on its display" if name == "p4_relic" else "")]
        if final and not attempt:
            return "void", ["no native visitor path tried the named inner bridge"]
    if final:
        return "fail", [f"native readings never showed the required sequence for {name}"]


KINDS = {"p4": check}


def fake(name, how, age, stage_at=0):
    phase = min(age // 300, 7)  # A guess for the fake bridge's scripted frames.
    if name in ("p4_wagon", "p4_pack", "p4_refit"):
        kind = "pack" if name == "p4_pack" else "wagon"
        refit = name == "p4_refit"
        r = {"civ": 11, "depot_id": 31, "unloaded": int(phase >= (4 if refit else 3)), "wagons": int(kind == "wagon"),
             "old_id": 30, "old_present": phase < 7 or how != "pass", "bridge_down": True, "traffic": [],
             "caravan_active": phase < 5}
        if phase or how != "pass":
            r["traffic"] = [{"civ": 11, "id": 41, "kind": kind, "dead": False, "cargo": 2, "edge": phase in (1, 4),
                             "depot": phase in (2, 3) and how == "pass", "left": phase >= (6 if refit else 5)}]
            if refit:
                r["traffic"][0].update(edge=phase in (1, 5), on_bridge=phase == 2, depot=phase in (3, 4) and how == "pass")
        return r
    bought = phase >= 2 and how == "pass"
    a = {
        "p4_ban": {"civ": 11, "depot_id": 31, "bin_id": 50, "banned_id": 51, "legal_id": 52,
                   "bin_at_depot": True, "same_visit": True, "ban": phase >= 1, "banned_inside": True,
                   "legal_banned": False, "legal_inside": not bought, "legal_sold": bought, "legal_owner": 11 if bought else None,
                   "banned_sold": False, "bin_sold": False},
        "p4_elf": {"civ": 12, "taboo_id": 70, "legal_id": 71, "elf_here": True, "taboo": True, "taboo_sold": False,
                       "legal_sold": bought, "legal_owner": 12 if bought else None, "legal_taboo": False},
        "p4_delivery": {"unit_id": 61, "item_id": 62, "depot_id": 31, "job_id": 87 if phase <= 1 else None,
                        "held": phase <= 1, "delivered": bought, "at_depot": phase == 2, "at_home": phase >= 3,
                        "position": {"x": 10, "y": 12, "z": 5}},
        "p4_weather": {"unit_id": 63, "outside_trace": 7, "shelter_trace": 0 if how == "pass" else 1, "occupied": phase >= 1},
    }
    if name == "p4_ban" and bought:
        a[name]["press"] = {"civ": 11, "depot_id": 31, "bin_id": 50, "banned_id": 51, "legal_id": 52,
                            "tick": stage_at + 600, "selected_from_bin": [52]}
    if name in a:
        return a[name]
    return {"unit_id": 81, "bridge_id": 15, "artifact_id": 99, "attempt": phase == 1, "raised": phase >= 2,
            "split": phase >= 2, "reached": phase >= 2 and how != "pass", "displayed": not (phase >= 2 and how != "pass")}
