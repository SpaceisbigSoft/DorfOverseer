"""What a finished level, a surface building or a training squad leaves in the report (0.115 types): for tools/first_years.py and
tools/loop_sim.py, which let a temple, a hospital, a tavern or a dining hall be dug and never stand, so the planner asked for
the same one all year and every fort type built the same three things.

What it can't show: a hall that never gets its zone, its furniture or its people."""

from __future__ import annotations

WHERE = {"temple": "TEMPLE", "library": "LIBRARY", "tavern": "INN_TAVERN", "hospital": "HOSPITAL"}
ZONES = {"dining": ("DiningHall", 1), "barracks": ("Barracks", 1), "archery": ("ArcheryRange", 1), "jail": ("Dungeon", 0), "tavern": ("MeetingHall", 1),
         "temple": ("MeetingHall", 1), "suites": ("Office", 0)}


def _n(v) -> int:
    return v if type(v) is int else 0


def _dict(w: dict, *way) -> dict:
    for k in way:
        if not isinstance(w.get(k), dict):
            w[k] = {}
        w = w[k]
    return w


def _list(d: dict, k: str) -> list:
    if not isinstance(d.get(k), list):
        d[k] = []
    return d[k]


def level(w: dict, kind: str, a: dict) -> None:
    """The level `kind`, asked for with `a`, stands and is furnished (its workshops and beds: the callers')."""
    b, loc, homes = _dict(w, "buildings"), _dict(w, "locations"), w.get("homes")
    zones = _dict(b, "zones")
    if kind in ZONES:
        z, n = ZONES[kind]
        zones[z] = _n(zones.get(z)) + (n or _n(a.get("cells")) or _n(a.get("suites")) or 1)
    if kind in WHERE:
        rows, where = _list(loc, "list"), WHERE[kind]
        row = {"id": max([_n(e.get("id")) for e in rows if isinstance(e, dict)] or [-1]) + 1, "type": where, "tier": 0, "value": 500, "flags": [], "zones": [900 + len(rows)],
               "have": {}, "want": {}}
        if a.get("deity_hf") is not None:
            row["deity_hf"] = a["deity_hf"]
        elif kind == "temple":
            row["any_deity"] = True
        if a.get("size") == "grand":
            row["value"] = 5000
        rows.append(row)
        count = _dict(loc, "count")
        count[where] = _n(count.get(where)) + 1
    if kind == "tombs":
        for d, k in ((_dict(w, "dead"), "free_tombs"), (_dict(b, "other"), "Coffin")):
            d[k] = _n(d.get(k)) + (_n(a.get("coffins")) or 8)
    if kind == "dining":
        d = _dict(b, "dining")
        for k, n in (("hall", _n(a.get("tables")) or 8), ("halls", 1), ("halls_with_tables", 1)):
            d[k] = _n(d.get(k)) + n
    if kind in ("bedrooms", "suites") and isinstance(homes, dict):          # who had none moves in; the rest stand free
        n = _n(a.get("rooms") or a.get("suites")) or 4
        lack = _n(homes.get("rooms_wanted"))
        homes["rooms_wanted"] = max(0, lack - n)
        homes["free_bedrooms"] = _n(homes.get("free_bedrooms")) + max(0, n - lack)
    nobles = w.get("noble_rooms")
    if kind == "suites" and isinstance(nobles, dict):
        free = _dict(nobles, "free")
        for k in ("bedroom", "office"):
            free[k] = _n(free.get(k)) + (_n(a.get("suites")) or 1)
    if kind == "storage":
        for k in a.get("piles") or []:
            row = _dict(w, "logistics", "storage", k)
            row.update(tiles=_n(row.get("tiles")) + 49, loose=0)
    b["stockpiles"] = _n(b.get("stockpiles")) + (len(a.get("piles") or []) if kind == "storage" else 0)
    if "Craftsdwarfs" in (a.get("shops") or []) and isinstance(w.get("needs"), dict) and "craft_shops" in w["needs"]:
        w["needs"]["craft_shops"] = _n(w["needs"].get("craft_shops")) + a["shops"].count("Craftsdwarfs")


HANDS = ("battle_axe", "war_hammer", "mace", "spear", "short_sword")          # a melee weapon: armed; the rest by the piece
WORN = {"helm": ("helmed", "helms"), "mail_shirt": ("armored", "body"), "breastplate": ("armored", "body"), "gauntlets": ("gloved", "gloves"),
        "leggings": ("legged", "pants"), "greaves": ("legged", "pants"), "high_boots": ("booted", "boots"), "boots": ("booted", "boots"), "shield": ("shielded", "")}


def arms(w: dict, recipe: str, n: int) -> bool:
    """`n` arms come from the forge and are handed out at once: the squads grow as fast as their weapons (planner_gear_arms.draft_pace)."""
    if not recipe.startswith("metal_") or n <= 0:
        return False
    g, what = _dict(w, "military", "gear"), recipe[6:]
    if what in HANDS:
        for k in ("melee_given", "armed"):
            g[k] = _n(g.get(k)) + n
        return True
    if what not in WORN:
        return False
    worn, kit = WORN[what]
    g[worn] = _n(g.get(worn)) + n
    row = g.get("shields") if not kit else _dict(g, "kit").get(kit)
    if isinstance(row, dict):
        row["given"] = _n(row.get("given")) + n
        row["entries"] = max(_n(row.get("entries")), row["given"])
    return True


def _above(where: str):
    def do(w, a, r):
        done = {"stage": "done", "done": True, "kind": a.get("kind"), "standing": True, "door_built": True, "secured": True, "meeting_on": True}
        if where == "garden_court":
            w[where] = done
        else:
            _dict(w, "buildings")[where] = done
    return do


def _crops(w, a, r):
    for p in [x for v in _dict(w, "farms").values() if isinstance(v, list) for x in v]:
        if isinstance(p, dict) and _n(p.get("options")):
            p.update(fallow=False, ok_now=True, settled=True)


def _training(w, a, r):
    m = _dict(w, "military")
    rows = _list(m, "squads")
    q = next((x for x in rows if isinstance(x, dict) and x.get("training")), None)
    if a.get("mode") == "make" and q is None:
        rows.append({"id": max([_n(x.get("id")) for x in rows if isinstance(x, dict)] or [900]) + 1, "name": "", "training": True, "leader": True, "members": 4,
                     "size": 10, "orders": 0, "ai_orders": 0, "uniform": True, "routine": "Staggered training"})
        for d in (m, _dict(w, "dwarves")):
            k = "soldiers" if d is m else "in_squads"
            d[k] = _n(d.get(k)) + 4
    elif a.get("mode") == "forget" and q is not None:
        q.pop("training")


def _doors(w, a, r):
    for e in _dict(w, "locations").get("list") or []:
        if isinstance(e, dict) and e.get("id") in (a.get("ids") or []):
            e["flags"] = (["VISITORS_ALLOWED"] if a.get("visitors") else []) + (["NON_CITIZENS_ALLOWED"] if a.get("non_citizens") else [])


WRITERS = {"place_garden_court": _above("garden_court"), "place_keep": _above("keep"), "place_hall": _above("halls"), "set_farm_crops": _crops,
           "training_squad": _training, "location_access": _doors}
DELAY = {"place_garden_court": 28, "place_keep": 42, "place_hall": 28}
