"""P3 water and power yard. Each verdict describes what the native readings show."""

from scenario_probe_trade import entry, readings

TRIALS = {
    "p3_feed": (1, "read salt and stagnant feeds below the two trial draws", 1),
    "p3_inflow": (2, "watch light aquifer inflow enter a dry catch tile", 8),
    "p3_thaw": (3, "watch seasonal ice thaw while a named cistern catch fills", 14),
    "p3_release": (4, "watch a full tank fall and a native edge fortification take water", 6),
    "p3_blocked": (5, "watch closed shutoffs and the dry side at a blocked outlet", 1),
    "p3_moat": (6, "watch a wet moat trench after its drain opens", 6),
    "p3_mist": (7, "close both linked mist intakes and watch the fall stop", 2),
    "p3_clutch": (8, "watch a linked wind clutch disengage from a working mill", 6),
    "p3_wind_loss": (9, "watch wind generation fall while the mill branch stays engaged", 6),
    "p3_well": (10, "watch the named well's bucket gain water while drawing", 10),
}
SCENARIOS = {name: entry(name, f"P3.{n}", about, days, "p3") for name, (n, about, days) in TRIALS.items()}


def enough(row, keys):
    return all(row.get(key) is not None for key in keys)


def check(tr, rule, final):
    name = rule["trial"]
    old, rows = readings(tr)
    if not rows:
        return ("void", ["no matching native sample after staging"]) if final else None
    if any(r.get("safe_depth", 0) > 0 or r.get("escape") is False for r in rows):
        return "fail", ["the dry-side tile became wet or its return walk group was lost"]
    if final and getattr(tr, "probe_last_tick", None) != tr.now:
        return "void", ["the last native read is missing or belongs to another copy"]

    def shown(text):
        return "pass", [text]

    if name == "p3_feed":
        for r in rows:
            if r.get("salt_refused") is True and r.get("stagnant_refused") is True:
                return shown(f"salt {r['salt_depth']}/7, stagnant {r['stagnant_depth']}/7, both existing well checks declined")
    elif name == "p3_inflow":
        for r in rows:
            if r.get("light") is True and r.get("catch_depth", 0) > old.get("catch_depth", 0):
                return shown(f"native light aquifer beside catch, depth {old['catch_depth']}→{r['catch_depth']}/7")
    elif name == "p3_thaw":
        for r in rows:
            if r.get("frozen") is False and r.get("source_depth", 0) > 0 and r.get("catch_depth", 0) > old.get("catch_depth", 0):
                return shown(f"seasonal footing thawed, source {r['source_depth']}/7 and catch {old['catch_depth']}→{r['catch_depth']}/7")
    elif name == "p3_release":
        wet = 0
        for r in rows:
            if r.get("gate") == "open" and r.get("edge_depth", 0) > old.get("edge_depth", 0):
                wet = max(wet, r["edge_depth"])
            if wet and r.get("tank_depth") == 0:
                return shown(f"tank 7→0/7, edge fortification reached {wet}/7")
    elif name == "p3_blocked":
        if final and all(r.get("blocked") is True and r.get("gate") == "closed" and r.get("safe_depth") == 0 for r in rows):
            return shown(f"outlet still blocked, shutoff closed and guard tile 0/7 in {len(rows)} changed sample(s)")
    elif name == "p3_moat":
        opened = next((r for r in rows if r.get("gate") == "open"), None)
        if final and opened and rows[-1].get("gate") == "open" and rows[-1].get("trench_depth", 0) >= 2:
            return shown(f"drain gate open, trench still {rows[-1]['trench_depth']}/7 at the deadline")
    elif name == "p3_mist":
        for r in rows:
            if r.get("gate") == r.get("gate2") == "closed" and r.get("fall_depth") == 0:
                return shown(f"intakes {r['gate_id']} and {r['gate2_id']} closed, fall {old['fall_depth']}→0/7")
    elif name in ("p3_clutch", "p3_wind_loss"):
        for r in rows:
            if not enough(r, ("engaged", "turning", "power", "need")):
                continue
            changed = (r["engaged"] is False and r["turning"] is True) if name == "p3_clutch" else (
                r["engaged"] is True and r["turning"] is False)
            if changed and r["power"] < r["need"]:
                return shown(f"mill {r['mill_id']}, witnessed job {old['job_id']}, power {old['power']}→{r['power']}/{r['need']}")
    else:
        empty = set()
        for r in [old, *rows]:
            if r.get("bucket_id") in empty and r.get("water") is True and r.get("drawing") is True:
                return shown(f"well {r['well_id']} drew water into bucket {r['bucket_id']}")
            if r.get("water") is False and r.get("bucket_id") is not None:
                empty.add(r["bucket_id"])

    if final:
        return "fail", [f"native readings never showed the required transition for {name}"]


KINDS = {"p3": check}


def fake(name, how, after):
    before = {
        "p3_feed": {"salt_depth": 4, "stagnant_depth": 4, "salt_refused": True, "stagnant_refused": False},
        "p3_inflow": {"catch_depth": 0, "light": True},
        "p3_thaw": {"catch_depth": 0, "source_depth": 0, "frozen": True},
        "p3_release": {"tank_depth": 7, "edge_depth": 0, "gate": "closed"},
        "p3_blocked": {"blocked": True, "gate": "closed", "safe_depth": 0},
        "p3_moat": {"trench_depth": 6, "gate": "closed"},
        "p3_mist": {"gate": "open", "gate2": "open", "gate_id": 11, "gate2_id": 12, "fall_depth": 3},
        "p3_clutch": {"mill_id": 18, "job_id": 21, "engaged": True, "turning": True, "power": 40, "need": 30},
        "p3_wind_loss": {"mill_id": 18, "job_id": 21, "engaged": True, "turning": True, "power": 40, "need": 30},
        "p3_well": {"well_id": 24, "bucket_id": 28, "water": False, "drawing": False},
    }[name]
    if not after:
        return before
    if how != "pass":
        return {**before, **({"gate": "open", "safe_depth": 1} if name == "p3_blocked" else {})}
    return {**before, **{
        "p3_feed": {"stagnant_refused": True}, "p3_inflow": {"catch_depth": 2},
        "p3_thaw": {"frozen": False, "source_depth": 4, "catch_depth": 3},
        "p3_release": {"gate": "open", "tank_depth": 0, "edge_depth": 3}, "p3_blocked": {},
        "p3_moat": {"gate": "open"}, "p3_mist": {"gate": "closed", "gate2": "closed", "fall_depth": 0},
        "p3_clutch": {"engaged": False, "power": 0}, "p3_wind_loss": {"turning": False, "power": 0},
        "p3_well": {"water": True, "drawing": True},
    }[name]}
