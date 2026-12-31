"""Inspect a Windows Overseer target and stage review files offline."""
from __future__ import annotations

import argparse
import difflib
import hashlib
import io
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

# Launcher profile v1 and the choices accepted by ai-overseer-settings.
SCHEMA_VERSION = 1
RUNNER_KINDS = ("overseer", "keeper")
DESIGN_MODES = ("guided", "architect", "scripts")
FLOOR_LAYOUTS = ("hallway", "classic")

CHOICES = {"design": DESIGN_MODES, "floor_layout": FLOOR_LAYOUTS}
PROFILE_KEYS = {"design": "design_mode", "floor_layout": "floor_layout"}
REQUEST_NAME = "rules-request.json"


class Refusal(ValueError):
    pass


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def file_digest(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise Refusal(f"Duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def read_object(path, encoding="utf-8"):
    real = path.resolve(strict=True)
    if real.name.casefold() == ".env" or not real.is_file():
        raise Refusal(f"Expected a JSON file at {path}")
    raw = real.read_bytes()
    try:
        obj = json.loads(raw.decode(encoding), object_pairs_hook=unique_object)
        if not isinstance(obj, dict):
            raise Refusal("Expected a JSON object")
        json_bytes(obj)  # Verify that all fields can be emitted as UTF-8 JSON.
    except ValueError as exc:
        raise Refusal(f"{path}: {exc}") from exc
    return obj, file_digest(raw)


def present(path):
    try:
        path.stat()
    except FileNotFoundError:
        return False
    return True


def verify_location(path):
    """Resolve aliases and handle a missing suffix under a verified directory."""
    try:
        return path.resolve(strict=True)
    except FileNotFoundError:
        # Resolve every existing ancestor strictly. A dangling link or an
        # inaccessible ancestor must not pass as a missing directory.
        try:
            path.lstat()
        except FileNotFoundError:
            if path == path.parent:
                raise
            parent = verify_location(path.parent)
            if present(parent) and not parent.is_dir():
                raise Refusal(f"Expected a directory at {parent}")
            return parent / path.name
        raise Refusal(f"Cannot verify {path}")


def absolute_setting(value, label):
    if not isinstance(value, str) or not value or not Path(value).is_absolute():
        raise Refusal(f"{label} must be a full local path for offline comparison")
    return Path(value)


def choose_port(config, env):
    config_port = config.get("dfhack_port")
    if isinstance(config_port, bool):
        raise Refusal("config.json dfhack_port must be an integer port, not a boolean")
    if type(config_port) is int and 0 < config_port < 65536:
        return config_port, "config.json dfhack_port"
    try:
        env_port = int(env.get("DFHACK_PORT") or 0)
    except ValueError:
        env_port = 0
    if 0 < env_port < 65536:
        return env_port, "DFHACK_PORT"
    return 5000, "DFHack default"


def checkout_state(checkout, env):
    checkout = checkout.resolve(strict=True)
    if not checkout.is_dir():
        raise Refusal(f"Expected a checkout directory at {checkout}")
    config_path = (checkout / "config.json").resolve(strict=True)
    config, fingerprint = read_object(config_path)
    port, source = choose_port(config, env)
    override = env.get("DFAI_LOG_DIR")
    logs_location = absolute_setting(override, "DFAI_LOG_DIR") if override else checkout / "logs"
    logs = verify_location(logs_location)
    if present(logs) and not logs.is_dir():
        raise Refusal(f"Expected a logs directory at {logs}")
    return config, {
        "checkout": str(checkout),
        "config_path": str(config_path),
        "config_fingerprint": fingerprint,
        "logs": str(logs),
        "logs_location": str(logs_location),
        "logs_source": "DFAI_LOG_DIR" if override else "checkout/logs",
        "port": port,
        "port_source": source,
        "stop": present(checkout / "STOP"),
        "keeper_stop": present(logs / "keeper-stop"),
        "pending_rules": present(logs / REQUEST_NAME),
    }


def existing_exe(value, label, name):
    path = absolute_setting(str(value) if isinstance(value, Path) else value, label)
    if path.name.casefold() != name or not stat.S_ISREG(path.stat().st_mode):
        raise Refusal(f"{label} must name an existing {name}")
    parent = path.parent.resolve(strict=True)
    if not path.resolve(strict=True).parent.samefile(parent):
        raise Refusal(f"{label} redirects to an executable in a different directory")
    return parent / path.name


def save_candidates(install, config, env):
    portable = (install / "prefs" / "portable.txt").is_file()
    own = install / "save"
    if portable:
        choices = [(own, "portable installation")]
    else:
        choices = []
        if config.get("df_save_dir"):
            choices.append((absolute_setting(config["df_save_dir"], "config.json df_save_dir"), "config.json df_save_dir"))
        if env.get("APPDATA"):
            appdata = absolute_setting(env["APPDATA"], "APPDATA")
            choices.append((appdata / "Bay 12 Games" / "Dwarf Fortress" / "save", "APPDATA"))
        choices.append((own, "installation fallback"))
    sources = {}
    for path, source in choices:
        sources.setdefault(path, source)
    all_paths = [verify_location(path) for path in sources]
    saves = [{"path": str(path), "source": source} for path, source in zip(all_paths, sources.values()) if path.is_dir()]
    return portable, saves, all_paths


def inspect(roots, env, notes):
    config, target = checkout_state(roots[0], env)
    df_exe = existing_exe(config.get("df_launch"), "config.json df_launch", "dwarf fortress.exe")
    run_exe = existing_exe(config.get("dfhack_run"), "config.json dfhack_run", "dfhack-run.exe")
    install = df_exe.parent
    portable, saves, all_saves = save_candidates(install, config, env)
    remote_path = install / "dfhack-config" / "remote-server.json"
    remote_port = None
    if present(remote_path):
        try:
            remote, _ = read_object(remote_path)
            remote_port = remote.get("port")
        except (OSError, Refusal):
            pass
        if type(remote_port) is not int or not 0 < remote_port < 65536:
            notes.append("The installation's remote-server.json has no valid port.")
            remote_port = None
        elif remote_port != target["port"]:
            notes.append(f"The installation records port {remote_port}; this checkout resolves to port {target['port']}.")
    if not saves:
        notes.append("No save root was found in the runtime search order.")
    target.update(
        install=str(install), df_exe=str(df_exe), dfhack_run=str(run_exe), portable=portable,
        save_root=saves[0]["path"] if saves else None, save_candidates=saves, installation_port=remote_port,
    )
    peers = []
    for root in roots[1:]:
        _, peer = checkout_state(root, env)
        if Path(peer["checkout"]).samefile(target["checkout"]):
            raise Refusal("A comparison checkout refers to the selected checkout")
        if peer["port"] == target["port"]:
            notes.append(f"Port {target['port']} is also configured for {peer['checkout']}.")
        if peer["logs"] == target["logs"]:
            notes.append(f"The selected checkout shares effective logs with {peer['checkout']}.")
        peers.append(peer)
    protected = [install, run_exe.parent, *all_saves, *roots]
    for state in (target, *peers):
        protected += [Path(state[key]) for key in ("checkout", "logs", "logs_location")]
        protected.append(Path(state["config_path"]).parent)
    if not env.get("DFAI_LOG_DIR"):
        protected += [root / "logs" for root in roots]
    return target, peers, protected


def rules_payload(edits):
    for key, value in edits.items():
        if key not in CHOICES:
            raise Refusal(f"Unsupported Rules key {key!r}")
        if value not in CHOICES[key]:
            raise Refusal(f"Unsupported {key} value {value!r}")
    return {"rules": dict(edits)} if edits else None


def diff(before, after, name):
    return "".join(difflib.unified_diff(
        io.StringIO(json_bytes(before).decode("utf-8")).readlines(),
        io.StringIO(json_bytes(after).decode("utf-8")).readlines(),
        fromfile=name + " (input)", tofile=name + " (staged)",
    ))


def review(profile_path, checkout, edits, peers=(), env=None):
    env = os.environ if env is None else env
    profile, fingerprint = read_object(profile_path, "utf-8-sig")
    if type(profile.get("schema_version")) is not int or profile["schema_version"] != SCHEMA_VERSION:
        raise Refusal(f"Expected a launcher profile with schema_version {SCHEMA_VERSION}")
    runner = profile.get("runner_kind", "overseer")
    if runner not in RUNNER_KINDS:
        raise Refusal(f"Unknown profile runner {runner!r}")
    payload = rules_payload(edits)
    revised = profile | {PROFILE_KEYS[key]: value for key, value in edits.items()}
    notes = []
    result = {
        "state": "Ready to stage" if payload else "No changes to stage",
        "runtime": {"listener": "unverified", "connectivity": "unverified", "loaded_site": "unverified"},
        "runner": runner,
        "notes": notes,
        "profile_path": str(profile_path.resolve(strict=True)),
        "profile_fingerprint": fingerprint,
        "profile_choices": {key: profile[key] for key in (
            "profile_name", "preset", "traits", "design_mode", "floor_layout", "ruler_mode", "df_exe_path", "dfhack_run_path",
            "save_world_dir", "custom_config_path", "log_dir", "dfhack_port",
        ) if key in profile},
        "profile_scope": "Profile output preserves the input file's fields and applies the displayed profile diff.",
        "profile_diff": diff(profile, revised, "profile.json"),
        "rules_payload": payload,
        "rules_diff": diff({"rules": {}}, payload, "explicit Rules edits") if payload else "",
        "rules_baseline": "No explicit edits. Loaded fort settings are unverified.",
    }
    if runner == "keeper":
        notes.append("Keeper starts its Overseer child in unattended autopilot mode.")
        if profile.get("revive") is True:
            notes.append("Keeper revive can reopen the game and reload a save.")
    protected = []
    try:
        target, peer_states, protected = inspect((checkout, *peers), env, notes)
        result.update(target=target, peers=peer_states)
        selected = profile.get("df_exe_path")
        if selected:
            profile_exe = existing_exe(selected, "Profile df_exe_path", "dwarf fortress.exe")
            if not (profile_exe.parent.samefile(target["install"]) and profile_exe.samefile(target["df_exe"])):
                raise Refusal("Profile Dwarf Fortress executable differs from the checkout's config.json")
        configured_run = profile.get("dfhack_run_path")
        if configured_run:
            profile_run = existing_exe(configured_run, "Profile dfhack_run_path", "dfhack-run.exe")
            if not profile_run.samefile(target["dfhack_run"]):
                raise Refusal("Profile DFHack executable differs from the checkout's config.json")
        if target["stop"]:
            notes.append("A checkout STOP is present.")
        if target["keeper_stop"]:
            notes.append("A Keeper stop request is present in the effective logs.")
        if target["pending_rules"]:
            notes.append("A separate Rules request is present in the effective logs.")
    except (OSError, ValueError, RuntimeError) as exc:
        result["state"] = "Resolve target"
        notes.append(str(exc))
    result["review_id"] = file_digest(json_bytes(result))
    return result, revised, protected


def staging_directory(destination, protected):
    folder = destination.parent.resolve(strict=True)
    if not folder.is_dir():
        raise Refusal(f"Expected a staging directory at {folder}")
    # Use canonical paths and file identity, including ancestors, to cover
    # directory junctions, mount aliases and subdirectories of watched roots.
    for location in protected:
        location = verify_location(location)
        if folder == location or location in folder.parents:
            raise Refusal(f"Staging directory falls within {location}")
        if present(location) and any(parent.samefile(location) for parent in (folder, *folder.parents)):
            raise Refusal(f"Staging directory aliases {location}")
    return folder


def stage(destination, protected, data):
    name = destination.name
    reserved = os.name == "nt" and os.path.isreserved(name)
    if (not re.fullmatch(r"[\w][\w .-]*\.json", name, re.IGNORECASE)
            or name.casefold() in ("config.json", REQUEST_NAME)
            or reserved):
        raise Refusal("Choose a fresh staging filename ending in .json, such as classic-review.json")
    folder = staging_directory(destination, protected)
    identity = folder.stat()
    path = folder / name
    if os.path.lexists(path):
        raise Refusal(f"Staging file already exists: {path}")
    with tempfile.NamedTemporaryFile(dir=folder, prefix=".preflight-", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        if not os.path.samestat(staging_directory(destination, protected).stat(), identity):
            raise Refusal("Staging directory changed during export")
        if os.name == "nt":
            temporary.rename(path)  # Windows rename fails if the destination exists.
        else:
            os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preview", "stage-rules", "stage-profile"))
    parser.add_argument("--checkout", required=True, type=Path)
    parser.add_argument("--profile", required=True, type=Path)
    parser.add_argument("--peer", action="append", type=Path, default=[], metavar="CHECKOUT")
    for key, choices in CHOICES.items():
        parser.add_argument("--" + key.replace("_", "-"), choices=choices)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--review-id")
    args = parser.parse_args(argv)
    if args.action != "preview" and (args.output is None or args.review_id is None):
        parser.error("Staging needs --output and the review_id from a preview of these exact inputs")
    edits = {key: getattr(args, key) for key in CHOICES if getattr(args, key) is not None}
    try:
        result, profile, protected = review(args.profile, args.checkout, edits, args.peer)
        if args.action != "preview":
            if result["review_id"] != args.review_id:
                raise Refusal("The comparison changed. Preview the current inputs before staging.")
            if result["state"] == "Resolve target":
                raise Refusal("Resolve the target before staging. " + result["notes"][-1])
            data = result["rules_payload"] if args.action == "stage-rules" else profile
            if data is None:
                raise Refusal("No changes to stage")
            output = stage(args.output, protected, json_bytes(data))
            result.update(state="Staged for review", staged_path=str(output), staged_kind=args.action[6:])
        # ASCII escapes keep redirected previews readable in Windows shells.
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return 2 if result["state"] == "Resolve target" else 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
