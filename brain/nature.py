"""(0.109 u4) The land as part of the fort: a volcano, river, brook, lake or cliff near the first stair gets a
name and a hall of its own on the side that faces it, and is offered to the ruler as a lead.

    seen(state)                       the features near the stair, nearest first ([] when none is known)
    chosen(state, memory, cfg)        the one this fort takes to heart: {kind, name, x, y, dist, dir, ...} or None
    claim(state, memory, cfg, wish)   the landmark about to be planned lies by it: {name, kind, toward} or None
    kept(memory)                      that landmark stands: no other gets it
    lead(state)                       a sentence for the charter's seeds, or None

Which feature, its name and which hall: drawn from the fort's own seed, leaning on the charter's attitude to
danger, so two forts on one map part here too. Nothing is copied from anywhere: the shapes stay those of the
fort's own design language, only the place and the name come from the land.
What it reads: founding.site.nature (lua/ai-builder-stairsite.lua nature_near), only what lies under the open
sky, and caverns the dwarves have found. A fort founded before 0.109 has no such list: nothing changes for it.
Switch: stairsite_nature. State: memory.ext["stairsite"]["nature"]. Pure: no game access.
"""

from __future__ import annotations

import hashlib

__all__ = ["KINDS", "seen", "chosen", "claim", "kept", "gone", "lead"]

KINDS = ("volcano", "river", "brook", "lake", "cliff", "cavern")
WORDS = {"volcano": "a volcano's open pipe", "river": "a river", "brook": "a brook", "lake": "a lake",
         "cliff": "a cliff", "cavern": "a cavern they have found"}
# how much each attitude to danger (ruler_charter.DANGERS) leans to a feature; 1 when not said
LEAN = {"hides": {"cavern": 2, "cliff": 2, "lake": 0.5}, "holds": {"cliff": 2.5, "river": 1.5},
        "baits": {"volcano": 2, "river": 1.5}, "duels": {"volcano": 2, "cavern": 1.5}}
RARE = {"volcano": 4, "river": 2, "cliff": 2, "cavern": 1.5, "lake": 1.2, "brook": 1}
FIRST = {"volcano": ("Ember", "Cinder", "Furnace", "Ash", "Fire"), "river": ("Long", "Grey", "Loud", "Silt", "Cold"),
         "brook": ("Silver", "Reed", "Quick", "Pebble", "Low"), "lake": ("Still", "Mirror", "Moss", "Dark", "Heron"),
         "cliff": ("High", "Crag", "Wind", "Raven", "Sheer"), "cavern": ("Hollow", "Echo", "Deep", "Spore", "Blind")}
LAST = {"volcano": ("mouth", "throat", "well", "crown"), "river": ("water", "run", "ford", "bend"),
        "brook": ("brook", "rill", "water", "beck"), "lake": ("mere", "pool", "water", "tarn"),
        "cliff": ("face", "wall", "brow", "edge"), "cavern": ("dark", "vault", "gulf", "hall")}
# the landmark kinds (planner_design.LANDMARK_ENV) that can lie by one: halls in the rock
HALLS = ("great_hall", "god_hall", "chronicle_hall", "garden_court", "descent", "necropolis")


def _d(v) -> dict:
    return v if isinstance(v, dict) else {}


def _l(v) -> list:
    return v if isinstance(v, list) else []


def _int(v):
    return v if type(v) is int and abs(v) < 1e6 else None


def _draw(*parts) -> int:
    return int(hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:12], 16)


def _on(cfg) -> bool:
    return _d(cfg).get("stairsite_nature", True) is not False


def seen(state) -> list[dict]:
    site = _d(_d(_d(state).get("founding")).get("site"))
    out = []
    for r in _l(site.get("nature")):
        r = _d(r)
        if r.get("kind") in KINDS and None not in (_int(r.get("x")), _int(r.get("y")), _int(r.get("dist"))):
            out.append({"kind": r["kind"], "x": r["x"], "y": r["y"], "dist": r["dist"],
                        "dir": r["dir"] if isinstance(r.get("dir"), str) else None, "drop": _int(r.get("drop"))})
    return out


def _seed(state) -> str:
    s = _d(state)
    return f"{_d(_d(_d(s.get('founding')).get('site'))).get('seed')}|{_d(s.get('fort')).get('name')}"


def _book(memory) -> dict:
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        return {}
    own = ext.setdefault("stairsite", {})
    return own if isinstance(own, dict) else {}


def _charter(memory, cfg) -> dict:
    try:
        import ruler_charter
        return _d(ruler_charter.current(memory, _d(cfg)))
    except Exception:  # noqa: BLE001  (no ruler: no leaning)
        return {}


def chosen(state, memory, cfg) -> dict | None:
    """Drawn once and kept: the fort never changes its mind about it."""
    if not _on(cfg):
        return None
    book = _book(memory)
    if isinstance(book.get("nature"), dict) and book["nature"].get("kind") in KINDS:
        return book["nature"]
    rows = seen(state)
    if not rows:
        return None
    lean = LEAN.get(_charter(memory, cfg).get("danger"), {})
    seed = _seed(state)

    def pull(r):
        weight = RARE[r["kind"]] * lean.get(r["kind"], 1) / (1 + r["dist"] / 40)
        return (_draw(seed, "nature", r["kind"]) % 10_000 / 10_000 + 1e-6) ** (1 / weight)
    r = max(rows, key=pull)
    name = (FIRST[r["kind"]][_draw(seed, "first") % 5] + LAST[r["kind"]][_draw(seed, "last") % 4]).capitalize()
    out = dict(r, name=name)
    book["nature"] = out
    return out


def claim(state, memory, cfg, wish, others=()) -> dict | None:
    """What the landmark `wish` gets of it: once a fort, and only a hall in the rock. others: the landmarks on
    record; one that was dropped, or given another place, leaves it to the next."""
    if _d(wish).get("kind") not in HALLS:
        return None
    f = chosen(state, memory, cfg)
    held = any(_d(e).get("nature") and _d(e).get("status") != "dropped" for e in others or ())
    if f is None or f.get("hall") == "stands" or held:
        return None
    return {"kind": f["kind"], "name": f["name"], "toward": {"x": f["x"], "y": f["y"]}}


def kept(memory) -> None:
    f = _book(memory).get("nature")
    if isinstance(f, dict):
        f["hall"] = "stands"


def words(r: dict) -> str:
    drop = f" {r['drop']} levels high" if r["kind"] == "cliff" and r.get("drop") else ""
    way = f" to the {r['dir']}" if r.get("dir") else ""
    return f"{WORDS[r['kind']]}{drop}, {r['dist']} tiles{way}"


def lead(state) -> str | None:
    rows = sorted(seen(state), key=lambda r: (-RARE[r["kind"]], r["dist"]))[:3]
    return f"The land beside the first stair: {'; '.join(words(r) for r in rows)}." if rows else None
