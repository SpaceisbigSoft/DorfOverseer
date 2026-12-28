"""(0.110) The morning report: what one night showed, on one page, the worst first.

findings(forts)        what went wrong, each with a harm number: class (survival and defence 3, works 2)
                       x kind (KIND: a crash 10, going to and fro 8 ... a building that waits 3) x log2(1 + how often), and up to
                       half more for a rule that is refused nearly always. A refusal that names a lack
                       ("no free bolts", "nobody free") counts less than one that names a fault.
packages(forts, regs)  each package of brain/effects: met / not / no occasion, its measures, and the forts
                       that played without it beside those with it
blocks(...)            the page, as plain blocks; markdown(blocks), html(blocks)
What is routine (ROUTINE, answers "nothing to do") is one line apart, never in the ranking.
"""

from __future__ import annotations

import html as _html
import math
import re
from collections import Counter

KIND = {"crash": 10, "deaths": 9, "never": 6, "to and fro": 8, "nothing changes": 5, "refused": 4, "never built": 3, "never made": 3,
        "stopped": 3, "toggled": 2}
CLASS = {"survival": 3, "defence": 3, "works": 2}
LACK = re.compile(r"^(no |none |nobody|not enough|a link needs|# of its soldiers|found no|the caverns are sealed|someone )", re.I)
SLOTS = re.compile(r"^already # unfinished")
IDLE = re.compile(r"^(nothing |still looking|all #|# of the #|already |the taverns and temples are already|none of those units|"
                  r"the last tunnels)|nothing to (do|cancel|fix)|already restricted", re.I)
PLACED = re.compile(r"placed already|is placed and waits", re.I)       # asked again for what waits to be built: a fault
# done over and over by design: looks, settings renewed, daily work. Anything not here is shown.
ROUTINE = {"scan_entrances", "dismiss_alerts", "survey_water", "approve_orders", "kitchen_drinks", "kitchen_cheap", "relieve_haulers",
           "open_trade", "close_trade", "trade_terms", "trade_deal", "call_trader", "arm_gates", "civ_alert", "alarm_watch", "squad_orders",
           "squad_station", "send_mission", "join_levels", "cistern_step", "unpause", "census", "recreation", "give_trinkets",
           "set_farm_crops", "seed_reserve", "paint_traffic", "break_fights", "orders_first", "assign_labor", "work_order", "bring_goods",
           "unload_depot", "squad_routine", "gather_plants", "alarm_work_in", "refresh_shelter", "fight_watch", "wood_focus", "speed_tuning",
           "mood_rush", "arrivals_leash", "seal_keep"}       # (0.111) seal_keep renews the plan, stale after 3 days: its verdict says how the seal holds
WORKS_RULES = re.compile(r"cavern_way|landmark|mission|siege_shop|kiln|inner_depot|grove|artifact|instrument|library|polish|waterworks")
RULE_CLASS = {"fortify_post": "defence", "arrivals_leash": "defence"}


def _class(rule, types, effects_class) -> str:
    for t in types:
        if effects_class.get(t):
            return effects_class[t]
    if rule in RULE_CLASS:
        return RULE_CLASS[rule]
    if WORKS_RULES.search(str(rule)):
        return "works"
    try:
        import hold_classes
        c = hold_classes.rule_class(rule)
    except Exception:  # noqa: BLE001
        c = None
    return c if c in ("survival", "defence") else "works"


def _of_the_night(forts, regs) -> list:
    """The packages that could speak in these logs: the base, and those the forts' own ledgers name. A package
    written later must not change the report of an old night (24 Dec: the barracks fell from 5th to 11th)."""
    had = {file for f in forts for file in (*f["packages"], *f["effects"])}
    return [q for q in regs if q["base"] or q["file"] in had]


def effect_classes(regs) -> dict:
    return {e["action"]: e["class"] for q in _base_first(regs) for e in q["effects"]}


def _base_first(regs) -> list:
    return sorted(regs, key=lambda q: not q["base"])


def _one(kind, cls, key, text, by: dict, factor=1.0, rule=None) -> dict:
    n = sum(by.values())
    return {"key": key, "kind": kind, "class": cls, "text": text, "n": n, "forts": dict(sorted(by.items())), "rule": rule,
            "harm": round(CLASS.get(cls, 2) * KIND[kind] * math.log2(1 + n) * factor, 1)}


def _plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def death_text(ds: list) -> str:
    """'17 killed by an animal (birds)...' by class, the most first."""
    names = {"other_enemy": "killed by an animal or enemy", "were": "a werebeast", "failed_mood": "a strange mood that failed",
             "thirst_inside": "thirst", "old_age": "old age", "great_beast": "a great beast", "semi_megabeast": "a giant", "own_fight": "a fight of their own",
             "stress_insanity": "madness", "drowned": "drowned", "stranded": "shut outside", "unknown": "no cause known"}
    out = []
    for c, n in Counter(d["class"] for d in ds).most_common():
        by = Counter(kind_of_killer(d["killer"]) for d in ds if d["class"] == c and d.get("killer"))
        out.append(f"{n} {names.get(c, c)}" + (f" ({', '.join(f'{k} {v}' for k, v in by.most_common(4))})" if by and c != "were" else ""))
    return "; ".join(out)


def kind_of_killer(name) -> str:
    t = str(name or "").split(",")[-1].strip()
    return re.sub(r"^(Agitated|Ghostly)\s+", "", t) or "?"


def findings(forts: list[dict], regs=()) -> list[dict]:
    regs = _of_the_night(forts, regs)
    cls_of, out = effect_classes(regs), []
    want = {e["action"]: e["what"] for q in _base_first(regs) for e in q["effects"]}

    def add(*a, **k):
        out.append(_one(*a, **k))

    def by_fort(pick) -> dict:
        """{key: {fort: number}} of what pick(fort) gives as (key, number)."""
        got: dict = {}
        for f in forts:
            for k, n in pick(f):
                got.setdefault(k, Counter())[f["label"]] += n
        return got
    for k, by in by_fort(lambda f: f["errors"].items()).items():
        add("crash", "survival", f"error|{k}", f"Error in the program: {k}", by)
    for k, by in by_fort(lambda f: [(x.split(":")[0], n) for x, n in f["failed_steps"].items()]).items():
        add("crash", "survival", f"step|{k}", f"The step {k} failed", by)
    dead = {f["label"]: len(f["deaths"]) for f in forts if f["deaths"]}
    if dead:
        add("deaths", "survival", "deaths", f"{_plural(sum(dead.values()), 'citizen')} dead: " + death_text([d for f in forts for d in f["deaths"]]), dead)
    # the ledger's word
    never: dict = {}
    for f in forts:
        for file, acts in f["effects"].items():
            for a, e in acts.items():
                bad = e.get("never", 0) + e.get("undone", 0)
                q = never.setdefault((a, e.get("what")), {"by": {}, "class": e.get("class"), "never": 0, "undone": 0, "good": 0, "file": file})
                if bad:
                    q["by"][f["label"]] = q["by"].get(f["label"], 0) + bad
                for v in ("never", "undone"):
                    q[v] += e.get(v, 0)
                q["good"] += e.get("seen", 0) + e.get("late", 0)      # (0.117: a fort read before the first bad one counts too)
    for (a, what), q in never.items():
        if not q["by"]:
            continue
        said = " and ".join(x for x in (f"{q['never']} never" if q["never"] else "", f"{q['undone']} undone again" if q["undone"] else "") if x)
        add("never", q["class"], f"never|{a}|{what}", f"{a} was ordered, but \"{what}\" came true {q['good']} times, {said}", q["by"],
            factor=1 + 0.5 * (q["never"] + q["undone"]) / max(1, q["never"] + q["undone"] + q["good"]), rule=a)
    # refusals, by rule and reason
    slots = Counter()
    done = Counter()
    asked = Counter()
    for f in forts:
        for r, q in f["rules"].items():
            done[r] += q["ok"]
            asked[r] += q["ok"] + q["refused"] + q["lost"]
    refused: dict = {}
    for f in forts:
        for r, q in f["rules"].items():
            for why, n in q["why"].items():
                if SLOTS.match(why):
                    slots[f["label"]] += n
                elif PLACED.search(why) or not IDLE.search(why):
                    e = refused.setdefault((r, why), {"by": Counter(), "types": q["types"]})
                    e["by"][f["label"]] += n
    for (r, why), e in refused.items():
        n = sum(e["by"].values())
        if n >= 5:
            share = 1 - done[r] / max(1, asked[r])
            tail = "; it was never once taken" if not done[r] else f"; taken {done[r]} of {asked[r]} times" if share >= 0.3 else ""
            add("refused", _class(r, e["types"], cls_of), f"refused|{r}|{why[:70]}", f"{r} refused: {why}{tail}", dict(e["by"]),
                factor=(0.7 if LACK.match(why) else 1.2) * (1 + 0.5 * share), rule=r)
    if sum(slots.values()) >= 5:
        add("refused", "works", "refused|slots", "New levels refused: too many unfinished ones already (all rules together)", dict(slots), factor=0.7)
    # the same thing on the same target again
    again: dict = {}
    for f in forts:
        for s in f["same"]:
            if s["back"] >= 3:
                k = (s["rule"], "to and fro", tuple(sorted(s["stages"][:4])))
                again.setdefault(k, {"by": Counter(), "s": s})["by"][f["label"]] += s["back"]
            real = s["top"] - s["nothing"]
            if real >= 10 and not s["did"] and s["type"] not in ROUTINE and s["back"] < 3:
                again.setdefault((s["rule"], "nothing changes", ()), {"by": Counter(), "s": s})["by"][f["label"]] += s["n"]
    for (r, kind, stages), e in again.items():
        s, n = e["s"], sum(e["by"].values())
        text = (f"{r} goes to and fro: {', '.join(x.replace('_', ' ') for x in s['stages'][:3])}; back at a step it had left {n} times" if stages else
                f"{r}: {s['type']} on the same spot {n} times, answered \"ok\" each time with the same words ({_brief(s['answer'])})")
        text += f". Wanted: {want[s['type']]}" if s["type"] in want else ""
        add(kind, _class(r, [s["type"]], cls_of), f"{kind}|{r}", text, dict(e["by"]), rule=r)
    flips: dict = {}
    for f in forts:
        for t in f["toggles"]:
            flips.setdefault((t["rule"], t["type"]), Counter())[f["label"]] += t["back"]
    for (r, t), by in flips.items():
        if sum(by.values()) >= 10:
            add("toggled", _class(r, [t], cls_of), f"toggled|{r}|{t}", f"{r} switched {t} on and off again within 28 days {sum(by.values())} times", dict(by), rule=r)
    # waits
    over: dict = {}
    for f in forts:
        for k, e in f["overdue"].items():
            q = over.setdefault(k, {"by": Counter(), "days": 0, "what": Counter()})
            q["by"][f["label"]] += e["n"]
            q["days"] = max(q["days"], e["days"])
            q["what"].update(e["what"])
    for k, q in over.items():
        n = sum(q["by"].values())
        if n >= 5 or q["days"] >= 336:
            add("never built", "works", f"built|{k}", f"{n} buildings wait, the oldest {q['days']} days: {k} "
                f"({', '.join(f'{w} {c}' for w, c in q['what'].most_common(4))})", dict(q["by"]), factor=1 + 0.5 * min(1, q["days"] / 672))
    made: dict = {}
    for f in forts:
        for r, e in f["orders"].items():
            if e["stuck"]:
                q = made.setdefault(r, {"by": Counter(), "ordered": 0})
                q["by"][f["label"]] += e["stuck"]
                q["ordered"] += e["ordered"]
    for r, q in made.items():
        n = sum(q["by"].values())
        share = min(1.0, n / max(1, q["ordered"]))
        if n >= 5 and share >= 0.2:
            add("never made", "works", f"order|{r}", f"{n} of {q['ordered']} orders for {r.replace('_', ' ')} given up as stuck", dict(q["by"]), factor=0.7 + 0.6 * share)
    for g in sorted({g for f in forts for g in f["missions"]}):
        rows = [(f["label"], f["missions"][g]) for f in forts if g in f["missions"]]
        n, tried = sum(e["stopped"] for _, e in rows), sum(e["tried"] for _, e in rows)
        if n >= 3 and n >= 0.2 * tried:
            why = Counter()
            for _, e in rows:
                why.update(e["why"])
            add("stopped", "works", f"mission|{g}", f"{n} of {tried} missions \"{g}\" were stopped at the screen: {why.most_common(1)[0][0] if why else '?'}",
                {a: e["stopped"] for a, e in rows if e["stopped"]}, factor=0.7 + 0.6 * n / tried, rule="mission")
    out.sort(key=lambda x: (-x["harm"], x["key"]))
    return out


def _brief(answer: str) -> str:
    """The first few plain values of an answer."""
    got = re.findall(r'"(\w+)": ("[^"]{0,30}"|-?\d+(?:\.\d+)?)', answer)[:4]
    return ", ".join(f"{k} " + v.strip('"') for k, v in got) or "ok"


def routine(forts: list[dict]) -> list[tuple]:
    """[(action, times)] of what is done over and over by design."""
    c = Counter()
    for f in forts:
        for s in f["same"]:
            if s["type"] in ROUTINE and not (s["type"] == "work_order"):
                c[s["type"]] += s["n"]
    return c.most_common(12)


# --- the packages -----------------------------------------------------------------------------------------------

def value_over(days: list, over: str = "median"):
    """One number of a measure's days ([value, days, days in the last season])."""
    late = [(v, n) for v, _, n in days if n > 0] or [(v, n) for v, n, _ in days]
    every = [(v, n) for v, n, _ in days]
    if not every:
        return None
    if over == "last":
        return days[-1][0]
    if over == "max":
        return max(v for v, _ in every)
    if over == "min":
        return min(v for v, _ in every)
    if over == "sum":
        return round(sum(v * n for v, n in every), 1)
    if over == "mean":
        return round(sum(v * n for v, n in late) / sum(n for _, n in late), 1)
    half, run = sum(n for _, n in late) / 2, 0
    for v, n in sorted(late):
        run += n
        if run >= half:
            return v
    return None


def _middle(xs):
    xs = sorted(x for x in xs if x is not None)
    return None if not xs else xs[len(xs) // 2] if len(xs) % 2 else round((xs[len(xs) // 2 - 1] + xs[len(xs) // 2]) / 2, 2)


def deaths_a_year(fs) -> float | None:
    y = sum(f["years"] for f in fs)
    return round(sum(len(f["deaths"]) for f in fs) / y, 2) if y >= 0.1 else None


def packages(forts: list[dict], regs: list[dict]) -> list[dict]:
    from effects import good_test
    out = []
    for q in regs:
        on, off, mixed = [], [], []                     # (0.117) mixed: switched in the middle of its log, on neither side of "With and without"
        for f in forts:
            if (f["packages"].get(q["file"]) or {}).get("changed"):
                on.append(f)
                mixed.append(f["label"])
                continue
            state = (f["packages"].get(q["file"]) or {}).get("on")
            if state is None and q["switches"] and any(s in f["off"] for s in q["switches"]):
                state = False
            (off if state is False else on).append(f)
        counts, by_action = Counter(), {}
        for f in on:
            for a, e in (f["effects"].get(q["file"]) or {}).items():
                for v in ("seen", "late", "never", "undone", "unknown"):
                    counts[v] += e.get(v, 0)
                    by_action.setdefault(a, Counter())[v] += e.get(v, 0)
        ms, bad, good = [], 0, 0
        for m in q["measures"]:
            test = good_test(m["good"])

            def read(f):
                days = next((x["days"] for x in f["measures"] if x["file"] == q["file"] and x["name"] == m["name"]), [])
                return value_over(days, m["over"])
            vals = {f["label"]: read(f) for f in on}
            vals = {k: v for k, v in vals.items() if v is not None}
            other = {f["label"]: v for f in off if (v := read(f)) is not None}
            held = [test(v) for v in vals.values()] if test else []
            ok = None if not held else sum(held) * 2 > len(held)
            bad, good = bad + (ok is False), good + (ok is True)
            ms.append({"name": m["name"], "good": m["good"], "on": vals, "pure": {k: v for k, v in vals.items() if k not in mixed}, "off": other, "ok": ok, "held": f"{sum(held)} of {len(held)}" if held else ""})
        judged = sum(counts[v] for v in ("seen", "late", "never", "undone"))
        wrong = counts["never"] + counts["undone"]
        record = any(f["ledger"] for f in on)
        asked = sum(sum(r["types"].get(e["action"], 0) for r in f["rules"].values()) for f in on for e in q["effects"])
        if not on:
            verdict = "off everywhere"
        elif bad or (wrong >= 2 and wrong > 0.2 * judged) or (wrong and wrong == judged and not good):      # (0.118v: its one deed failed: "met")
            verdict = "not met"
        elif good or judged:
            verdict = "met"
        elif not record and asked:
            verdict = "no record"
        else:
            verdict = "no occasion"
        out.append({"package": q["package"], "title": q["title"], "done": q["done"], "file": q["file"], "switches": q["switches"], "verdict": verdict,
                    "counts": dict(counts), "actions": {a: dict(c) for a, c in by_action.items()}, "asked": asked, "measures": ms,
                    "on": [f["label"] for f in on], "off": [f["label"] for f in off],
                    "mixed": mixed, "deaths_on": deaths_a_year([f for f in on if f["label"] not in mixed]), "deaths_off": deaths_a_year(off) if off else None})
    return out


# --- the numbers of a run, to hold against another ----------------------------------------------------------

def numbers(forts: list[dict], found: list[dict]) -> dict:
    ok = sum(q["ok"] for f in forts for q in f["rules"].values())
    no = sum(q["refused"] + q["lost"] for f in forts for q in f["rules"].values())
    ordered = sum(e["ordered"] for f in forts for e in f["orders"].values())
    stuck = sum(e["stuck"] for f in forts for e in f["orders"].values())
    years = round(sum(f["years"] for f in forts), 2)
    v = Counter()
    for f in forts:
        for acts in f["effects"].values():
            for e in acts.values():
                for k in ("seen", "late", "never", "undone"):
                    v[k] += e.get(k, 0)
    return {"years": years, "deaths a fort-year": deaths_a_year(forts), "actions refused, %": round(100 * no / (ok + no), 1) if ok + no else None,
            "orders given up as stuck, %": round(100 * stuck / ordered, 1) if ordered else None,
            "errors in the program": sum(sum(f["errors"].values()) for f in forts),
            "buildings overdue, a fort": round(sum(e["n"] for f in forts for e in f["overdue"].values()) / max(1, len(forts)), 1),
            "ordered, never happened, %": round(100 * (v["never"] + v["undone"]) / sum(v.values()), 1) if sum(v.values()) else None,
            "found": {x["key"]: round(x["n"] / years, 2) if years else x["n"] for x in found}, "texts": {x["key"]: x["text"] for x in found[:40]}}


def difference(now: dict, before: dict) -> dict:
    rows = [(k, before.get(k), now.get(k)) for k in now if k not in ("found", "texts")]
    a, b = before.get("found") or {}, now["found"]
    first = {k: i for i, k in enumerate(b)}
    return {"rows": rows, "gone": [k for k in a if k not in b][:10], "new": [k for k in b if k not in a][:10],
            "worse": sorted((k for k in b if k in a and b[k] > 2 * a[k] and first[k] < 40), key=first.get)[:6]}


def inbox(entries: list[dict], found: list[dict]) -> tuple[list, int]:
    """The open entries that speak of what was found, in the order of the findings; how many open ones do not."""
    left = [e for e in entries if isinstance(e, dict) and e.get("state") == "open"]
    out = []
    for i, x in enumerate(found[:20]):
        rule = x.get("rule")
        for e in [e for e in left if rule and e.get("rule") == rule]:
            left.remove(e)
            out.append({"nr": i + 1, "id": e.get("id"), "title": str(e.get("title"))[:140], "count": e.get("count"), "since": str(e.get("first_seen"))[:10]})
    return out, len(left)


# --- the page ---------------------------------------------------------------------------------------------------

def _where(by: dict) -> str:
    return " ".join(f"{k} {v}" for k, v in by.items())


def _n(v) -> str:
    return "-" if v is None else f"{v:g}" if isinstance(v, float) else str(v)


def blocks(forts, found, packs, diff=None, box=None, broken=None, title="Morning report") -> list:
    b: list = [("h1", title)]
    dead = sum(len(f["deaths"]) for f in forts)
    yrs = sum(f["years"] for f in forts)
    b.append(("p", f"{_plural(len(forts), 'fort')}, {yrs:.1f} fort-years, {dead} dead ({_n(deaths_a_year(forts))} a fort-year), "
              f"{sum(sum(f['errors'].values()) for f in forts)} errors in the program."))
    b.append(("table", ["Fort", "Version", "Years", "Dead", "Actions refused", "Errors", "Switched off", "Effect ledger"],
              [[f["label"], f["versions"][-1] if f["versions"] else "?", f"{f['years']:.1f}", len(f["deaths"]),
                f"{sum(q['refused'] + q['lost'] for q in f['rules'].values())} of {sum(q['refused'] + q['lost'] + q['ok'] for q in f['rules'].values())}",
                sum(f["errors"].values()), ", ".join(f["off"]) or "-", "yes" if f["ledger"] else "none"] for f in forts]))
    b.append(("h2", "The worst first"))
    b.append(("list", [f"**{x['kind']}** ({x['class']}, {_where(x['forts'])}): {x['text']}" for x in found[:10]] or ["Nothing found."], True))
    if any(f["deaths"] for f in forts):
        b.append(("h2", "Deaths by cause"))
        b.append(("table", ["Fort", "Dead", "Causes"], [[f["label"], len(f["deaths"]), death_text(f["deaths"])] for f in forts if f["deaths"]]))
    b.append(("h2", "Packages"))
    if not any(f["ledger"] for f in forts):
        b.append(("p", "These logs have no effect ledger (older than 0.110): \"no record\" means that the actions were done and nobody checked them."))
    shown = [q for q in packs if q["verdict"] not in ("no occasion", "off everywhere", "no record")]
    order = {"not met": 0, "met": 1}
    rows = []
    for q in sorted(shown, key=lambda q: order.get(q["verdict"], 2)):
        c = q["counts"]
        said = ", ".join(f"{c[k]} {k}" for k in ("seen", "late", "never", "undone") if c.get(k)) or "-"
        ms = "; ".join(f"{m['name']}: {_n(_middle(m['on'].values()))} (wanted {m['good']}" + (f", held in {m['held']})" if m["held"] else ")") for m in q["measures"] if m["on"]) or "-"
        rows.append([f"{q['package']} {q['title']}", q["verdict"], q["done"], ms, said])
    if rows:
        b.append(("table", ["Package", "", "Done when", "Measured", "Effects"], rows))
    for v, words in (("no occasion", "No occasion"), ("no record", "Done, but no record"), ("off everywhere", "Off in every fort")):
        names = [f"{q['package']} {q['title']}" for q in packs if q["verdict"] == v]
        if names:
            b.append(("p", f"{words}: {'; '.join(names)}."))
    if not packs:
        b.append(("p", "No package file was found in brain/effects."))
    rows = []
    for q in packs:
        if q["off"] and len(q["on"]) > len(q["mixed"]):
            for m in q["measures"]:
                if m["pure"] and m["off"]:
                    rows.append([f"{q['package']} {q['title']}", ", ".join(q["off"]), m["name"], _n(_middle(m["off"].values())), _n(_middle(m["pure"].values())), str(m["good"])])
            rows.append([f"{q['package']} {q['title']}", ", ".join(q["off"]), "deaths a fort-year", _n(q["deaths_off"]), _n(q["deaths_on"]), "fewer"])
    if rows:
        b.append(("h2", "With and without"))
        b.append(("p", "One fort without a package against the others is a hint, not a proof: the forts differ in more than that."))
        b.append(("table", ["Package", "Off in", "Measure", "Without", "With", "Wanted"], rows))
    if found[10:]:
        b.append(("h2", "Also found"))
        b.append(("list", [f"{x['kind']} ({_where(x['forts'])}): {x['text']}" for x in found[10:30]], False))
    if diff:
        b.append(("h2", "Against the earlier run"))
        b.append(("table", ["", "Earlier", "Now"], [[k, _n(x), _n(y)] for k, x, y in diff["rows"]]))
        for k, w in (("gone", "Gone"), ("new", "New"), ("worse", "More than twice as often")):
            if diff[k]:
                b.append(("p", f"{w}: " + "; ".join(x.replace("|", " ") for x in diff[k]) + "."))
    if box:
        b.append(("h2", "Open in the suggestion inbox"))
        b.append(("list", [f"to {e['nr']}: [{e['id']}] {e['title']} ({e['count']}x since {e['since']})" for e in box[0][:12]] or ["No open entry speaks of these."], False))
        b.append(("p", f"{box[1]} more open entries don't touch the twenty worst."))
    r = routine(forts)
    if r:
        b.append(("h2", "Routine, not judged"))
        b.append(("p", ", ".join(f"{k} {n}" for k, n in r) + "."))
    if broken:
        b.append(("h2", "Broken effect files"))
        b.append(("list", [f"{k}: {v}" for k, v in sorted(broken.items())], False))
    return b


def markdown(bs: list) -> str:
    out = []
    for x in bs:
        if x[0] in ("h1", "h2"):
            out += ["#" * int(x[0][1]) + " " + x[1], ""]
        elif x[0] == "p":
            out += [x[1], ""]
        elif x[0] == "list":
            out += [(f"{i}. " if x[2] else "- ") + t for i, t in enumerate(x[1], 1)] + [""]
        else:
            cell = lambda v: str(v).replace("|", "/").replace("\n", " ")  # noqa: E731
            out += ["| " + " | ".join(map(cell, x[1])) + " |", "|" + "---|" * len(x[1])] + ["| " + " | ".join(map(cell, r)) + " |" for r in x[2]] + [""]
    return "\n".join(out)


STYLE = """:root{color-scheme:light dark}body{font:15px/1.5 system-ui,sans-serif;max-width:72rem;margin:2rem auto;padding:0 1rem}
h1{font-size:1.5rem}h2{font-size:1.1rem;margin-top:2rem}table{border-collapse:collapse;width:100%}div{overflow-x:auto}
th,td{text-align:left;vertical-align:top;padding:.35rem .6rem;border-bottom:1px solid #8884}th{font-weight:600}li{margin:.3rem 0}
.bad{color:#b3261e;font-weight:600}.good{color:#1b7f3b;font-weight:600}
@media(prefers-color-scheme:dark){.bad{color:#ff8a80}.good{color:#7ddc9a}}"""


def html(bs: list) -> str:
    def t(v):
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", _html.escape(str(v)))
        return {"not met": '<span class="bad">not met</span>', "met": '<span class="good">met</span>'}.get(s, s)
    out = []
    for x in bs:
        if x[0] in ("h1", "h2", "p"):
            out.append(f"<{x[0]}>{t(x[1])}</{x[0]}>")
        elif x[0] == "list":
            tag = "ol" if x[2] else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{t(i)}</li>" for i in x[1]) + f"</{tag}>")
        else:
            out.append("<div><table><tr>" + "".join(f"<th>{t(c)}</th>" for c in x[1]) + "</tr>"
                       + "".join("<tr>" + "".join(f"<td>{t(c)}</td>" for c in r) + "</tr>" for r in x[2]) + "</table></div>")
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f"<title>{_html.escape(bs[0][1])}</title><style>{STYLE}</style><body>" + "\n".join(out) + "</body></html>\n")
