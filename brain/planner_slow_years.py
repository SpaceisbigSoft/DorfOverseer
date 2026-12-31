"""Keep a short FPS window for admission of new showpieces."""

from digest import _d
from planner_core_base import TICKS_PER_DAY, stamp_tick
import game_speed

CONFIG = {"slow_years_on": True}
WINDOW = 5                       # a guess for the most running reports to keep
NEEDED = 3                       # a guess for how many must agree on a change
MIN_HOLD = 2 * TICKS_PER_DAY     # a guess for the shortest band or run of samples
MAX_GAP = 7 * TICKS_PER_DAY      # a guess for when earlier samples are too old
FLOORS = (20, 28)                # the existing low FPS bands in overseer.py
SHARES = (0.35, 0.45)


def holding(memory, cfg):
    return (cfg.get("slow_years_on", CONFIG["slow_years_on"])
            and _d(_d(getattr(memory, "ext", None)).get("slow_years")).get("holding") is True)


def observe(s, memory, cfg):
    from features.f_fps import running_sample

    tick = stamp_tick(s.get("date"))
    if tick is None:
        return []
    book = memory.ext["slow_years"]
    if tick < book.get("last", tick):
        book.clear()
    sample = running_sample(s)
    if sample is None or tick == book.get("last"):
        return []
    fps, seen_cap = sample
    setting = cfg.get(game_speed.CONFIG_KEY, game_speed.LAST.get("requested_cap"))
    cap = seen_cap if seen_cap is not None else book.get("cap")
    before = book.get("last", tick)
    if setting != book.get("setting") or cap != book.get("cap") or tick - before > MAX_GAP:
        book.pop("samples", None)
        book.pop("peak", None)
    samples = book.setdefault("samples", [])
    samples.append([tick, fps])
    del samples[:-WINDOW]
    peak = max(fps, book.get("peak", fps))
    book.update(last=tick, cap=cap, setting=setting, peak=peak)
    recent = samples[-NEEDED:]
    if len(recent) < NEEDED or tick - recent[0][0] < MIN_HOLD or tick - book.get("changed", 0) < MIN_HOLD:
        return []
    pop = _d(s.get("dwarves")).get("total")
    enter, exit_ = game_speed.slow_levels(min(100, peak), FLOORS, SHARES,
                                         sample=(cap, pop if type(pop) is int else None), cfg=cfg)
    slow = book.get("holding") is True
    if slow and all(value >= exit_ for _, value in recent):
        why = "game speed recovered across several reports. New showpieces may start again"
    elif not slow and all(value <= enter for _, value in recent):
        why = "game speed stayed low across several reports. New showpieces wait"
    else:
        return []
    book.update(holding=not slow, changed=tick, why=why)
    return [why]


def journal(s, memory):
    book = memory.ext["slow_years"]
    changed = book.get("changed")
    if changed is None or changed == book.get("logged"):
        return []
    book["logged"] = changed
    return [{"holding": book["holding"], "tick": changed, "why": book["why"]}]
