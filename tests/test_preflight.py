"""Exercise Windows preflight using static targets and the real Lua Rules consumer."""

from contextlib import ExitStack, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from harness import finish, need_lua, test

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "preflight.py"
PROFILE = {"schema_version": 1, "runner_kind": "keeper", "profile_name": "Fort Étage 一",
           "design_mode": "guided", "floor_layout": "hallway", "private": {"label": "私用"}}


def save(path, data):
    path.write_bytes(json.dumps(data, ensure_ascii=False).encode("utf-8"))


def fixture(root, label="A"):
    checkout = root / f"checkout {label}"
    install = root / f"game {label}"
    logs = checkout / "logs"
    vault = root / f"vault {label}"
    bridge = root / "shared DFHack" / "dfhack-run.exe"
    output = root / "review"
    for folder in (install, logs, vault, bridge.parent, output):
        folder.mkdir(parents=True, exist_ok=True)
    df = install / "Dwarf Fortress.exe"
    for exe in (df, bridge):
        exe.write_bytes(b"static fixture")
    config = {"df_launch": str(df), "dfhack_run": str(bridge), "df_save_dir": str(vault), "dfhack_port": 5011}
    save(checkout / "config.json", config)
    profile = root / f"profile {label}.json"
    profile.write_bytes(json.dumps(PROFILE, ensure_ascii=False).encode("utf-8-sig"))
    return checkout, install, logs, vault, profile, output, config


def preflight():
    sys.path.insert(0, str(SCRIPT.parent))
    old, bytecode = sys.path[:], sys.dont_write_bytecode
    try:
        import preflight as module
        assert sys.path == old and sys.dont_write_bytecode == bytecode
        return module
    finally:
        sys.path.pop(0)


def cli(script, base, checkout, profile, action, *args):
    env = dict(os.environ, DFAI_LOG_DIR="", DFHACK_PORT="", APPDATA="")
    cmd = [sys.executable, "-I", "-B", str(script), action, "--checkout", str(checkout), "--profile", str(profile), *args]
    return subprocess.run(cmd, cwd=base, env=env, check=False, capture_output=True)


@test("preflight previews and stages from a checkout without the launcher GUI")
def _():
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        checkout, _, logs, _, profile, output, _ = fixture(root)
        script = checkout / "tools" / "preflight.py"
        script.parent.mkdir()
        copyfile(SCRIPT, script)
        prior = profile.read_bytes(), (checkout / "config.json").read_bytes()
        preview = cli(script, root, checkout, profile, "preview", "--floor-layout", "classic")
        assert preview.returncode == 0, preview.stderr
        result = json.loads(preview.stdout.decode("ascii"))
        payload = {"rules": {"floor_layout": "classic"}}
        assert result["rules_payload"] == payload and set(result["runtime"].values()) == {"unverified"}
        assert result["profile_choices"]["profile_name"] == "Fort Étage 一"
        assert '-  "rules": {}' in result["rules_diff"]
        out = output / "classic.json"
        args = ("--floor-layout", "classic", "--review-id", result["review_id"], "--output", str(out))
        marker = checkout / "STOP"
        marker.touch()
        stale = cli(script, root, checkout, profile, "stage-rules", *args)
        assert stale.returncode == 2 and b"comparison changed" in stale.stderr and not out.exists()
        marker.unlink()
        staged = cli(script, root, checkout, profile, "stage-rules", *args)
        assert staged.returncode == 0, staged.stderr
        assert json.loads(out.read_bytes()) == payload
        no_clobber = cli(script, root, checkout, profile, "stage-rules", *args)
        assert no_clobber.returncode == 2 and b"already exists" in no_clobber.stderr
        assert prior == (profile.read_bytes(), (checkout / "config.json").read_bytes())
        assert list(logs.iterdir()) == [] and json.loads(out.read_bytes()) == payload


@test("preflight resolves port and save precedence like the runtime and keeps independent stop signals")
def _():
    p = preflight()
    sys.path.insert(0, str(ROOT / "brain"))
    try:
        import dfhack
        import util  # noqa: F401 (loaded lazily by dfhack.read_config)
    finally:
        sys.path.pop(0)
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        checkout, install, _, vault, profile, _, config = fixture(root)
        peer, _, peer_logs, _, _, _, _ = fixture(root, "B")
        (checkout / "STOP").touch()
        (peer_logs / p.REQUEST_NAME).touch()
        local = install / "save"
        local.mkdir()
        appdata = root / "user"
        shared = appdata / "Bay 12 Games" / "Dwarf Fortress" / "save"
        shared.mkdir(parents=True)
        config_path = checkout / "config.json"
        env = {"APPDATA": str(appdata), "DFHACK_PORT": "5012"}
        with patch.dict(os.environ, env), patch.object(dfhack, "CONFIG_PATH", config_path):
            report = p.review(profile, checkout, {}, peers=[peer], env=env)[0]
            state, other = report["target"], report["peers"][0]
            assert [Path(row["path"]) for row in state["save_candidates"]] == dfhack.save_roots(install)
            assert state["port"] == dfhack.configured_port(config_path) == 5011
            assert Path(state["save_root"]) == vault and state["stop"]
            assert not state["keeper_stop"] and not state["pending_rules"] and other["pending_rules"]
            assert any("also configured" in note for note in report["notes"])
            cfg = {**config, "df_save_dir": str(shared), "dfhack_port": -1}
            save(config_path, cfg)
            state = p.review(profile, checkout, {}, env=env)[0]["target"]
            assert [Path(row["path"]) for row in state["save_candidates"]] == dfhack.save_roots(install) == [shared, local]
            assert state["save_candidates"][0]["source"] == "config.json df_save_dir"
            assert state["port"] == dfhack.configured_port(config_path) == 5012

        (install / "prefs").mkdir()
        (install / "prefs" / "portable.txt").touch()
        effective = root / "redirected logs"
        effective.mkdir()
        (effective / "keeper-stop").touch()
        (install / "dfhack-config").mkdir()
        save(install / "dfhack-config" / "remote-server.json", {"port": 6500})
        env["DFAI_LOG_DIR"] = str(effective)
        report = p.review(profile, checkout, {}, peers=[peer], env=env)[0]
        state = report["target"]
        assert state["portable"] and [Path(row["path"]) for row in state["save_candidates"]] == [local]
        assert state["stop"] and state["keeper_stop"] and not state["pending_rules"]
        assert state["installation_port"] == 6500 and any("6500" in note for note in report["notes"])
        assert any("shares effective logs" in note for note in report["notes"])
        assert p.choose_port({}, {}) == (5000, "DFHack default")


@test("preflight reports an unavailable installation port independently of the checkout port")
def _():
    p = preflight()
    with TemporaryDirectory() as tmp:
        checkout, install, _, _, profile, _, _ = fixture(Path(tmp).resolve())
        (install / "dfhack-config").mkdir()
        remote = install / "dfhack-config" / "remote-server.json"
        raw = b'{"port":'
        remote.write_bytes(raw)
        result = p.review(profile, checkout, {"floor_layout": "classic"}, env={})[0]
        assert result["state"] == "Ready to stage"
        assert result["target"]["port"] == 5011 and result["target"]["installation_port"] is None
        assert any("has no valid port" in note for note in result["notes"])
        assert remote.read_bytes() == raw


@test("preflight round-trips private profile fields with no edits and makes no live calls")
def _():
    p = preflight()
    with TemporaryDirectory() as tmp:
        checkout, _, _, _, profile, output, _ = fixture(Path(tmp).resolve())
        with ExitStack() as guards:
            for operation in ("subprocess.Popen", "socket.socket", "socket.create_connection", "os.system"):
                guards.enter_context(patch(operation, side_effect=AssertionError("live operation")))
            if hasattr(os, "startfile"):
                guards.enter_context(patch("os.startfile", side_effect=AssertionError("live operation")))
            guards.enter_context(patch.dict(os.environ, {"DFAI_LOG_DIR": "", "DFHACK_PORT": "", "APPDATA": ""}))
            report, revised, _ = p.review(profile, checkout, {}, env={})
            assert report["rules_payload"] is None and report["rules_diff"] == report["profile_diff"] == ""
            assert revised == PROFILE
            dest = output / "profile review.json"
            with redirect_stdout(StringIO()) as console:
                rc = p.main(["stage-profile", "--checkout", str(checkout), "--profile", str(profile),
                             "--review-id", report["review_id"], "--output", str(dest)])
            assert rc == 0 and console.getvalue().isascii() and json.loads(dest.read_bytes()) == PROFILE
            assert "私用".encode() in dest.read_bytes()


@test("preflight preserves protected roots and catches retargeted junctions and publication collisions")
def _():
    p = preflight()
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        checkout, install, logs, vault, profile, output, _ = fixture(root)
        alias = root / "watched alias"
        if os.name == "nt":
            from _winapi import CreateJunction
            make_alias = lambda target: CreateJunction(str(target), str(alias))
            remove_alias = alias.rmdir
        else:
            make_alias = lambda target: alias.symlink_to(target, target_is_directory=True)
            remove_alias = alias.unlink
        make_alias(logs)
        try:
            _, _, protected = p.review(profile, checkout, {"floor_layout": "classic"}, env={"DFAI_LOG_DIR": str(alias)})
            for path in (alias, logs, checkout, install, vault):
                try:
                    p.stage(path / "review.json", protected, b"{}")
                except p.Refusal:
                    pass
                else:
                    raise AssertionError(path)
            dest = output / "retargeted.json"
            real_sync = os.fsync

            def retarget(handle):
                real_sync(handle)
                remove_alias()
                make_alias(output)

            with patch.object(os, "fsync", retarget):
                try:
                    p.stage(dest, protected, b"{}")
                except p.Refusal:
                    pass
                else:
                    raise AssertionError("retargeted logs allowed staging")
            assert list(output.iterdir()) == []
        finally:
            remove_alias()

        _, _, protected = p.review(profile, checkout, {}, env={})
        dest = output / "contended.json"
        publish = Path.rename if os.name == "nt" else os.link

        def contend(temp, target):
            target.write_bytes(b"other writer")
            return publish(temp, target)

        owner, method = (Path, "rename") if os.name == "nt" else (os, "link")
        with patch.object(owner, method, contend):
            try:
                p.stage(dest, protected, b"{}")
            except FileExistsError:
                pass
            else:
                raise AssertionError("publication overwrote a file")
        assert dest.read_bytes() == b"other writer" and list(output.iterdir()) == [dest]


@test("the real Lua Rules action persists staged Classic and rejects injected mode without a write")
def _():
    need_lua()
    from embark_world import Embark

    p = preflight()
    with TemporaryDirectory() as tmp:
        checkout, _, _, _, profile, output, _ = fixture(Path(tmp).resolve())
        result, _, protected = p.review(profile, checkout, {"floor_layout": "classic"}, env={})
        staged = p.stage(output / "classic.json", protected, p.json_bytes(result["rules_payload"]))
        payload = json.loads(staged.read_bytes())
        world = Embark("flat")
        settings = world.mod("ai-overseer-settings")
        for key, lua_choices in (("floor_layout", settings.RULE_CHOICES.floor_layout), ("design", settings.RULE_CHOICES.design)):
            assert set(p.CHOICES[key]) == set(lua_choices.values())
        key = "ai-overseer/settings"
        refused = world.act("set_rules", rules={**payload["rules"], "mode": "autopilot"})
        assert refused["rejected"] and "mode" in refused["error"]
        assert world.W.persist[key] is None and world.W.put_n[key] is None
        assert world.act("set_rules", **payload)["ok"]
        assert settings.load_settings().floor_layout == "classic" and world.W.put_n[key] == 1


if __name__ == "__main__":
    finish()
