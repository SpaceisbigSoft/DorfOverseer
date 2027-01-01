"""Prepare one melee counter-kit after repeated confirmed fights."""

from digest import _d, _l
from planner_core import GEAR_METALS, Proposal, TICKS_PER_DAY, abs_tick, is_ranged
from util import int_or_none as _int

KEY = "counter_kit"
STOCK = "counter_kit_stock"
FIT = "counter_kit_fit"
CONFIG = {"counter_kit_on": True, "counter_kit_fit_on": False, "counter_kit_days": 112, "counter_kit_hold_days": 28}
HAMMER, SPEAR = "ITEM_WEAPON_HAMMER_WAR", "ITEM_WEAPON_SPEAR"
MAIL, PLATE = "ITEM_ARMOR_MAIL_SHIRT", "ITEM_ARMOR_BREASTPLATE"
WEAPON = {"undead": HAMMER, "beast": SPEAR}
RECIPE = {HAMMER: "metal_war_hammer", SPEAR: "metal_spear", MAIL: "metal_mail_shirt", PLATE: "metal_breastplate"}
BEAST = {"ForgottenBeast", "Titan", "Megabeast", "SemiMegabeast", "Demon"}
MAX_FIGHTS, MAX_SQUADS, MAX_MEMBERS = 20, 12, 10
RETRY_DAYS = (1, 2, 4, 7)


def enabled(cfg):
    return cfg.get("counter_kit_on", True) is True and cfg.get("gear_on", True) is True


def fitting(cfg):
    return enabled(cfg) and cfg.get("counter_kit_fit_on", False) is True


def _book(memory):
    return memory.ext.setdefault(KEY, {}) if isinstance(getattr(memory, "ext", None), dict) else {}


def _read(memory):
    return _d(_d(getattr(memory, "ext", None)).get(KEY))


def classify(t):
    """Explicit native enemy kind, including an undead beast as undead."""
    unit = _int(t.get("id"))
    if unit is None or unit < 0 or any(t.get(k) for k in ("synthetic", "arrival", "transformed", "vampire")):
        return None
    kinds = _l(t.get("kinds"))
    if "Undead" in kinds:
        return "undead"
    return "beast" if t.get("great_danger") is True and BEAST.intersection(kinds) else None


def note_fight(memory, fight, now):
    targets = _d(fight.get(KEY))
    contact = dict.fromkeys(_l(fight.get("counter_contact")) + _l(fight.get("counter_kills")))
    have = {targets.get(str(i)) for i in contact} & set(WEAPON)
    if not have:
        return
    b = _book(memory)
    old = _l(b.get("fights"))
    by_id = {i for r in old for i in _l(_d(r).get("ids")) if (_int(_d(r).get("at")) or now) <= now}
    ids = [i for i in contact if i not in by_id and targets.get(str(i)) in have]
    kinds = sorted({targets[str(i)] for i in ids})
    if kinds:
        b["fights"] = [*old[-(MAX_FIGHTS - 1):], {"at": now, "ids": ids[:24], "kinds": kinds}]


def _choose(b, now, cfg, traits, reanimating):
    from design_rules import mix_of, nearest_preset

    age = cfg.get("counter_kit_days", 112) * TICKS_PER_DAY
    recent = [r for r in _l(b.get("fights")) if 0 <= now - (_int(_d(r).get("at")) or 0) <= age]
    counts = {kind: sum(kind in _l(r.get("kinds")) for r in recent) for kind in WEAPON}
    mix = mix_of(traits)
    war = (mix[0][0] if mix else nearest_preset(traits)) == "War-hold"
    if not (war or reanimating or max(counts.values()) >= 2):
        return None
    kind = max(counts, key=counts.get)
    prior = _d(b.get("choice"))
    old, since = prior.get("kind"), _int(prior.get("at"))
    if old in counts and since is not None and 0 <= now - since:
        if now - since < cfg.get("counter_kit_hold_days", 28) * TICKS_PER_DAY:
            return old
        if counts[old] and counts[kind] - counts[old] < 2:
            return old
    other = next(k for k in counts if k != kind)
    return kind if counts[kind] >= 2 and counts[kind] - counts[other] >= 2 else None


def _pairs(s):
    mil = _d(s.get("military"))
    army = {r.get("id"): r for r in map(_d, _l(_d(s.get("army")).get("squads"))) if _int(r.get("id")) is not None}
    return [(q, army.get(q.get("id"), {})) for q in map(_d, _l(mil.get("squads"))) if _int(q.get("id")) is not None]


def _present(q, a):
    n = _int(q.get("members"))
    return n is not None and 1 <= n <= MAX_MEMBERS and a.get("here") == n and not (a.get("mission") or a.get("away"))


def _safe(s, cfg, traits, stock=True):
    from dig_keepers import fed
    from planner_draft_guard import danger_now
    from read_guard import fresh

    sections = ("military", "army", KEY, "others_on_map", "stocks")
    return (not (set(sections) & set(_d(s.get("_errors"))))
            and fresh(s, sections, 1, set(), [])
            and s.get("civ_alert") is False and not danger_now(s, cfg)[0]
            and _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves") == 0
            and (not stock or _d(s.get(KEY)).get("ok") is True) and fed(s, cfg, 2.0))


def _control(s, cfg, memory, pair, exclude=None):
    from planner_core_threats import can_fight, held_weapons
    from planner_defence_floor import defence_floor
    from planner_gear_state import in_uniform

    minimum = max(cfg.get("min_squad_to_fight", 3), 3)
    guard = [q for q, a in pair if q["id"] != exclude and _present(q, a) and not q.get("training") and in_uniform(q)
             and q.get("orders") == 0 and not q.get("ai_orders") and not q.get("sheltering") and not is_ranged(q)
             and not _d(q.get("power")).get("wounded") and (held_weapons(q) or 0) >= minimum and can_fight(q, cfg)]
    floor = defence_floor(s, memory, cfg)
    need = max(minimum, _int(floor.get("soldiers")) or 0)
    chosen, total = [], 0
    for q in sorted(guard, key=lambda q: (-held_weapons(q), q["id"])):
        chosen.append(q["id"])
        total += held_weapons(q)
        if total >= need:
            return {"controls": chosen, "required": need, "minimum": minimum}
    return None


def _candidate(s, cfg, memory, now):
    from planner_core_threats import held_weapons
    from planner_gear_state import is_off, is_ready, off_orders
    from planner_off_duty import off_squads

    off = off_squads(s, cfg)
    b = _read(memory)
    made = _d(b.get("new"))
    pair = _pairs(s)
    if _control(s, cfg, memory, pair) is None:
        return None
    resting = off_orders(memory)
    choices = []
    for q, a in pair:
        sid = q["id"]
        at = _int(made.get(str(sid)))
        new = at is not None and 0 <= now - at <= 7 * TICKS_PER_DAY
        known = q.get("ai_uniform") or new and q.get("uniform") is False
        idle = is_off(q.get("routine")) and sid in off and sid in resting
        if (not (known and (new or idle)) or not _present(q, a) or is_ready(q.get("routine"))
                or q.get("orders") != 0 or q.get("ai_orders") or is_ranged(q)
                or any(q.get(k) for k in ("training", "sheltering", "guarding", "stationed", "kill_ids", "hunting"))
                or any(a.get(k) for k in ("vets", "mission", "away")) or held_weapons(q) != 0
                or any((_int(_d(v).get("sum")) or 0) >= 5 for v in _d(a.get("arms")).values())
                or _d(q.get("power")).get("wounded") or protected(s, sid, cfg)):
            continue
        choices.append((not new, sid, q))
    return min(choices)[2] if choices else None


def _working_stock(s, cfg, gear, proposals):
    from order_check import order_needs
    from planner_armoury import _bare
    from planner_core import player_rules

    if ({"orders", "order_desk", "supplies", "buildings"} & set(_d(s.get("_errors")))
            or not player_rules(s)["make_gear"] or not isinstance(s.get("orders"), list) or not gear.get("forges")):
        return False
    regular = _bare(gear)
    if not {"weapons", "body", "helms"} <= regular.keys() or any(n for k, (n, _) in regular.items() if k not in ("flasks", "quivers")):
        return False
    return not any(order_needs(p.action.get("recipe"), p.action, cfg)["shop"] == "MetalsmithsForge"
                   for p in proposals if p.action.get("type") == "work_order" and p.priority <= 6)


def _work_order(s, cfg, gear, recipe, deficit):
    from order_check import _claimed, needs_of_row, order_feasible, order_needs
    from planner_mood_kit import kit_want
    from planner_stock_word import left_of

    desk = _l(_d(s.get("order_desk")).get("workshops"))
    shops = [w for w in map(_d, desk) if w.get("type") in ("MetalsmithsForge", "MagmaForge")
             and w.get("built") is True and not (w.get("blocked") or w.get("unreachable")) and w.get("jobs") == 0]
    if not shops:
        return None
    magma = any(w["type"] == "MagmaForge" for w in shops)
    fuel = _int(_d(s.get("supplies")).get("fuel")) or 0
    rows = [r for r in map(_d, s["orders"]) if (_int(r.get("amount_left")) or 0) > 0]
    other_fuel = sum(r["amount_left"] for r in rows if needs_of_row(r, cfg)["fuel"])
    limit = min(deficit, 4, deficit if magma else max(0, fuel - other_fuel - 4))
    lab = order_needs(recipe, cfg=cfg)["labour"]
    smiths = _d(_d(s.get(KEY)).get("smiths"))
    free_smiths = _int(smiths.get(lab))
    if free_smiths is None:
        free_smiths = _int(_d(_d(s.get("order_desk")).get("labor_free")).get(lab))
    if limit <= 0 or not free_smiths:
        return None
    for metal in GEAR_METALS:
        a = {"type": "work_order", "recipe": recipe, "amount": limit, "material": f"INORGANIC:{metal}"}
        key, per = order_needs(recipe, a, cfg)["input"]
        have = _int(_d(gear.get("bars")).get(metal)) or 0
        live = left_of(key, s)
        if live is not None:
            have = min(live, have)
        player = sum(r["amount_left"] * n[1] for r in rows if not r.get("by_ai")
                     and (n := needs_of_row(r, cfg)["input"]) and n[0] in (key, "bars"))
        free = have - player - _claimed(key, s, cfg) - _claimed("bars", s, cfg)
        reserve = max(10, kit_want(s, cfg, "bars", int(cfg.get("reserve_bars", 0))))
        if free >= reserve + per and order_feasible(recipe, s, a, cfg)["ok"]:
            a["amount"] = min(limit, (free - reserve) // per)
            return a
    return None


def _kit_plan(s, ctx):
    if not enabled(ctx.cfg) or not _safe(s, ctx.cfg, ctx.traits):
        return None
    b = _read(ctx.memory)
    undead = _d(_d(s.get("threats")).get("undead"))
    kind = _choose(b, ctx.now, ctx.cfg, ctx.traits, undead.get("reanimating") is True)
    free = _d(_d(s.get(KEY)).get("free"))
    if kind not in WEAPON or not all((_int(free.get(k)) or 0) >= 0 and _int(free.get(k)) is not None for k in RECIPE):
        return None
    gear = _d(_d(s.get("military")).get("gear"))
    if not gear or "error" in gear:
        return None
    q = _candidate(s, ctx.cfg, ctx.memory, ctx.now)
    if q is None:
        return None
    return q, kind, free, gear


def _stock_plan(s, ctx, proposals):
    plan = _kit_plan(s, ctx)
    return plan if plan and _working_stock(s, ctx.cfg, plan[3], proposals) else None


def note(s, memory, cfg):
    if memory is None or not enabled(cfg):
        return
    from planner_core import _traits

    b, now = _book(memory), abs_tick(s)
    prior = _d(b.get("choice"))
    undead = _d(_d(s.get("threats")).get("undead"))
    choice = _choose(b, now, cfg, _traits(s), undead.get("reanimating") is True)
    if choice is None:
        b.pop("choice", None)
    elif choice != prior.get("kind"):
        b["choice"] = {"kind": choice, "at": now}
    b["fights"] = [r for r in _l(b.get("fights")) if 0 <= now - (_int(_d(r).get("at")) or 0)
                   <= cfg.get("counter_kit_days", 112) * TICKS_PER_DAY]


def stock_rule(s, ctx, proposals, notes):
    if _d(_d(s.get(KEY)).get("pending")):
        return
    plan = _stock_plan(s, ctx, proposals)
    if not plan:
        return
    q, kind, _, gear = plan
    available = _available_kit(s, q["id"])
    n = q["members"]
    for item in (WEAPON[kind], MAIL, PLATE):
        recipe = RECIPE[item]
        missing = n - available[item] - _live_queue(s, ctx.memory, recipe)
        if missing <= 0:
            if available[item] < n:       # work in progress still has first claim on this plan
                return
            continue
        order = _work_order(s, ctx.cfg, gear, recipe, missing)
        if order:
            proposals.append(Proposal(STOCK, order, f"prepare {order['amount']} {recipe[6:].replace('_', ' ')} for {kind}", 7, True))
        return


def _live_queue(s, memory, recipe):
    """Only active, supported batches can satisfy an equipment deficit."""
    total = 0
    now = abs_tick(s)
    orders = _d(_d(_d(getattr(memory, "ext", None)).get("order_life")).get("open"))
    for o in map(_d, _l(s.get("orders"))):
        qty = _int(o.get("amount_left"))
        if o.get("recipe") != recipe or not qty or qty < 0:
            continue
        mat = o.get("material")
        if not isinstance(mat, str) or not mat.startswith("INORGANIC:") or mat[10:] not in GEAR_METALS:
            continue
        jobs = _d(o.get("jobs"))
        n, suspended = _int(jobs.get("n")) or 0, _int(jobs.get("suspended")) or 0
        if n and suspended >= n or o.get("stalled") or o.get("suspended"):
            continue
        remembered = _d(orders.get(str(o.get("id"))))
        at, moved = _int(remembered.get("at")), _int(remembered.get("moved"))
        awaiting = (o.get("by_ai") is True and o.get("repeats") is False and not o.get("item_conditions")
                    and not o.get("order_conditions") and at is not None and 0 <= now - at < TICKS_PER_DAY)
        active = o.get("active") is True and o.get("validated") is True
        if not (active or awaiting):
            continue
        if not (_int(jobs.get("working")) or 0) and (o.get("blocked")
                or moved is not None and now - moved > 7 * TICKS_PER_DAY):
            continue
        total += max(0, qty - suspended)
    return total


def _available_kit(s, sid, include_free=True):
    report = _d(s.get(KEY))
    owned = _d(_d(report.get("assigned")).get(str(sid)))
    free = _d(report.get("free")) if include_free else {}
    return {k: max(0, _int(owned.get(k)) or 0) + max(0, _int(free.get(k)) or 0) for k in RECIPE}


def protected(s, sid, cfg):
    """A live specialized kit, pending or confirmed. Keep it through ordinary equipment passes."""
    report = _d(s.get(KEY))
    pending = _d(report.get("pending"))
    return (fitting(cfg) and str(sid) in _d(report.get("done"))) or (
        pending.get("squad") == sid and not pending.get("lost")
        and (pending.get("owns") is True or pending.get("phase") == "prepared"))


def mark_pending(s, ctx, proposals, notes):
    """Reuse the normal eligibility owners while spot-fitting in a quiet fort."""
    clear_pending_view(s, ctx, proposals, notes)
    p = _d(_d(s.get(KEY)).get("pending"))
    if not fitting(ctx.cfg) or not p or not p.get("owns") or not _safe(s, ctx.cfg, ctx.traits, stock=False):
        return
    pair = _pairs(s)
    until = (_int(p.get("at")) or 0) + 7 * TICKS_PER_DAY
    if ctx.now <= until and _control(s, ctx.cfg, ctx.memory, pair, p.get("squad")) is not None:
        for q, _ in pair:
            if q["id"] == p.get("squad") and not (q.get("orders") or q.get("ai_orders")):
                q["_counter_kit_fitting"] = True


def clear_pending_view(s, ctx, proposals, notes):
    for q, _ in _pairs(s):
        q.pop("_counter_kit_fitting", None)
    s.pop("_counter_kit_dispatch", None)


def note_dispatch(s, memory, squads, able):
    """Record the same dispatch result the military planner is about to use."""
    report = _d(s.get(KEY))
    probe = _d(report.get("probe"))
    sid = _int(probe.get("squad"))
    if sid is None or not isinstance(probe.get("run"), str):
        return
    p = _d(report.get("pending"))
    fit = p if p.get("squad") == sid else _d(_d(report.get("done")).get(str(sid)))
    q = next((q for q in squads if q.get("id") == sid), {})
    if (_int(fit.get("at")) is None or not isinstance(fit.get("worn"), bool) or not isinstance(fit.get("receipt"), str)
            or _int(_d(q.get("power")).get("in_hand")) is None or _int(q.get("orders")) is None):
        return
    d = {"run": probe["run"], "squad": sid, "at": fit["at"], "seen": abs_tick(s),
         "receipt": fit["receipt"], "worn": fit["worn"], "eligible": any(x.get("id") == sid for x in able)}
    b = _book(memory)
    identity = [d[k] for k in ("run", "squad", "at", "receipt")]
    trace = _d(b.get("dispatch_trace"))
    if trace.get("identity") != identity or d["seen"] < (_int(trace.get("seen")) or 0):
        trace = b["dispatch_trace"] = {"identity": identity}
    trace["seen"] = d["seen"]
    if d["eligible"]:
        trace.setdefault("first_eligible", d["seen"])
        if not d["worn"]:
            trace["early"] = True
    if _int(trace.get("first_eligible")) is not None:
        d.update(first_eligible=trace["first_eligible"], early=trace.get("early", False))
    s["_counter_kit_dispatch"] = d


def _dispatch_snapshot(s, sid, at):
    d = _d(s.get("_counter_kit_dispatch"))
    return d if d.get("squad") == sid and d.get("at") == at else {}


def _observe(s, proposals, sid, at):
    d = _dispatch_snapshot(s, sid, at)
    if not d:
        return
    probe = _d(_d(s.get(KEY)).get("probe"))
    last = _d(probe.get("dispatch"))
    if (last.get("at"), last.get("receipt"), last.get("worn"), last.get("eligible"), last.get("reloaded"),
            last.get("first_eligible"), bool(last.get("early"))) != (
            at, d["receipt"], d["worn"], d["eligible"], probe.get("reloaded"), d.get("first_eligible"), bool(d.get("early"))):
        _fit_action(proposals, "observe", sid, "record the planner's dispatch decision for the fitting trial", at=at, dispatch=d)


def _fit_action(proposals, mode, sid, why, **data):
    priority = 1 if mode == "retire" or data.get("retire") else 6
    proposals.append(Proposal(FIT, {"type": FIT, "mode": mode, "kind": mode, "squad_id": sid, **data}, why, priority))


def _pending(s, ctx, proposals, turned_off=False):
    p = _d(_d(s.get(KEY)).get("pending"))
    sid, at = _int(p.get("squad")), _int(p.get("at"))
    if sid is None or at is None:
        return False
    calm = _safe(s, ctx.cfg, ctx.traits, stock=False)
    pair = _pairs(s)
    q = next((q for q, _ in pair if q["id"] == sid), {})
    control = _control(s, ctx.cfg, ctx.memory, pair, sid)
    probe = _d(_d(s.get(KEY)).get("probe"))
    observing = probe.get("squad") == sid
    dispatch = _dispatch_snapshot(s, sid, at)
    before = _int(_d(probe.get("dispatch")).get("before"))
    if (p.get("phase") == "prepared" or turned_off or not calm or not p.get("owns") or not q
            or q.get("orders") or q.get("members") != len(_l(p.get("rows")))
            or control is None or not 0 <= ctx.now - at <= 7 * TICKS_PER_DAY):
        _fit_action(proposals, "cancel", sid, "end the pending counter-kit fitting", at=at,
                    signature=p.get("signature"), retire=turned_off, dispatch=dispatch or None)
    elif (p.get("worn") is True and ctx.now > at and (not observing or probe.get("reloaded") is True
            and dispatch.get("worn") is True and dispatch.get("eligible") is False and before is not None
            and dispatch["seen"] > before)):
        _fit_action(proposals, "finish", sid, "the whole counter-kit is on this squad", at=at, **control, dispatch=dispatch or None)
    elif observing:
        _observe(s, proposals, sid, at)
    return True


def off(s, ctx, proposals, notes):
    clear_pending_view(s, ctx, proposals, notes)
    if _pending(s, ctx, proposals, turned_off=True):
        return
    if _d(s.get(KEY)).get("policy") is True:
        _fit_action(proposals, "retire", -1, "retire counter-kit ownership while fitting is off")
    else:
        _orphan_rule(s, ctx, proposals)


def _orphan_rule(s, ctx, proposals):
    again = _int(_d(s.get(KEY)).get("orphan_again"))
    if again is not None and again <= ctx.now:
        _fit_action(proposals, "orphans", -1, "recheck leftover item claims without changing squad equipment")


def fit_rule(s, ctx, proposals, notes):
    trial = fitting(ctx.cfg)
    if not trial:
        off(s, ctx, proposals, notes)
        return
    if _pending(s, ctx, proposals):
        return
    _orphan_rule(s, ctx, proposals)
    probe = _d(_d(s.get(KEY)).get("probe"))
    if (sid := _int(probe.get("squad"))) is not None:
        fit = _d(_d(_d(s.get(KEY)).get("done")).get(str(sid)))
        if (at := _int(fit.get("at"))) is not None:
            _observe(s, proposals, sid, at)
    plan = _stock_plan(s, ctx, proposals)
    if not plan:
        return
    q, kind, _, gear = plan
    sid, members, weapon = q["id"], q["members"], WEAPON[kind]
    have = _available_kit(s, sid)
    if not q.get("ai_uniform") or min(have[weapon], have[MAIL]) < members:
        return
    made = _int(_d(_read(ctx.memory).get("new")).get(str(sid)))
    new = made is not None and 0 <= ctx.now - made <= 7 * TICKS_PER_DAY
    conflicts = {"set_uniform", "set_uniform_weapon", "adopt_uniform", "squad_orders", "squad_station", "fill_squad", "squad_disband"}
    if any(p.action.get("squad_id") == sid and (p.action.get("type") in conflicts
           or p.action.get("type") == "squad_routine"
           and (not new or "training" not in str(p.action.get("routine")).lower())) for p in proposals):
        return
    plated = have[PLATE] >= members
    if not plated and (_live_queue(s, ctx.memory, RECIPE[PLATE]) or _work_order(s, ctx.cfg, gear, RECIPE[PLATE], members - have[PLATE])):
        return
    control = _control(s, ctx.cfg, ctx.memory, _pairs(s), sid)
    if control is None:
        return
    b = _read(ctx.memory)
    sig = f"{sid}/{kind}/{members}/{have[weapon]}/{have[MAIL]}/{have[PLATE]}/{q.get('routine')}"
    r = _d(b.get("retry"))
    if r.get("sig") == sig and (r.get("tries", 0) > len(RETRY_DAYS) or ctx.now < r.get("until", 0)):
        return
    _fit_action(proposals, "issue", sid, f"fit the {kind} kit to a squad in a quiet fitting window",
                members=members, weapon=weapon, plate=plated, **control, seen=ctx.now, created=made if new else None, signature=sig)


def keep_stock(s, ctx):
    """Keep at most one kit when the fort has other surplus pieces to melt."""
    from planner_armoury import _bare

    plan = _kit_plan(s, ctx)
    if not plan:
        return {}
    q, kind, free, gear = plan
    bare = _bare(gear)
    owned = _available_kit(s, q["id"], include_free=False)
    slots = {WEAPON[kind]: "weapons", MAIL: "body", PLATE: "body"}
    return {item: min(free[item], q["members"] - owned[item]) for item, slot in slots.items()
            if free[item] and owned[item] < q["members"] and bare.get(slot, (1, 0))[0] == 0}


def record(action, reply, memory, now):
    if (action.get("type") == "make_squad" and not (action.get("training") or action.get("dry_run"))
            and _d(reply).get("ok") is True and (sid := _int(reply.get("squad_id"))) is not None):
        made = _book(memory).setdefault("new", {})
        made[str(sid)] = now
        if len(made) > MAX_SQUADS:
            made.pop(min(made, key=made.get))
    if action.get("type") != FIT or action.get("dry_run"):
        return
    b = _book(memory)
    mode, sig = action.get("mode"), action.get("signature")
    if isinstance(sig, str) and (mode == "cancel" and _d(reply).get("ok") is True
                                 or mode == "issue" and _d(reply).get("ok") is not True):
        r = _d(b.get("retry"))
        tries = r.get("tries", 0) + 1 if r.get("sig") == sig else 1
        b["retry"] = {"mode": mode, "sig": sig, "tries": tries, "until": now + RETRY_DAYS[min(tries, len(RETRY_DAYS)) - 1]
                      * TICKS_PER_DAY}
    elif mode == "finish" and _d(reply).get("ok") is True:
        b.pop("retry", None)
