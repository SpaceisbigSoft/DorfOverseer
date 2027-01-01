"""Numbered ground and defence observations for independent marked copies."""

from math import isfinite
from util import as_dict as _d

KIND = "probe_ground"
SURVEYED_TRIALS = {"bearing", "rim_roof", "cut_reload", "sunny_yard"}

# A zero ceiling is explicit. Other numbers are minimum observed counts.
TRIALS = (
    ("bearing", "read a six-face bearing change and miner return",
     {"faces": 6, "solid": 1, "bearing_changed": 1, "worker_home": 1, "cave_ins": 0, "lost_egress": 0}),
    ("rim_roof", "read a missing rim or roof piece, completed roof and roofer return",
     {"missing_piece": 1, "piece_built": 1, "faces": 6, "worker_home": 1, "cave_ins": 0, "lost_egress": 0}),
    ("cut_reload", "reload a pending cut and verify the same ground and miner return",
     {"reload": 1, "cut_kept": 1, "worker_home": 1, "cave_ins": 0, "lost_egress": 0}),
    ("glacier", "read a native glacier seam and its dry support",
     {"glacier": 1, "non_glacier": 1, "faces": 6, "solid": 1, "lost_egress": 0}),
    ("caldera", "read native magma and a dry rock margin with two returns", {"magma": 1, "dry_margin": 2, "returns": 2, "lost_egress": 0}),
    ("cavern", "observe an upper forge job during cavern closure",
     {"sealed": 1, "paved": 1, "forge_work": 1, "lost_egress": 0}),
    ("biome", "read both native biomes and a worker's trip back from the seam",
     {"biomes": 2, "worker_home": 1, "lost_egress": 0}),
    ("vein_burial", "match a native mined vein and the intended body in a one-tile coffin",
     {"native_vein": 1, "vein_mined": 1, "coffin_match": 1, "lost_egress": 0}),
    ("enemy_works", "compare invader stairs and floors with the baseline and exact removal",
     {"enemy_tiles": 1, "exact_removed": 1, "other_removed": 0, "lost_egress": 0}),
    ("repair", "observe a real breach patch and the intact edge route",
     {"breach_before": 1, "patch_built": 1, "lost_egress": 0}),
    ("tunnel", "observe the same wagon enter, unload and leave along a covered approach",
     {"covered": 3, "wagon_in": 1, "unloaded": 1, "wagon_out": 1, "lost_egress": 0}),
    ("rear_post", "observe an armed squad at a rear post and a route to care",
     {"posted": 1, "armed": 1, "care_path": 1, "lost_egress": 0}),
    ("ram", "observe a native ram or sapper at the bend with its actual route",
     {"invader_moves": 1, "bend_seen": 1, "wagon_clear": 1, "lost_egress": 0}),
    ("kit", "observe the exact weapon and torso layers before readiness, with mobility and the control kit retained",
     {"exact_weapon": 1, "layered": 1, "mobile": 1, "worn_first": 1, "confirmed": 1,
      "dispatch_before": 1, "dispatch_after": 1, "early_ready": 0, "ready_lost": 0, "reload": 1, "lost_egress": 0}),
    ("range", "observe the same practice bolt one level down and carried back",
     {"practice": 1, "bolt_landed": 1, "bolt_retrieved": 1, "lost_egress": 0}),
    ("watchdog", "attribute a thief sighting to the posted watchdog",
     {"dog_posted": 1, "thief_seen": 1, "dog_credit": 1, "lost_egress": 0}),
    ("sunny_yard", "read native roof and daylight flags and an actual crop job",
     {"covered": 1, "lit": 1, "crop_jobs": 1, "lost_egress": 0}),
)

SCENARIOS = {
    f"p5_{trial}": {
        "about": title, "probe_code": f"P5.{i}", "stage": (KIND, {"trial": trial}),
        "when": {"day": 0}, "days": 4, "ask": {KIND: True},
        "rule": {"kind": KIND, "trial": trial, "needs": needs}, "reload_probe": trial in ("cut_reload", "kit"),
        "auto_survey": trial in SURVEYED_TRIALS,
    }
    for i, (trial, title, needs) in enumerate(TRIALS, 1)
}


def _numeric(v):
    return type(v) in (int, float) and isfinite(v)


def checkpoint_error(report, staged, load):
    state, identity = _d(report.get(KIND)), _d(staged.get("identity"))
    if report.get("ok") is not True or state.get("void") or state.get("read_error"):
        return state.get("void") or state.get("read_error") or report.get("error") or "the checkpoint read failed"
    if (state.get("trial") != ("kit" if staged.get("kit_unit") is not None else "cut_reload")
            or state.get("checkpoint_pending") is not True or state.get("samples") != 0
            or state.get("load") != load or load == identity.get("load")
            or any(identity.get(k) is None or state.get(k) != identity[k] for k in ("run", "site", "start"))):
        return "the first read did not verify the paused checkpoint on the same run and site"
    if state.get("trial") == "kit":
        fit = _d(staged.get("kit_identity"))
        if not fit or state.get("kit_identity") != fit or fit.get("unit") != staged.get("kit_unit"):
            return "the paused checkpoint did not contain the same pending kit and learner"
    elif any(staged.get(k) is None or state.get(k) != staged[k] for k in ("job", "worker", "target")):
        return "the first read did not verify the staged cut job, worker and tile on the paused checkpoint"
    return None


def judge(tr, rule, final):
    state = _d(tr.last.get(KIND))
    staged = _d(tr.staged_reply.get("identity"))
    if state.get("void"):
        return "void", [str(state["void"])]
    if not state:
        return ("void", ["no native ground observation"]) if final else None
    if state.get("trial") != rule["trial"] or not staged or any(state.get(k) != staged.get(k) for k in ("run", "site", "start")):
        return "void", ["the observation did not match the staged trial, fort and start tick"]
    if rule["trial"] in ("cut_reload", "kit"):
        if state.get("checkpoint_pending") is not True or state.get("load") != tr.staged_reply.get("checkpoint_load"):
            return "void", ["the observation did not come from the verified pending checkpoint"]
        if rule["trial"] == "kit" and state.get("kit_identity") != tr.staged_reply.get("kit_identity"):
            return "void", ["the reloaded kit did not match the captured learner and item IDs"]
    elif state.get("load") != staged.get("load"):
        return "void", ["the observation came from a different load"]
    if not state.get("samples") or not _numeric(state.get("now")) or state["now"] <= staged.get("start", state["now"]):
        return ("void", ["no game progress after staging"]) if final else None
    if state.get("read_error"):
        return ("void", [str(state["read_error"])]) if final else None
    numbers = _d(state.get("numbers"))
    if rule["trial"] == "kit" and final and not numbers.get("early_ready") and (
            not numbers.get("dispatch_before") or not numbers.get("dispatch_after") or not numbers.get("confirmed")):
        return "void", ["the completed planner dispatch sequence was not readable on both sides of the checkpoint"]
    missing = [k for k in rule["needs"] if not _numeric(numbers.get(k))]
    if missing:
        return ("void", [state.get("read_error") or "unread native evidence: " + ", ".join(missing)]) if final else None
    missed = [f"{k}={numbers[k]}" for k, n in rule["needs"].items() if (numbers[k] < n if n else numbers[k] != 0)]
    if not missed:
        return "pass", ["observed all required facts"]
    return ("fail", ["criteria not met: " + ", ".join(missed)]) if final else None


KINDS = {KIND: judge}


def stamp(out, sc, state=None):
    code = sc.get("probe_code")
    if not isinstance(code, str) or not code.startswith("P5."):
        return
    state = _d(state)
    label = {"pass": "SHOWN", "fail": "NOT SHOWN"}.get(out.get("outcome"), "VOID")
    numbers = {k: v for k, v in _d(state.get("numbers")).items() if _numeric(v)}
    numbers["samples"] = state.get("samples") or 0
    for key in ("site", "start", "now", "fps"):
        if _numeric(state.get(key)):
            numbers[key] = state[key]
    text = ", ".join(f"{k}={v}" for k, v in sorted(numbers.items()))
    why = " ".join(" ".join(str(r).split()) for r in out.get("reasons", ()))
    if out.get("dry_run"):
        why = "Offline fixture. " + why
    out.update(probe_code=code, probe_line=f"{code} {label}: {text}" + (f". {why}" if why else ""),
               probe_facts=state or None)


FAKE_CUT = {"job": 51, "worker": 9, "target": {"x": 7, "y": 5, "z": 4}}
FAKE_CUT_LOAD = "fake pending-cut checkpoint"
FAKE_KIT = {"unit": 12, "squad": 21, "at": 2000, "weapon": 71, "mail": 72, "plate": 73}
FAKE_KIT_LOAD = "fake pending-kit checkpoint"


def fake_stage(slot, dry):
    if slot.play == "void":
        return {"ok": False, "rejected": True, "never": True, "error": "the ground fixture precondition was refused"}
    if dry:
        return {"ok": True, "dry_run": True, "what": KIND}
    slot.calls.append(KIND)
    slot.stage_at = slot.abs()
    slot.ground_id = {"run": "fake", "site": 7, "start": slot.stage_at, "load": "B copy"}
    cut = FAKE_CUT if slot.name == "p5_cut_reload" else {"kit_unit": FAKE_KIT["unit"]} if slot.name == "p5_kit" else {}
    return {"ok": True, "what": KIND, "identity": slot.ground_id, **cut}


def fake_facts(slot):
    if slot.stage_at is None:
        return {}
    rule = SCENARIOS[slot.name]["rule"]
    state = {**slot.ground_id, "trial": rule["trial"], "now": slot.abs(), "fps": 80}
    if rule["trial"] == "cut_reload" and slot.info.get("reloads"):
        state.update(FAKE_CUT, load=FAKE_CUT_LOAD, checkpoint_pending=True)
        if slot.abs() == slot.stage_at:
            return {**state, "samples": 0}
    if rule["trial"] == "kit":
        state.update(kit_checkpoint=True, kit_identity=FAKE_KIT)
        if not slot.info.get("reloads"):
            return {**state, "samples": 1}
        state.update(load=FAKE_KIT_LOAD, checkpoint_pending=True)
        if slot.abs() == slot.stage_at:
            return {**state, "samples": 0}
    if slot.abs() - slot.stage_at < 1200:
        return {}
    values = dict(rule["needs"])
    if slot.play == "fail":
        key, wanted = next(reversed(values.items()))
        values[key] = wanted - 1 if wanted else 1
    return {**state, "samples": 1, "numbers": values}
