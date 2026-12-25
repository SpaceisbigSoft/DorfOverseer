"""(0.112, 7.4) Every squad has a name of its own, by the fort's character.

No squad of any fort ever had one: the report of 25 Dec shows eight squads called ''. The bridge could name them
(name_squad, lua/ai-feat-naming.lua) and only the ruler asked, who is off. Now one squad a day gets a name nobody
else in the fort has: the noun by the preset the sliders lie nearest to, the word before it by the fort's seed,
so that two War-holds differ too. Only a squad with no name at all, at home, in peace; a name once there stays.

Switch: saga_squad_names_on. State: memory.ext["saga"]["squad_names"] = {squad id: times refused}.
"""

from __future__ import annotations

import zlib

from digest import _d, _l
from planner_core import Proposal, is_ranged

CONFIG = {"saga_squad_names_on": True, "saga_squad_name_cooldown_ticks": 1200}
RULES = ("saga_squad_name",)
TRIES = 3

WORDS = ("Grim", "Iron", "Silver", "Hollow", "Bright", "Stubborn", "Burning", "Seventh", "Granite", "Weathered", "Laughing", "Black",
         "Sworn", "Copper", "Winter", "Unbent", "Scarred", "Golden", "Patient", "Thundering", "Pale", "Crimson", "Old", "Restless")
MELEE = {
    "War-hold": ("Shieldbearers", "Wallwardens", "Oathkeepers", "Ironhands", "Vanguard", "Bonecutters", "Stormguard", "Helmsplitters",
                 "Warhounds", "Bulwark"),
    "Monastery": ("Vigil", "Bellringers", "Penitents", "Candle Guard", "Lantern Keepers", "Cloister Watch", "Psalm Singers", "Almsgivers",
                  "Relic Guard", "Faithful"),
    "Merchant city": ("Coinwardens", "Tollkeepers", "Market Watch", "Purse Guard", "Strongbox Company", "Sealbearers", "Free Company",
                      "Lamplighters", "Weighmasters", "Guildguard"),
    "Hermit hold": ("Doorwardens", "Keyholders", "Silent Few", "Threshold Guard", "Last Lock", "Listeners", "Shadow Watch", "Gatewatch",
                    "Stone Ears", "Unseen"),
    "Deep mine": ("Deepdelvers", "Rockbreakers", "Vein Guard", "Tunnel Wardens", "Pit Company", "Ore Hounds", "Shaft Guard", "Lodebearers",
                  "Hammerfall", "Cavers"),
    "Garden fort": ("Hedgekeepers", "Thorns", "Harvest Guard", "Orchard Watch", "Reapers", "Furrow Guard", "Root Company", "Scythes",
                    "Bramble Watch", "Beekeepers"),
}
RANGED = {
    "War-hold": ("Boltstorm", "Loophole Guard", "Long Eyes", "Quarrels"),
    "Monastery": ("Starwatchers", "Steeple Watch", "Swift Prayers", "Watchful Eyes"),
    "Merchant city": ("Fowlers", "Rooftop Watch", "Sharp Dealers", "Crane Company"),
    "Hermit hold": ("Slit Eyes", "Night Fowlers", "Whisperbolts", "Owls"),
    "Deep mine": ("Sparrows", "Cave Swallows", "Lampshots", "Gallery Guard"),
    "Garden fort": ("Crowscarers", "Wasps", "Finches", "Treetop Watch"),
}


def name_for(traits: dict, seed, squad_id: int, ranged: bool, taken: list, tries: int = 0) -> str | None:
    """A name nobody in the fort has, the same each time it is asked; None: every one is given."""
    from design_rules import nearest_preset
    who = nearest_preset(traits) or "War-hold"
    nouns = (RANGED if ranged else MELEE).get(who) or MELEE["War-hold"]
    at = zlib.crc32(f"{seed}|squads".encode())
    low = [str(t).strip().lower() for t in taken if str(t or "").strip()]
    fresh = [n for n in nouns if not any(n.lower() in t for t in low)]
    if not fresh:                                     # (more squads than nouns: the word before it tells them apart)
        fresh = list(nouns)
    n = len(low) + tries
    for i in range(len(WORDS)):
        name = f"The {WORDS[(at + 7 * n + i) % len(WORDS)]} {fresh[(at // 31 + tries) % len(fresh)]}"
        if not any(name.lower() in t or t in name.lower() for t in low):
            return name
    return None


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    cfg = ctx.cfg
    mil = _d(s.get("military"))
    if cfg.get("saga_squad_names_on") is not True or "military" in _d(s.get("_errors")) or s.get("civ_alert") is True:
        return
    squads = [q for q in _l(mil.get("squads")) if isinstance(q, dict) and type(q.get("id")) is int]
    if any(not isinstance(q.get("name"), str) for q in squads):
        return                                        # (a report that does not say: no name is put over another)
    book = _d(_d(_d(getattr(ctx.memory, "ext", None)).get("saga")).get("squad_names"))
    bare = [q for q in squads if not q["name"].strip() and (q.get("members") or 0) > 0 and not q.get("away")
            and not q.get("training") and int(book.get(str(q["id"])) or 0) < TRIES]
    if not bare:
        return
    q = min(bare, key=lambda q: q["id"])
    name = name_for(ctx.traits, _d(getattr(ctx.memory, "culture", None)).get("seed"), q["id"], bool(is_ranged(q)),
                    [x["name"] for x in squads], int(book.get(str(q["id"])) or 0))
    if name:
        proposals.append(Proposal("saga_squad_name", {"type": "name_squad", "squad_id": q["id"], "name": name},
                                  f"a squad of {q.get('members')} has no name yet: {name}", 8))


def record(action: dict, reply: dict, memory, now: int) -> None:
    if action.get("type") != "name_squad" or action.get("dry_run") or _d(reply).get("ok") is not False:
        return
    mine = memory.ext.get("saga")
    if not isinstance(mine, dict):
        mine = memory.ext["saga"] = {}
    if not isinstance(mine.get("squad_names"), dict):
        mine["squad_names"] = {}
    k = str(action.get("squad_id"))
    mine["squad_names"][k] = int(mine["squad_names"].get(k) or 0) + 1
    while len(mine["squad_names"]) > 40:
        del mine["squad_names"][next(iter(mine["squad_names"]))]
