"""preset_upgrade (0.109.1): a built-in preset's changed slider, brought once to the forts
that were given the preset before. `--preset` is applied at a fort's first start only
(overseer.preset_due), so a War-hold's save kept Militarism 150 when the preset fell to
124 (the owner, 24 Dec). The bridge does it (lua/ai-overseer-settings.lua upgrade_preset):
only a fort whose recorded preset is War-hold, only a slider standing at exactly 150, and
marked in the save, so a slider the player moves, before or after, stays his."""

from __future__ import annotations

from digest import _d

__all__ = ["run"]

ASKED: set = set()          # fort keys asked in this process
MOVED: set = set()          # ...and those it moved (an older save loaded in one process: asked again)
NAME, OLD = "War-hold", 150


def run(bridge, state: dict, key: str, autopilot: bool, say, journal) -> None:
    st = _d(state.get("settings"))
    if st.get("preset") != NAME:
        return
    if key in ASKED and not (key in MOVED and _d(st.get("traits")).get("militarism") == OLD):
        return
    try:
        r = bridge.act({"type": "apply_preset", "name": NAME, "upgrade": True, "dry_run": not autopilot})
    except Exception as e:  # noqa: BLE001  (asked again next cycle; never stops the fort)
        say(f"Preset: couldn't look at {NAME}'s new Militarism ({e}); trying again next cycle.")
        return
    u = _d(_d(r).get("upgrade"))
    if not _d(r).get("ok"):
        ASKED.add(key)                 # (once a process: the next start asks again)
        say(f"Preset: {NAME}'s new Militarism not looked at: {_d(r).get('error')}")
        return
    ASKED.add(key)
    MOVED.discard(key)
    if not u.get("done"):
        return
    words = f"{NAME}'s Militarism {u.get('was')} -> {u.get('now')} (about 52 soldiers in 100 citizens, more workers)"
    if not autopilot:
        say(f"Preset: {words}: would be set on this fort (dry run: nothing changed).")
        return
    MOVED.add(key)
    say(f"Preset: {words}: set on this fort once; no other slider is touched, and a later change in the window stays.")
    journal({"kind": "preset_upgrade", "fort": key, "preset": NAME, "slider": "militarism",
             "was": u.get("was"), "now": u.get("now")})
    if isinstance(_d(r).get("settings"), dict):
        state["settings"] = r["settings"]             # this cycle plans with it
