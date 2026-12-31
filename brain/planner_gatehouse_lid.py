"""(G3) The gatehouse at a stair under a hatch (a "lid" entrance), lost or waiting.

A, 2 Dec (0.105.149): a forgotten beast on the map and destroyer_gate asked a
drawbridge (fortify_entrance) for both surface ways in, each the top of an
up/down stair under a hatch; both were refused ("the way in at x.. y.. is a
stair updown, which walls and doors can't stand on; a hatch is built or
planned ...: it is this entrance's gate"). Two causes:

- the gatehouse built at the founding stair (x108 y149, standing at y256) was
  gone, but memory.gatehouses still held it, so gatehouse_wanted said no for
  ever ("built here once"), the peacetime rule never asked it again, and the
  embark wagon now in its way was never taken down (build_gatehouse, the only
  caller of take_down_wagon, was never sent);
- while a gatehouse waited (a refusal's two weeks, the wagon's three days),
  destroyer_gate fell through to the drawbridge, which no stair under a hatch
  can take.

Now a lost gatehouse is asked again (gatehouse_rebuild_ok, at most
GATEHOUSE_REBUILDS times, gate_retry_ticks after it was built), and a lid
entrance never gets the drawbridge: the gatehouse, or a note saying why not
yet (lid_wait_words). Not a part of planner_gates (its names are pinned)."""

from __future__ import annotations

from digest import _d

__all__ = ["GATEHOUSE_REBUILDS", "gatehouse_rebuild_ok", "gatehouse_builds", "lid_wait_words"]

GATEHOUSE_REBUILDS = 2          # a gatehouse lost is built again this many times at one entrance
WAGON_WORDS = "the embark wagon"


def flush_roof_wanted(traits: dict, cfg: dict) -> bool:
    return cfg.get("flush_roof_on", True) and (
        (traits.get("surface") or 0) <= -20 or (traits.get("outsiders") or 0) <= -20 or (traits.get("caution") or 0) >= 40
    )


def _near(spot: str, x, y, z) -> bool:
    try:
        sx, sy, sz = (int(v) for v in str(spot).split(","))
    except ValueError:
        return False
    return sz == z and abs(sx - (x or 0)) <= 3 and abs(sy - (y or 0)) <= 3


def gatehouse_rebuild_ok(rec, e: dict, now: int, cfg: dict) -> bool:
    """A gatehouse the AI built at this entrance before (rec: its
    memory.gatehouses record) that the scan no longer sees (gatehouse
    "possible" or "wagon": no AI gatehouse bridge by the hatch; broken while
    lowered, its job cancelled, taken down): may it be asked again now? Once
    gate_retry_ticks have passed since it was built, while it was built at
    most GATEHOUSE_REBUILDS times."""
    if not isinstance(e, dict) or e.get("gatehouse") not in ("possible", "wagon"):
        return False
    r = rec if isinstance(rec, dict) else {}
    builds = r.get("builds")
    builds = builds if isinstance(builds, int) and builds > 0 else 1
    if builds > GATEHOUSE_REBUILDS:
        return False
    t = r.get("tick")
    if isinstance(t, int) and isinstance(now, int) and 0 <= now - t < int(cfg.get("gate_retry_ticks", 14 * 1200)):
        return False
    return True


def gatehouse_builds(gatehouses: dict, spot: str) -> int:
    """How many times a gatehouse was built at this spot (or within 3 tiles,
    same level) before; the near records are dropped from gatehouses (the new
    one stands in for them)."""
    if not isinstance(gatehouses, dict):
        return 0
    try:
        x, y, z = (int(v) for v in str(spot).split(","))
    except ValueError:
        return 0
    n = 0
    for sp in [k for k in gatehouses if _near(k, x, y, z)]:
        r = _d(gatehouses.get(sp))
        b = r.get("builds")
        n = max(n, b if isinstance(b, int) and b > 0 else 1)
        if sp != spot:
            gatehouses.pop(sp, None)
    return n


def lid_wait_words(e: dict, memory, cfg: dict, now: int) -> str:
    """Why a stair under a hatch gets no gate a destroyer can't break this
    cycle, for the notes (destroyer_gate asks no drawbridge there: none can
    stand on a stair)."""
    where = f"the stair under a hatch at x{e.get('x')} y{e.get('y')}"
    spot = f"{e.get('x')},{e.get('y')},{e.get('z')}"
    fails = _d(getattr(memory, "gate_failures", None))
    why = str(fails.get("gatehouse:" + spot) or "")
    gh = e.get("gatehouse")
    built = [sp for sp in _d(getattr(memory, "gatehouses", None)) if _near(sp, e.get("x"), e.get("y"), e.get("z"))]
    rec = _d(_d(getattr(memory, "gatehouses", None)).get(built[0])) if built else {}
    if gh == "wagon" and why.startswith(WAGON_WORDS):
        what = "the embark wagon where its gatehouse goes is being taken down: the gatehouse follows once it is gone"
    elif gh in ("possible", "wagon") and why:
        what = f"its gatehouse was refused ({why[:100]}): asked again after the wait"
    elif gh in ("possible", "wagon") and built and not gatehouse_rebuild_ok(rec, e, now, cfg):
        n = rec.get("builds") if isinstance(rec.get("builds"), int) else 1
        what = (f"its gatehouse was built {n} times and is gone again: not built a further time"
                if n > GATEHOUSE_REBUILDS else
                "its gatehouse, built lately, is not seen by the scan: looked at again after the wait")
    elif gh in ("possible", "wagon"):
        what = "its gatehouse is asked another cycle"
    else:
        what = "no gatehouse fits round its hatch" + (f" ({str(e.get('gatehouse_why'))[:100]})"
                                                        if e.get("gatehouse_why") else "")
    return (f"{where}: {what}; a drawbridge can't stand on a stair, so none is asked there "
            "(the shelter keeps away from it)")
