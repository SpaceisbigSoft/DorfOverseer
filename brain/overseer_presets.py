"""The overseer's presets and rules asked for from outside: --preset NAME applied
once per fort, the fort's run, the switch to the Guided design, logs/rules-request.json.
Split from overseer.py (0.113); overseer re-exports every name. What it uses from
overseer, its own functions too, is looked up there at call time (_ov: a test's patch holds).
"""

from __future__ import annotations

import json
from bridge import Bridge, BridgeError  # noqa: F401  (Bridge: the annotations)
from datetime import datetime
from dfhack import DFHackError
from digest import _d

__all__ = ["preset_due", "world_of", "fort_run", "note_preset", "RULES_REQUEST", "rules_request", "design_due",
           "design_switch", "apply_preset"]

_ov = None     # the overseer module: set by overseer.py as it imports this part (its own
               # module object, also when it runs as the main script)


def preset_due(key: str, name: str, fort_preset, world: str | None = None) -> str | None:
    """(0.105.4) Why --preset NAME should be applied to this fort now, or None.
    Applied when this fort never had NAME from --preset (logs/keeper-preset.json),
    or when the fort's site data shows no preset at all (an older save, from
    before it was applied). Never over the player's own later choice: once
    applied, a revive or a restart leaves the window's changes alone."""
    # (0.105.33) by the site, as fort_run: the same fort read from another
    # folder ("autosave 2#7" after a revive, "region1#7" before) had no record
    # of its own, and the preset went on again over the player's later choice
    recs = [r for k, r in _ov.load_json(_ov.PRESET_FILE, {}).items() if _ov._same_fort(k, r, key, world)]
    if not any(r.get("name") == name for r in recs):
        return "first time for this fort" if fort_preset != name else None
    if not fort_preset:
        return "the save shows no preset"
    return None


def world_of(state: dict) -> str | None:
    """(r9) The report's world name (fort.world), or None when it can't say."""
    w = _d(_d(state).get("fort")).get("world")
    return w.strip() if isinstance(w, str) and w.strip() else None


def _same_fort(k: str, rec, key: str, world: str | None = None) -> bool:
    """(r9) Whether logs/keeper-preset.json's entry k (rec) is fort `key`'s:
    the same site, and the same world when both the entry (note_preset
    writes it now) and the caller (the report's world) name one. The site
    alone matched another world's fort with the same site id (a new world
    played in the same folder): its preset read as applied, its run and its
    Design switch taken over. An older entry (no "world"; its key may be a
    save folder's, "region1#7"), or a report without a world name, matches
    by site as before. The world comes from the report, never from the key:
    a key's head is a save folder's name when the report had no world."""
    if not isinstance(rec, dict) or _ov._site(k) != _ov._site(key):
        return False
    w = rec.get("world")
    return world is None or not isinstance(w, str) or w == world


def fort_run(key: str, world: str | None = None) -> str | None:
    """(0.105.26) This fort's run: the "run" stamp of its site's entries in
    logs/keeper-preset.json (the newest), or None (no preset, or an entry from
    before runs were marked). Clearing the site's entries (the fresh-restart
    checklist) starts a new run when the preset is applied again."""
    runs = [r["run"] for k, r in _ov.load_json(_ov.PRESET_FILE, {}).items()
            if _ov._same_fort(k, r, key, world) and isinstance(r.get("run"), str)]
    return max(runs) if runs else None


def note_preset(key: str, name: str, design: str | None = None, world: str | None = None) -> None:
    done = _ov.load_json(_ov.PRESET_FILE, {})
    now = datetime.now().isoformat(timespec="seconds")
    # (0.105.26) the run stamp is set once, when the site has no entry at all
    # (a new fort, or one cleared for a fresh start); a restart, a revive or an
    # autosave's key keeps the site's stamp; an older entry without one stays so
    same = [r for k, r in done.items() if _ov._same_fort(k, r, key, world)]
    runs = [r["run"] for r in same if isinstance(r.get("run"), str)]
    run = max(runs) if runs else (None if same else now)
    # (0.105.47, D1) the Design switch the keeper made for this site (design_due) is kept
    design = design or next((r["design"] for r in same if isinstance(r.get("design"), str)), None)
    # (r9) the world kept on the entry, when the report named it: _same_fort tells
    # another world's fort with the same site id apart
    done[key] = {"name": name, "at": now, **({"world": world} if world else {}), **({"run": run} if run else {}),
                 **({"design": design} if design else {})}
    try:
        from dfhack import write_atomic
        _ov.PRESET_FILE.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(_ov.PRESET_FILE, json.dumps(done, indent=1), sure=True)
    except OSError:
        pass


def _onoff(v) -> str:
    """(0.105.36, D7) a Rules value in words: on/off for a switch, the word itself for a three-state one."""
    return ("on" if v else "off") if isinstance(v, bool) or v is None else str(v)


RULES_REQUEST = "rules-request.json"     # (0.105.20) in the logs folder: {"rules": {"open_caverns": true}}


def rules_request(bridge: Bridge, autopilot: bool) -> None:
    """(0.105.20) Rules-tab switches asked for from outside the game (the
    player through Claude: C and F's cavern wells, 3 Nov): logs/
    rules-request.json {"rules": {name: true|false}} is applied to the fort
    this folder runs through the bridge's set_rules, then renamed
    rules-request.done.json with the answer, so it is applied once. A dry
    run only says what it would change."""
    path = _ov.LOG_DIR / _ov.RULES_REQUEST
    if not path.exists():
        return
    try:
        req = json.loads(path.read_text(encoding="utf-8"))
        rules = req.get("rules") if isinstance(req, dict) else None
        if not isinstance(rules, dict) or not rules:
            raise ValueError("no rules")
    except (OSError, ValueError) as e:
        # (0.105.35) set aside, not left in the way: the next request is read afresh
        # (a dry run moves nothing)
        bad = path.with_name(_ov.RULES_REQUEST.replace(".json", ".bad.json"))
        said = "left where it is (a dry run)"
        if autopilot:
            try:
                path.replace(bad)
                said = f"set aside as {bad.name}"
            except OSError:
                said = "left where it is"
        _ov.say(f"Rules: {_ov.RULES_REQUEST} couldn't be read ({e}); nothing applied, {said}.")
        return
    try:
        r = bridge.act({"type": "set_rules", "rules": rules, "dry_run": not autopilot})
    except (BridgeError, DFHackError) as e:
        _ov.say(f"Rules: couldn't set {', '.join(sorted(rules))} ({e}); trying again next cycle.")
        return
    if not autopilot:
        _ov.say(f"Rules: would set {rules} (dry run: nothing changed).")
        return
    from bridge_safety import on
    if not r.get("ok") and r.get("halted") and on("safety_rules_keep_on"):
        if _ov.RULES_REQUEST not in _ov.WARNED:      # (0.106) kept, not used up
            _ov.WARNED.add(_ov.RULES_REQUEST)
            _ov.say(f"Rules: {_ov.RULES_REQUEST} waits: the AI is halted in the game; tried again each cycle.")
        return
    _ov.WARNED.discard(_ov.RULES_REQUEST)
    if r.get("ok"):
        ch = _d(r.get("changed"))
        words = ", ".join(f"{k} {_ov._onoff(_d(v).get('new'))}" for k, v in sorted(ch.items())) or "nothing to change"
        _ov.say(f"Rules: set from {_ov.RULES_REQUEST}: {words}.")
    else:
        _ov.say(f"Rules: {_ov.RULES_REQUEST} not applied: {r.get('error')}")
    try:
        done = _ov.LOG_DIR / "rules-request.done.json"
        done.write_text(json.dumps({"request": req, "answer": r}, indent=1), encoding="utf-8")
        path.unlink()
    except OSError as e:
        _ov.say(f"Rules: applied, but {_ov.RULES_REQUEST} couldn't be moved aside ({e}).")


def design_due(key: str, settings: dict, world: str | None = None) -> bool:
    """(0.105.47, D1) Whether the keeper's --preset should take this fort to
    Guided now: its settings read Scripts (every fort founded before the
    Design track does) and the keeper never switched this site before
    (logs/keeper-preset.json's "design"). Once switched, the window's later
    choice stays, Scripts included; a site cleared for a fresh start is
    switched again (the bridge's apply_preset does it then)."""
    if _d(settings).get("design") != "scripts":
        return False
    recs = [r for k, r in _ov.load_json(_ov.PRESET_FILE, {}).items() if _ov._same_fort(k, r, key, world)]
    return not any(isinstance(r.get("design"), str) for r in recs)


def design_switch(bridge: Bridge, state: dict, key: str, name: str, autopilot: bool) -> None:
    """(0.105.47, D1) A fort the preset was applied to before the Design track
    (the six test forts) is switched to Guided once, through set_rules (the
    Rules' `design` choice). Only its new levels change: what stands is never
    rebuilt (planner_design, planner_guided). A dry run changes nothing."""
    st = _d(state.get("settings"))
    if not _ov.design_due(key, st, _ov.world_of(state)):
        return
    try:
        r = bridge.act({"type": "set_rules", "rules": {"design": "guided"}, "dry_run": not autopilot})
    except (BridgeError, DFHackError) as e:
        _ov.say(f"Design: couldn't switch this fort to Guided ({e}); tried again at the next start.")
        return
    if not autopilot:
        _ov.say("Design: this fort would go from Scripts to Guided (dry run: nothing changed).")
        return
    if not r.get("ok"):
        _ov.say(f"Design: not switched to Guided: {r.get('error')}")
        return
    _ov.note_preset(key, name, "guided", _ov.world_of(state))
    _ov.say("Design: this fort goes from Scripts to Guided (the keeper's --preset): its new levels follow a design "
        "language; what stands is left as it is.")
    _ov.journal({"kind": "design_switch", "fort": key, "from": "scripts", "to": "guided", "preset": name})
    if isinstance(state.get("settings"), dict):
        state["settings"]["design"] = "guided"        # this cycle plans with it


def apply_preset(bridge: Bridge, state: dict, key: str, autopilot: bool) -> None:
    """(0.105.4) --preset NAME: before this fort's first cycle, the preset
    applied to its settings (the bridge's apply_preset, as the window's Load
    preset), when preset_due says so. The cycle then plans with it."""
    name = _ov.PRESET
    from bridge_safety import preset_refused, preset_waits
    if not name or key in _ov.PRESET_DONE or preset_waits(key):
        return
    st = _d(state.get("settings"))
    why = _ov.preset_due(key, name, st.get("preset"), _ov.world_of(state))
    if why is None:
        _ov.PRESET_DONE.add(key)
        _ov.note_preset(key, name, world=_ov.world_of(state))
        _ov.say(f"Preset: {name} already applied to this fort (left as it is: later changes in the window stay).")
        _ov.design_switch(bridge, state, key, name, autopilot)
        return
    try:
        r = bridge.act({"type": "apply_preset", "name": name, "dry_run": not autopilot})
    except (BridgeError, DFHackError) as e:
        _ov.say(f"Preset: couldn't apply {name} ({e}); trying again next cycle.")
        return
    if not r.get("ok"):
        # (0.106) marked done only once the game took it
        if not preset_refused(key, name, r.get("error"), _ov.say):
            _ov.PRESET_DONE.add(key)
            _ov.say(f"Preset: {name} not applied: {r.get('error')}")
        return
    _ov.PRESET_DONE.add(key)
    traits = _d(r.get("traits"))
    shown = " ".join(f"{k}:{v:+d}" for k, v in sorted(traits.items(), key=lambda kv: -abs(kv[1])) if isinstance(v, int))
    rules = _d(r.get("rules"))
    rule_words = ", ".join(f"{k}={v}" for k, v in sorted(rules.items()) if k != "levels")
    levels = _d(rules.get("levels"))
    if levels:
        rule_words += (", " if rule_words else "") + "levels " + " ".join(
            f"{k}:{'on' if v else 'off'}" for k, v in sorted(levels.items()))
    if not autopilot:
        _ov.say(f"Preset: {name} would be applied ({why}; dry run: nothing changed). Traits {shown or 'balanced'}.")
        return
    _ov.say(f"Preset: {name} applied ({why}; was {r.get('previous') or 'none'}). Traits {shown or 'balanced'}"
        + (f"; rules {rule_words}" if rule_words else "") + ".")
    # (0.105.47, D1) the bridge's apply_preset took a Scripts fort to Guided: marked
    # for the site, so a later choice in the window stays (design_due)
    _ov.note_preset(key, name, _d(r.get("settings")).get("design") if rules.get("design") else None, _ov.world_of(state))
    _ov.journal({"kind": "preset", "fort": key, "preset": name, "why": why, "previous": r.get("previous"),
             "traits": traits, "rules": rules})
    if isinstance(r.get("settings"), dict):
        state["settings"] = r["settings"]           # this cycle plans with the preset
