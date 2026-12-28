"""The six fort types side by side, played without a game (0.115): what each builds, whom it arms, how it lives, and what breaks.

    python tools/type_years.py [--years 1 3 6] [--types "War-hold" ...] [--jobs 2] [--json out.json]
    python tools/type_years.py --seasons         the first year season by season: what stands, and how far apart the types are
    python tools/type_years.py --look            a few looks at three reports instead of whole years (seconds, not minutes)

Every fort ever played was a War-hold, or (the first year of 25 Dec 2026) had no type at all. So the same reports are given each
type's sliders and rules (tools/preset_replay.py) and played on:
  1  fort E's first report, seven dwarves, 350 days                                   (tools/first_years.py)
  3  the real first year's end: 18 dwarves, no type yet, played on for two years      (tools/loop_sim.py)
  6  the fourth game's fort, 88 adults, a War-hold until then, one year on            (tools/loop_sim.py)
`apart`: 0 the same, 1 nothing in common, for each of BUILDS, ARMS and LIVES.
What it can't show: walking, refusals, fights, moods, whether anything asked for really comes."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.append(str(HERE))
sys.path.append(str(HERE.parent / "brain"))
import loop_sim  # noqa: E402
import preset_replay as PR  # noqa: E402

FIX = HERE.parent / "tests" / "fixtures"
FIRST, FOUND, GROWN = FIX / "f106/states/e-y250-spring.json.gz", FIX / "f115/found-y251-spring.json.gz", FIX / "f114/states/game4-y257-autumn.json.gz"
YEARS = {1: (FIRST, "first_years.py", 350), 3: (FOUND, "loop_sim.py", 672), 6: (GROWN, "loop_sim.py", 336)}
LOOKS = (FOUND, FIX / "f110/states/g-y257-autumn.json.gz", GROWN)
AGAIN = {"hall_crew", "stores_fields", "place_keep"}      # asked again by design: a crew for a week, the season's fields, a building's next stage
PARTS = ("builds", "arms", "lives")
# what a player sees of an action: (its type, a word in it or "") -> (the part of the fort it belongs to, in words)
SEEN = (("start_project", "temple", "builds", "a temple"), ("start_project", "library", "builds", "a library"), ("start_project", "garden", "builds", "a statue garden"),
        ("start_project", "jail", "builds", "a jail"), ("start_project", "archery", "builds", "a shooting range"), ("start_project", "barracks", "builds", "barracks"),
        ("start_project", "memorial", "builds", "a memorial hall"), ("start_project", "tombs", "builds", "tombs ahead"), ("start_project", "suites", "builds", "noble suites"),
        ("place_hall", "market_hall", "builds", "a market hall above ground"), ("place_hall", "", "builds", "a hall above ground"), ("place_keep", "", "builds", "a keep above ground"),
        ("place_garden_court", "", "builds", "a garden court above ground"), ("deep_depot", "", "builds", "a depot under the ground"), ("landmark_step", "", "builds", "a landmark"),
        ("mine_ore", "ADAMANTINE", "builds", "deep veins"), ("mine_ore", "", "builds", "ore veins"), ("explore_dig", "", "builds", "search tunnels"),
        ("work_order", "stone_statue", "builds", "statues"),
        ("work_order", "metal_battle_axe", "arms", "axes"), ("work_order", "metal_mace", "arms", "maces"), ("work_order", "metal_bolts", "arms", "metal bolts"),
        ("work_order", "metal_mail_shirt", "arms", "mail"), ("train_war", "", "arms", "war animals"), ("train_hunt", "", "arms", "hunting animals"),
        ("squad_orders", "kill", "arms", "squads sent out to fight"), ("shelter_squads", "", "arms", "squads that hold the shelter's door"), ("send_mission", "", "arms", "missions"),
        ("training_squad", "", "arms", "volunteers who only train"), ("place_traps", "cage", "arms", "cage traps"),
        ("place_traps", "stonefall", "arms", "stone-fall traps"), ("place_traps", "weapon", "arms", "weapon traps"), ("place_traps", "", "arms", "traps"),
        ("work_order", "lavish", "lives", "lavish meals"), ("set_farm_crops", "", "lives", "crops chosen by hand"), ("herd_breeders", "", "lives", "herds bred"),
        ("make_pasture", "", "lives", "more pastures"), ("location_access", '"door":"everybody"', "lives", "doors open to everybody"), ("location_access", '"door":"citizens"', "lives", "doors for citizens only"),
        ("work_order", "milk", "lives", "milk and cheese"), ("work_order", "shear", "lives", "wool"), ("answer_petition", "", "lives", "guests taken in"),
        ("call_trader", "", "lives", "the trader called"), ("work_order", "crafts", "lives", "crafts to sell"), ("study_term", "", "lives", "study terms"),
        ("recreation", "", "lives", "time with friends"), ("mansions_parts", "", "lives", "fine rooms"))


def seen(asked) -> dict:
    """{part: {words}} of [(type, text)]: the first line of SEEN that fits, so each thing counts once."""
    out = {p: set() for p in PARTS}
    for kind, text in asked:
        text = text.replace(": ", ":")
        if kind == "place_garden_court" and ('"reserve":true' in text or text.endswith("/reserve")):
            continue                         # (0.119: the ground is kept, nothing stands)
        for t, word, part, words in SEEN:
            if t == kind and word in text:
                out[part].add(words)
                break
    return out


def nature(name: str, adults: int = 80) -> dict:
    """What the sliders alone settle: the halls' shape and finish, the bedrooms; the army; workers and leisure."""
    import fort_types
    from design_rules import PRESET_BASE, PRESET_SLIDERS
    from planner_building_rooms import room_size
    t, b, row = PRESET_SLIDERS[name], PRESET_BASE[name], fort_types.row(name, adults)
    rules = PR.presets()[name]["rules"]
    return {"builds": {f"{b['hall']} halls", f"ways: {b['arms']}", f"motif: {b['motif']}", f"stone: {b['materials']['palette']}", f"bedrooms {room_size(t)} wide",
                       f"walls smoothed {b['finish']['smooth']}"},
            "arms": {"soldiers": row["soldiers"] / adults, "attacks": rules.get("attack_policy", "ordinary")},
            "lives": {"leisure": row["leisure"] / adults, "at work": row["workers"] / adults,
                      "strangers": "open" if rules.get("taverns") == "open" or rules.get("accept_visitors") is True else "shut" if rules.get("accept_visitors") is False else "ordinary"}}


def _sets(a: set, b: set) -> float:
    return 1 - len(a & b) / len(a | b) if a | b else 0.0


def apart(x: dict, y: dict) -> dict:
    """How far two forts {"nature", "seen"} are, for each part 0 to 1: half by their nature, half by what they were seen to do."""
    nx, ny, sx, sy = x["nature"], y["nature"], x["seen"], y["seen"]
    army = min(1.0, abs(nx["arms"]["soldiers"] - ny["arms"]["soldiers"]) / 0.15)          # (15 in 100 adults more: another fort)
    work = min(1.0, max(abs(nx["lives"][k] - ny["lives"][k]) for k in ("leisure", "at work")) / 0.15)
    door = nx["lives"]["strangers"] != ny["lives"]["strangers"]
    return {"builds": round((_sets(nx["builds"], ny["builds"]) + _sets(sx["builds"], sy["builds"])) / 2, 2),
            "arms": round((max(army, 0.5 * (nx["arms"]["attacks"] != ny["arms"]["attacks"])) + _sets(sx["arms"], sy["arms"])) / 2, 2),
            "lives": round((max(work, 0.7 * door) + _sets(sx["lives"], sy["lives"])) / 2, 2)}


def look(states=LOOKS, cast=None, cycles: int = 5) -> dict:
    """{type: {"nature", "seen"}} from a few looks at each report."""
    cast = list(cast or PR.presets())
    rows = PR.run(list(states), cast, cycles, 1)
    bad = sorted({f"{n}: {f}" for r in rows.values() for n in cast for f in r[n]["failed"]})
    if bad:
        raise RuntimeError("; ".join(bad[:5]))
    return {n: {"nature": nature(n), "seen": seen([(json.loads(t)["type"], t) for r in rows.values() for t in r[n]["asked"]])} for n in cast}


def play(year: int, cast: list, jobs: int = 2, tree=HERE.parent, off=()) -> dict:
    """{type: what the play wrote}, a process a type. `off`: switches out (a first year's play only)."""
    from replay_states import read_state
    state, tool, days = YEARS[year]
    env = {k: v for k, v in os.environ.items() if not k.startswith("DFAI_") and k not in ("APPDATA", "PYTHONPATH")}
    env.update(PYTHONHASHSEED="0", PYTHONUTF8="1", DFAI_STRATEGIST_SHADOW="0", DFAI_PLAY_OFF=",".join(off))
    got, going, presets = {}, [], PR.presets()
    with tempfile.TemporaryDirectory(prefix="dfai-types-") as tmp:
        def reap():
            name, work, proc = going.pop(0)
            if proc.wait() or not (work / "out.json").is_file():
                raise RuntimeError(f"{name}: the play did not finish\n" + (work / "log.txt").read_text(encoding="utf-8", errors="replace")[-2000:])
            got[name] = json.loads((work / "out.json").read_text(encoding="utf-8"))
        try:
            for i, name in enumerate(cast):
                work = Path(tmp) / str(i)
                work.mkdir()
                s = PR.dressed(read_state(state), presets[name])
                s["settings"]["preset"] = name
                (work / "state.json").write_text(json.dumps(s), encoding="utf-8")
                more = [str(work / "out.json"), ""] if tool == "first_years.py" else ["", str(work / "out.json")]
                if len(going) >= max(1, jobs):
                    reap()
                with open(work / "log.txt", "w", encoding="utf-8") as log:
                    going.append((name, work, subprocess.Popen([sys.executable, str(HERE / tool), "--play", str(Path(tree).resolve()), str(work / "state.json"), str(days), *more],
                                                               cwd=work, env={**env, "DFAI_LOG_DIR": str(work)}, stdout=log, stderr=subprocess.STDOUT)))
            while going:
                reap()
        finally:
            for *_, proc in going:
                proc.kill()
    return got


def facts(out: dict) -> dict:
    """One play in short: levels, people, stores, what broke."""
    e, first = out["end"], "rows" in out
    d, m, st = e["dwarves"], e.get("military") or {}, e["stocks"]
    n = max(1, d.get("adults") or 0)
    if first:
        asked = [(k.split("/")[1], k) for k, q in out["rows"].items() if q["went"] is not None]
        low = min((r[2] or 0) / max(1, r[1]) for r in out["stores"] if r[0] > 60)
        eat = min(r[3] / max(1, r[1]) for r in out["stores"] if r[0] > 60)
    else:
        asked = [tuple(k.split("|", 2)[1:]) for k in out["acts"]]
        low, eat = (min(r[i] / max(1, r[1]) for r in out["stores"]) for i in (3, 4))
    men = m.get("soldiers") or 0
    squads = [q.get("members") or 0 for q in m.get("squads") or [] if not q.get("training")]
    men = sum(squads) if first else men
    broke = [f"crash: {x[1]}" for x in out["crashes"][:3]]
    broke += [f"thirst: {low:.1f} drink a head"] if low < 1 else []
    broke += [f"hunger: {eat:.1f} food a head"] if eat < 1 else []
    broke += [f"{men} soldiers for {n} adults: no guard of 3"] if men < 3 and n >= 15 else [f"{men} soldiers for {n} adults: no guard of 2"] if men < 2 and n >= 10 else []
    if not first:
        broke += [f"asked {q['n']} times, nothing changed: {q['rule']}/{q['type']}" for q in loop_sim.idle_asks(out["acts"]) if q["modelled"] and q["dead"] > 26 and q["type"] not in AGAIN][:5]
    built = out.get("levels") or out.get("built") or []
    return {"levels": dict(Counter(x[1] for x in built)), "order": [(x[0], x[1]) for x in built], "adults": n, "soldiers": men, "squads": squads,
            "drink": round((st.get("drink") or 0) / n, 1), "least drink": round(low, 1), "least food": round(eat, 1), "broke": broke, "seen": seen(asked)}


SEASONS = {"spring": 83, "summer": 167, "autumn": 251, "winter": 335}
OF_ALL = {"bedrooms", "dining", "workshops", "storage"}         # a level of these kinds says nothing by itself: its benches and its rooms do
BENCH = {"Craftsdwarfs": "craftsdwarf's", "Masons": "mason's", "Jewelers": "jeweller's", "Farmers": "farmer's", "Loom": "loom", "Smelter": "smelter", "Still": "still"}


def season(out: dict, day: int) -> dict:
    """A first year's play at the end of a day: {"stands", "does"}: words a player could check; "counts"; "live": the day each need was met."""
    now = max((q for q in out["days"] if q["day"] <= day), key=lambda q: q["day"])
    levels, benches = [x for x in out["levels"] if x[0] <= day], Counter()
    stands = {x[1] for x in levels} - OF_ALL
    for x in levels:
        benches.update(x[2])
        if x[1] == "storage":
            stands |= {"stores"} | ({"stores with rooms to spare"} if x[5] > 6 else set())
        if x[1] == "dining":
            stands.add(f"{x[4]} hall")
    stands |= {"a " + BENCH.get(k, k) for k in benches} | {"a second " + BENCH.get(k, k) for k, n in benches.items() if n > 1}
    stands |= {"big fields"} if now["fields"] >= 60 else set()
    asked = [(k.split("/")[1], k) for k, q in out["rows"].items() if q["went"] is not None and q["went"] <= day]
    words = seen(asked)
    does = words["arms"] | words["lives"] | (words["builds"] & {"a depot under the ground", "ore veins", "search tunnels"})
    does |= {w for w, least in (("goods to sell", 1), ("many goods to sell", 60)) if now["goods"] >= least}
    return {"stands": stands, "does": does, "counts": now}


def lives_by(out: dict) -> dict:
    """The day each thing a fort needs to live was there (999: never), and the least drink and food a head after two months."""
    def level(kind, shop=None):
        return next((x[0] for x in out["levels"] if x[1] == kind and (shop is None or shop in x[2])), 999)

    def day(test):
        return next((q["day"] for q in out["days"] if test(q)), 999)

    def order(*words):
        return min([q["went"] for k, q in out["rows"].items() if q["went"] is not None and any(w in k for w in words)] or [999])
    late = [r for r in out["stores"] if r[0] > 60]
    bed = max([q["day"] for q in out["days"] if q["beds"] < q["people"]] or [0]) + 2
    return {"still and kitchen": level("workshops", "Still"), "farms": order("farm_plots"), "brewing": order("brew_drink"), "meals": order("prepare_"),
            "a bed for each": bed, "hall": level("dining"), "gate and traps": order("place_traps"), "first guard": day(lambda q: q["soldiers"] >= 1),
            "guard of 3": day(lambda q: q["soldiers"] >= 3), "hospital": level("hospital"),
            "least drink": round(min(r[2] / r[1] for r in late), 1), "least food": round(min(r[3] / r[1] for r in late), 1)}


def differ(a: dict, b: dict) -> set:
    """What one of two forts has or does, that season's end, and the other not; another hall or other traps count once."""
    return {next((g for g in (" hall", " traps") if w.endswith(g)), w) for w in (a["stands"] ^ b["stands"]) | (a["does"] ^ b["does"])}


def seasons(plays: dict) -> str:
    """The first year of each type, season by season, in words."""
    rows, out = {n: {k: season(o, d) for k, d in SEASONS.items()} for n, o in plays.items()}, []
    for k in SEASONS:
        common = {p: set.intersection(*(r[k][p] for r in rows.values())) for p in ("stands", "does")}
        out += ["", f"## End of {k}", f"All: {', '.join(sorted(common['stands'])) or '-'}; {', '.join(sorted(common['does'])) or '-'}", "",
                "| type | besides, stands | besides, does | soldiers | beds | benches | traps | goods | war animals |", "|---|---|---|---|---|---|---|---|---|"]
        for n, r in rows.items():
            c = r[k]["counts"]
            out.append(f"| {n} | {', '.join(sorted(r[k]['stands'] - common['stands'])) or '-'} | {', '.join(sorted(r[k]['does'] - common['does'])) or '-'} | "
                       f"{c['soldiers']} | {c['beds']} | {c['shops']} | {c['traps']} | {c['goods']} | {c['war animals']} |")
        near = sorted((len(differ(rows[a][k], rows[b][k])), a, b) for a, b in combinations(rows, 2))
        out.append(f"\nLeast apart: " + "; ".join(f"{a} / {b}: {n}" for n, a, b in near[:3]))
    lives = {n: lives_by(o) for n, o in plays.items()}
    out += ["", "## What a fort needs to live: the day it is there", "", "| | " + " | ".join(lives) + " |", "|---" * (len(lives) + 1) + "|"]
    out += [f"| {k} | " + " | ".join(str(v[k]) for v in lives.values()) + " |" for k in next(iter(lives.values()))]
    return "\n".join(out)


def table(types: dict) -> str:
    out = ["| | builds | arms | lives |", "|---|---|---|---|"]
    for a, b in sorted(combinations(types, 2), key=lambda p: sum(apart(types[p[0]], types[p[1]]).values())):
        q = apart(types[a], types[b])
        out.append(f"| {a} / {b} | " + " | ".join(f"{q[p]:.2f}" for p in PARTS) + " |")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--years", nargs="+", type=int, choices=list(YEARS), default=list(YEARS))
    ap.add_argument("--types", nargs="+")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--look", action="store_true")
    ap.add_argument("--seasons", action="store_true")
    ap.add_argument("--tree", type=Path, default=HERE.parent, help="another checkout, whose brain/ plays")
    ap.add_argument("--json", type=Path)
    a = ap.parse_args(argv)
    cast = a.types or list(PR.presets())
    if a.look:
        got = look(cast=cast)
        for n, q in got.items():
            print(f"{n}: " + "; ".join(f"{p}: {', '.join(sorted(q['seen'][p])) or '-'}" for p in PARTS))
        print(table(got))
        return 0
    if a.seasons:
        print(seasons(play(1, cast, a.jobs, a.tree)))
        return 0
    bad, all_ = 0, {}
    for y in a.years:
        got = {n: facts(x) for n, x in play(y, cast, a.jobs).items()}
        all_[y] = got
        print(f"\n## Year {y}")
        for n, f in got.items():
            bad += bool(f["broke"])
            print(f"{n}: {f['adults']} adults, {f['soldiers']} soldiers in squads of {f['squads']}; drink {f['drink']} a head (least {f['least drink']}, least food {f['least food']})\n"
                  f"   levels: {', '.join(f'{k} {v}' for k, v in f['levels'].items())}\n"
                  + "".join(f"   {p}: {', '.join(sorted(f['seen'][p])) or '-'}\n" for p in PARTS) + "".join(f"   BROKE {x}\n" for x in f["broke"]), end="")
        print(table({n: {"nature": nature(n), "seen": f["seen"]} for n, f in got.items()}))
    if a.json:
        a.json.write_text(json.dumps(all_, default=sorted, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
