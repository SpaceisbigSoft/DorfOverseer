"""Check that the AI strategist can reach Claude. Costs a few hundred tokens.

    python brain/check_ai.py
    python brain/check_ai.py --ruler      which two models the ruler asks (ruler_mode "live"); asks nobody, costs nothing
    python brain/check_ai.py --ruler --spend-tokens
                                          asks each of them one line, on the subscription only: before its first fort

Tells you which route it used (API key or your Pro/Max subscription) and how
many tokens the test took. Doesn't need the game running.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from backends import BackendUnavailable, get_backend, scrub  # noqa: E402

HELP = """
How to set it up (pick one):

  Your Pro/Max subscription (no extra cost; uses your plan's usage limits):
    1. Install Claude Code: in PowerShell run
         irm https://claude.ai/install.ps1 | iex
    2. Run:  claude
       and sign in with your Claude account when the browser opens, then type /exit
    3. Run:  pip install claude-agent-sdk
    4. Run this check again.

  An API key (e.g. from the monthly credits a Max plan includes):
    1. pip install anthropic
    2. Put ANTHROPIC_API_KEY=sk-ant-... in a file named .env in the project folder
    3. Set "strategist_backend": "api" in config.json (without it the key is never used)
    4. Run this check again.
"""

TEST_INSTRUCTIONS = ("You are testing a connection. Answer with exactly this JSON and nothing else: "
                     '{"note":"connection works","actions":[]}')


def ruler(spend: bool = False) -> int:
    """The ruler's own road (ruler_call), a line to each of its models; refuses a paid key like the real call.
    Without `spend` nothing is asked: the names, and what it would take."""
    from dfhack import read_config
    from ruler_night import models
    who, bad = models(read_config()), 0
    if spend is not True:
        for kind, model in who.items():
            print(f"{kind}: {model}")
        print("Nothing was asked and no token spent. To ask each of them one line (a few hundred tokens of your subscription):\n"
              "  python brain/check_ai.py --ruler --spend-tokens")
        return 2
    import ruler_call
    cfg = read_config()
    for kind, model in who.items():
        got = _booked(cfg, lambda model=model: ruler_call._subscription({"model": model, "front": TEST_INSTRUCTIONS, "message": "Test."}))
        if got["error"] or not got["text"].strip():
            bad += 1
            print(f"{kind} ({model}): FAILED: {got['error'] or 'an empty answer'}")
        else:
            print(f"{kind} ({model}): answers, {got['used']} tokens")
    print("The ruler can ask Claude, on the subscription." if not bad else "Don't switch the ruler on yet.")
    return 1 if bad else 0


def _booked(cfg: dict, call) -> dict:
    """(0.117) The test's own calls are the ruler's tokens too: let in and counted by his purse."""
    import ruler_ask
    import ruler_loop
    import ruler_purse
    import tokens
    own = {k: v for k, v in cfg.items() if k in ruler_loop.CONFIG}
    where = ruler_ask.folder({"ruler_mode": "live"})
    got = ruler_purse.ask(where, "check_ai", "test", 3000, time.time(), ruler_ask.purse_cfg({**ruler_loop.CONFIG, **own}, real=True))
    if not got["ok"]:
        return {"text": "", "used": 0, "error": f"nothing was asked: {got['why']}", "limit": False}
    r = {"text": "", "used": 0, "error": "stopped", "limit": False}
    try:
        r = call()
    finally:
        if ruler_ask.unsent(r):
            ruler_purse.release(where, got["ticket"])
        else:
            ruler_purse.done(where, got["ticket"], r["used"], time.time(), "overage" if r["error"] == "overage" else
                             "limit" if r.get("limit") else "error" if r["error"] else "ok")
            tokens.pc_add_today(date.today(), r["used"] or 3000, ruler_ask.MARK + "check_ai")      # (the PC's day file, as for his other calls)
    return r


def answered(text) -> bool:
    """Is it the asked JSON (words or a code fence around it do no harm)?"""
    text = str(text or "")
    try:
        got = json.loads(text[text.index("{"):text.rindex("}") + 1])
    except ValueError:
        return False
    return isinstance(got, dict) and got.get("note") == "connection works"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if "--ruler" in sys.argv[1:]:
        return ruler("--spend-tokens" in sys.argv[1:])
    try:
        backend = get_backend()
    except BackendUnavailable as e:
        print("The AI strategist can't connect yet:")
        for part in str(e).split("; "):
            print("  -", part)
        print(HELP)
        return 1

    print(f"Using: {backend.name} ({'API key' if backend.name == 'api' else 'your Claude subscription'})")
    print("Asking Claude a one-line test question...")
    try:
        reply = backend.ask(TEST_INSTRUCTIONS, "Test.", important=False)
    except Exception as e:  # noqa: BLE001 - show any connection problem plainly
        print(f"FAILED: {type(e).__name__}: {scrub(e)}")
        if backend.name == "subscription":
            print("\nIf it says you're not signed in: run `claude`, sign in, type /exit, and try again.")
        else:
            print("\nCheck the key in .env, and that its Console organization has credits.")
        return 1

    ok = answered(reply.text)
    print(f"Reply: {reply.text.strip()[:200]}")
    print(f"Model: {reply.model}")
    print(f"Tokens: {reply.input_tokens} in, {reply.output_tokens} out, "
          f"{reply.cache_write_tokens} cache-write, {reply.cache_read_tokens} cache-read "
          f"(counts as {reply.budget_tokens} against the token bank)")
    print("\nConnection works." if ok else "\nConnected, but the reply wasn't in the expected format.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
