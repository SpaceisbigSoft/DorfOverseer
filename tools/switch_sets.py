"""Which fort plays without which packages (0.110), so that one night with many packages still tells which did what.

    python tools/switch_sets.py --forts A B C F                       the plan, and a config.json line for each fort
    python tools/switch_sets.py --forts A B C F --write A=C:\\DF-AI B=C:\\DF-AI-B ...   puts the lines in their config.json
        [--night 2]          the same sets moved on by one fort (the fort itself no longer explains the difference)
        [--leave 1.4 2.7]    these packages stay on everywhere
        [--clear]            with --write: every package on again

Every package of brain/effects whose switch config.json can turn off is off in exactly one fort. Packages that need each
other are off together. The survival packages are spread over the forts, so no fort plays without all of them (with one
fort, or one group of them, that can't hold: they stay on). A package that is off by itself (its default) is left as it is,
and other names already in `switches_off` stay. After --write the forts need a restart of their overseer.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))

# from the plan: a package that does nothing, or something else, without the other (an effect file's NEEDS adds to it)
NEEDS = {"1.9": ["1.8"], "3.2": ["3.1"], "3.5": ["3.4"], "4.2": ["4.1"], "5.3": ["2.3"], "5.4": ["5.3"], "5.9": ["5.8"],
         "6.5": ["6.3"], "8.2": ["8.1"], "8.3": ["8.1"], "8.4": ["8.1"], "9.4": ["5.6"]}
# what keeps dwarves alive (an effect file's SURVIVAL, True or False, wins)
SURVIVAL = {"1.11", "1.12", "2.1", "2.2", "2.3", "2.4", "2.9", "5.2", "5.3", "5.5", "3.11"}
KEEP_ON = {"effect_ledger_on"}          # without it there is nothing to compare


def candidates(regs: list, leave=(), known=None) -> tuple[list, list]:
    """(packages that can be switched off for a fort, the lines about those that can't)."""
    from planner_core import PLANNER_CONFIG
    import features
    import switches_off
    features.load()
    known = known or (lambda s: PLANNER_CONFIG.get(s) if isinstance(PLANNER_CONFIG.get(s), bool)
                      else True if s in switches_off.ELSEWHERE else None)
    out, said, merged = [], [], {}
    for q in regs:
        name = f"{q['package']} {q['title']}"
        sw = [s for s in q["switches"] if s not in KEEP_ON]
        if q["base"] or not sw or q["package"] in leave or q["package"].split()[0] in leave:
            continue
        lost = [s for s in sw if known(s) is None]
        if lost:
            said.append(f"{name}: {', '.join(lost)} is no switch that config.json knows; stays on")
            continue
        if not any(known(s) for s in sw):
            said.append(f"{name}: off by itself already")
            continue
        p = merged.get(q["package"])
        if p is None:                                        # several files of one package go together
            p = merged[q["package"]] = {"package": q["package"], "names": [], "switches": [], "needs": set(NEEDS.get(q["package"].split()[0], ())), "survival": False}
            out.append(p)
        p["names"].append(q["title"])
        p["switches"] += [s for s in sw if s not in p["switches"]]
        p["needs"] |= set(q["needs"])
        p["survival"] = p["survival"] or (q["package"].split()[0] in SURVIVAL if q["survival"] is None else bool(q["survival"]))
    return out, said


def groups(packs: list) -> list[list]:
    """The packages that must be off together: those that need each other, or share a switch."""
    top = {p["package"]: p["package"] for p in packs}

    def find(k):
        while top[k] != k:
            k = top[k]
        return k
    owner: dict = {}
    for p in packs:
        needs = [o["package"] for o in packs if o is not p and o["package"].split()[0] in {n.split()[0] for n in p["needs"]}]
        for other in [*needs, *(owner.setdefault(s, p["package"]) for s in p["switches"])]:
            if other in top:
                top[find(p["package"])] = find(other)
    out: dict = {}
    for p in packs:
        out.setdefault(find(p["package"]), []).append(p)
    return list(out.values())


def share_out(packs: list, forts: list, night: int = 1) -> tuple[dict, list]:
    """({fort: [packages off]}, the lines to say)."""
    from effects import number_key
    sets, said = {f: [] for f in forts}, []
    gs = groups(packs)
    vital = [g for g in gs if any(p["survival"] for p in g)]
    if vital and (len(forts) < 2 or len(vital) < 2):
        said.append("Survival packages stay on (they would all be off in one fort): " + ", ".join(p["package"] for g in vital for p in g))
        gs = [g for g in gs if g not in vital]
        vital = []
    if len(forts) < 2:
        said.append("One fort: nothing to compare with, everything stays on.")
        return sets, said
    # the survival groups first, each to the fort that has the fewest of them; then the rest, the biggest first
    size = {f: 0 for f in forts}
    lives = {f: 0 for f in forts}
    order = sorted(gs, key=lambda g: (g not in vital, -len(g), number_key(g[0]["package"])))
    for g in order:
        f = min(forts, key=lambda f: ((lives[f] if g in vital else 0), size[f], forts.index(f)))
        sets[f] += g
        size[f] += len(g)
        lives[f] += g in vital
    move = (night - 1) % len(forts)
    sets = {f: sets[forts[(i - move) % len(forts)]] for i, f in enumerate(forts)}
    for ps in sets.values():
        ps.sort(key=lambda p: number_key(p["package"]))
    return sets, said


def line(packs: list, others=()) -> str:
    return '"switches_off": ' + json.dumps([*others, *(s for p in packs for s in p["switches"])])


def write(folder, packs: list, managed: set) -> str:
    """The fort's switches in its config.json; names that are no package's stay. The old file is kept as config.json.before-switches."""
    path = Path(folder)
    path = path / "config.json" if path.is_dir() else path
    old = path.read_text(encoding="utf-8")
    cfg = json.loads(old)
    if not isinstance(cfg, dict):
        raise ValueError("config.json holds no settings")
    had = cfg.get("switches_off") if isinstance(cfg.get("switches_off"), list) else []
    cfg["switches_off"] = [s for s in had if s not in managed] + [s for p in packs for s in p["switches"]]
    path.with_name(path.name + ".before-switches").write_text(old, encoding="utf-8")
    tmp = path.with_name(path.name + ".new")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    back = [s for s in had if s in managed and s not in cfg["switches_off"]]
    return f"{path}: {json.dumps(cfg['switches_off'])}" + (f"; on again: {', '.join(back)}" if back else "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--forts", nargs="+", required=True)
    ap.add_argument("--night", type=int, default=1)
    ap.add_argument("--leave", nargs="*", default=[])
    ap.add_argument("--write", nargs="+", metavar="FORT=FOLDER")
    ap.add_argument("--clear", action="store_true")
    a = ap.parse_args(argv)
    if len(set(a.forts)) != len(a.forts):
        ap.error("a fort is named twice")
    where = dict(x.split("=", 1) for x in a.write or [] if "=" in x)
    if a.write and (len(where) != len(a.write) or set(where) != set(a.forts)):
        ap.error("--write needs FORT=FOLDER for every fort of --forts, once each")
    import effects
    regs = effects.load()
    packs, said = candidates(regs, a.leave)
    sets, more = share_out(packs, a.forts, a.night)
    if a.clear:
        sets = {f: [] for f in a.forts}
    for f, ps in sets.items():
        print(f"{f}: without " + ("; ".join(f"{p['package']} {', '.join(p['names'])}" for p in ps) or "nothing"))
        print(f"   {line(ps)}")
    for x in [*said, *more, *(f"broken: {k}: {v}" for k, v in effects.BROKEN.items())]:
        print(f"note: {x}")
    managed = {s for q in regs for s in q["switches"]}
    bad = 0
    for f, folder in where.items():
        try:
            print("written: " + write(folder, sets[f], managed))
        except (OSError, ValueError) as e:
            bad = 1
            print(f"NOT written, {f}: {type(e).__name__}: {e}")
    return bad


if __name__ == "__main__":
    sys.exit(main())
