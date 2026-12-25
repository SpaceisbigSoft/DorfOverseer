"""One strategist review, start to finish: decide whether one is due, check the
token budget, ask Claude, check the answer, and turn it into proposals that go
through the same safety limits as the local planner's.

Kept separate from overseer.py so it can be tested without a game or a network.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from culture import apply_style, explain, layout_style, new_history, pick_stone, profile_from, style_guide
from quirks import describe as describe_quirks
from digest import _d, normalize
import calibrate
import customs
import learning
import memstore
from planner import PLANNER_CONFIG, TICKS_PER_DAY, Memory, Proposal, abs_tick, level_refused
from strategist import (check_answer, detect, instructions, review_message, shown_rules, seen_actions,
                        strategist_orders)
import chronicle
import season as season_mod
from datetime import date as _date

import tokens as tokens_mod
from tokens import (TokenBank, ai_plan, budget_settings, event_review_allowed, learn_plan_ratio, plan_ratio,
                    routine_due, routine_interval_ticks)
import planner_design

CHARS_PER_TOKEN = 2.5            # measured on fort digests with the current tokenizer
EXPECTED_ANSWER_TOKENS = 400     # the bank is charged what's actually used
DESIGN_ANSWER_TOKENS = {"language": 700, "blueprint": 2500}   # (D0) design-track §8
PENDING_KIND_DAYS = 3            # an event still counts for an event review this long
MAX_PENDING_EVENTS = 40
# (r4 k4, audit A7 B6/B7) the actions sent marked by="strategist": its orders
# are recorded as its own by the bridge, its cancels refused there for any
# other order, its levels held in a crisis or recovery (hold_classes)
STRATEGIST_MARKED = {"work_order", "cancel_work_order", "start_project"}


# (r4 k5) Advice only ("shadow"): the review is asked, its answer checked by
# check_answer and journaled in full (what it would adjust, hold, raise and
# propose, the season it would choose, what was refused), and NOTHING is
# applied: no proposal, no adjustment, no raise or hold, no style, no season
# choice (the script makes that, as without --ai), no design ask. On unless
# config.json says "strategist_shadow": false, so the first --ai seasons only
# advise; the player switches it off. DFAI_STRATEGIST_SHADOW=0/1 overrides the
# config (tests/harness.py sets 0 for the tests of the applying path).
SHADOW_CONFIG_KEY = "strategist_shadow"
SHADOW_ENV = "DFAI_STRATEGIST_SHADOW"
SHADOW_REPLY_CHARS = 4000        # the reply as it came, kept on a shadow review's journal line


def shadow_on() -> bool:
    """Advice-only mode: on unless switched off (config.json
    "strategist_shadow": false). Never raises; anything unreadable is on."""
    env = os.environ.get(SHADOW_ENV)
    if env in ("0", "1"):
        return env == "1"
    try:
        from dfhack import read_config
        cfg = read_config()
        return not (isinstance(cfg, dict) and cfg.get(SHADOW_CONFIG_KEY) is False)
    except Exception:  # noqa: BLE001
        return True


SHADOW_WORDS = ("AI strategist: advice only (shadow mode). Reviews are asked, checked and journaled, and nothing "
                "is applied. Set \"strategist_shadow\": false in config.json to let it act.")


@dataclass
class ReviewOutcome:
    proposals: list = field(default_factory=list)
    journal: dict | None = None      # what to write to the decision log, if anything
    say: list = field(default_factory=list)


def _away(s: dict) -> int:
    from planner_recovery import soldiers_away
    n = _d(s.get("dwarves")).get("away")
    return n if isinstance(n, int) and not isinstance(n, bool) and n >= 0 else soldiers_away(s)


def snapshot(state: dict) -> dict:
    """The small slice of a report that event detection compares next cycle."""
    s = normalize(state)
    o, dw = s["others_on_map"], _d(s.get("dwarves"))
    from strategist import _invaders
    return {"others_on_map": {"threats_that_can_reach_dwarves": o.get("threats_that_can_reach_dwarves", 0),
                              "merchants": o.get("merchants", 0),
                              "invaders": _invaders(state)},     # (R29 W9) a siege's army seen arriving
            # (0.110) away: without it every cycle with a squad out read as so many migrants (strategist)
            "dwarves": {"stress": _d(dw.get("stress")), "total": dw.get("total", 0), "away": _away(s)}}


def compact_event(e: dict) -> dict:
    return {k: e.get(k) for k in ("kind", "topic", "own_civ", "animal", "hostile") if e.get(k) is not None}


def note_events(state: dict, memory: Memory, bank: TokenBank | None, events: list[dict]) -> list[str]:
    """Every cycle: remember events for the next review, detect big ones, top up
    the bank for them. Returns the kinds detected this cycle."""
    if "date" in normalize(state)["_errors"]:
        # (0.105.26) no date: events wait for the next cycle, nothing is topped up on a made-up y0 tick
        memory.pending_events = (memory.pending_events + [compact_event(e) for e in events])[-MAX_PENDING_EVENTS:]
        return []
    now = abs_tick(state)
    memory.pending_events = (memory.pending_events + [compact_event(e) for e in events])[-MAX_PENDING_EVENTS:]
    kinds = detect(memory.prev_snapshot or None, state, events)
    memory.prev_snapshot = snapshot(state)
    memory.pending_kinds = [k for k in memory.pending_kinds
                            if 0 <= now - k.get("tick", 0) < PENDING_KIND_DAYS * TICKS_PER_DAY]
    for k in kinds:
        st = state.get("settings")
        if bank is not None and isinstance(st, dict) and ("token_bank_max" in st or "ai_frequency" in st):
            bank.top_up(k, now, budget_settings(st, plan_ratio(bank)))
        if k not in {p["kind"] for p in memory.pending_kinds}:
            memory.pending_kinds.append({"kind": k, "tick": now})
    return kinds


# (R29 W9) A siege or a great danger near gets its review even when the month's
# event reviews are used (a caravan or migrants took the slot): at most one
# such extra review every URGENT_GAP_DAYS game days, within the bank (its event
# reserve), the real-day caps and the AI window's caps like any review.
URGENT_KINDS = ("siege", "great_danger_near")
URGENT_GAP_DAYS = 3


def urgent_allowed(bank: TokenBank, now: int, kinds) -> bool:
    if not any(k in URGENT_KINDS for k in kinds or ()):
        return False
    recent = [t for t in (bank.event_reviews or []) if isinstance(t, int) and 0 <= now - t]
    return not recent or now - max(recent) >= URGENT_GAP_DAYS * TICKS_PER_DAY


def _window_ok(estimate: int, important: bool) -> tuple[bool, str]:
    """(R29 W9) The AI window's caps (brain/ai_window.py); no window open: ok.
    A window that can't be read refuses (fails closed)."""
    try:
        import ai_window
        ok, why = ai_window.WINDOW.can_spend(estimate, important)
        if not ok:
            ai_window.WINDOW.note_skip()
        return ok, why
    except Exception as e:  # noqa: BLE001
        return False, f"the AI window's caps couldn't be read ({type(e).__name__})"


TOKEN_RATIO_RANGE = (0.5, 4.0)


def token_ratio(memory) -> float:
    """(0.104.89) What a call really costs against the estimate, learned (1 at first)."""
    r = getattr(memory, "token_ratio", None)
    return r if isinstance(r, (int, float)) and TOKEN_RATIO_RANGE[0] <= r <= TOKEN_RATIO_RANGE[1] else 1.0


def learn_token_ratio(memory, used: int, estimate: int) -> None:
    if not used or not estimate:
        return
    seen = max(TOKEN_RATIO_RANGE[0], min(TOKEN_RATIO_RANGE[1], used / estimate))
    memory.token_ratio = round(0.7 * token_ratio(memory) + 0.3 * seen, 3)


def steer_words(steer: list) -> list[str]:
    """(r4 k5) The raises and holds in words, applied or not."""
    out = []
    for s in steer or []:
        days = 7 if s["type"] == "raise" else int(s.get("days") or 7)
        out.append(f"{s['type']} {s['rule']} for {days} day(s)" + (f": {s['why']}" if s.get("why") else ""))
    return out


def apply_steer(memory, steer: list, now: int) -> list[str]:
    """(0.104.89) The strategist's raises (a week) and holds (its days) into memory."""
    if not isinstance(getattr(memory, "steer", None), dict):
        memory.steer = {}
    out = []
    for s in steer or []:
        days = 7 if s["type"] == "raise" else int(s.get("days") or 7)
        memory.steer[s["rule"]] = {"mode": s["type"], "until": now + days * TICKS_PER_DAY, "why": s.get("why") or ""}
        out.append(f"{s['type']} {s['rule']} for {days} day(s)" + (f": {s['why']}" if s.get("why") else ""))
    return out


def maybe_review(state: dict, memory: Memory, bank: TokenBank, backend, bridge_info: dict,
                 planner_notes: list[str], today=None, proposals: list | None = None) -> ReviewOutcome:
    """Run a strategist review if one is due and affordable."""
    out = ReviewOutcome()
    import ruler_loop
    if ruler_loop.live():
        return out               # (0.109) one AI voice: the ruler has the word
    s = normalize(state)
    if ("settings" in s["_errors"]
            or ("token_bank_max" not in s["settings"] and "ai_frequency" not in s["settings"])):
        out.say.append("AI review skipped: the AI settings couldn't be read from the game")
        return out
    if "date" in s["_errors"]:
        # (0.105.26) a review on a made-up y0 date would schedule, bank and pick the season wrongly
        out.say.append("AI review skipped: the game's date couldn't be read")
        return out
    # (r4 k3, B3) the plan, the bank's income and size at what reviews have really cost
    settings = budget_settings(s["settings"], plan_ratio(bank))
    now = abs_tick(state)
    plan = ai_plan(settings, plan_ratio(bank))   # how often, how long (the two AI sliders)
    bank.accrue(now, settings)
    shadow = shadow_on()                         # (r4 k5) advice only: nothing below is applied

    kinds = [k["kind"] for k in memory.pending_kinds]
    # (0.103.20) one character decision a season, at any setting: the review
    # that makes it may come early (the lowest setting reviews rarely)
    season_due = season_mod.due(state, memory) and not season_mod.waiting(memory, now)
    season_key = season_mod.season_key(state)
    if shadow:
        # (r4 k5) the script makes the season's choice (overseer); the review is
        # asked what it would choose, once a season
        c = memory.culture if isinstance(memory.culture, dict) else {}
        season_due = (season_key is not None and c.get("shadow_season") != season_key
                      and not season_mod.waiting(memory, now))
    # (0.105.33, B5) an event review that couldn't be paid for waits a day
    # (retry_at on its kinds); a kind that came since is tried at once
    kinds_due = any(not 0 <= k.get("retry_at", 0) - now <= TICKS_PER_DAY
                    for k in memory.pending_kinds if isinstance(k, dict))
    # (D0) the design ask: only when config.json's design_ai is on (never in D0)
    # (r4 k5) and never in advice-only mode: a design answer is stored as it comes
    design_ask = planner_design.due(memory, now) if planner_design.ai_allowed() and not shadow else None
    if kinds and kinds_due and (event_review_allowed(bank, now, plan) or urgent_allowed(bank, now, kinds)):
        reason, important = "event: " + ", ".join(kinds), True
    elif routine_due(bank, now, plan) or season_due:
        reason, important = ("season" if season_due else "routine"), False
    elif design_ask:
        reason, important = "design", False
    else:
        return out
    # (r4 k2, B8) after a failed call, nothing is asked until the back-off's day
    # (an older save loaded: a wait longer than the cap from now is over)
    bo = backoff_state(memory)
    until = bo.get("until") if isinstance(bo.get("until"), (int, float)) else 0
    most = max(1, int(PLANNER_CONFIG.get("r4k2_backoff_max_days", 28) or 1))
    if bo.get("fails") and now < until <= now + most * TICKS_PER_DAY:
        return out

    # (metal gear needs a named metal; the planner orders that itself)
    recipes = {r for r in (bridge_info.get("recipes") or []) if not str(r).startswith("metal_")}
    tools = set(bridge_info.get("tools") or [])
    # (r4 k4, audit A7 B6) the strategist's own orders only (the bridge's by_strategist)
    my_orders = {o["id"] for o in strategist_orders(s) if isinstance(o.get("id"), int)
                 and not isinstance(o.get("id"), bool)}
    build = {k: bridge_info.get(k) or [] for k in ("level_kinds", "stockpiles", "workshops")}
    # (0.105.36, X1) not the way in dug for the cut off, nor the second way:
    # a cancel there left them out (the way-in rule read it as dug)
    build["digging_ids"] = [p.get("id") for p in s["projects"].get("open") or []
                            if isinstance(p, dict) and p.get("phase") == "dig"
                            and p.get("kind") not in ("way_in", "dig_way_in")
                            # (D0) nor one level of a landmark: its levels go together
                            and p.get("kind") != "landmark" and not _d(p.get("params")).get("landmark_id")
                            and p.get("id") not in _landmark_project_ids(s)]
    history = memory.culture or new_history()
    traits = _d(s["settings"].get("traits"))
    profile = profile_from(traits, history)
    build["memorials"] = profile["memorials"]
    loc = s.get("locations") if isinstance(s.get("locations"), dict) else {}
    build["temple_allowed"] = not _d(loc.get("count")).get("TEMPLE") and "locations" not in s["_errors"]
    stone = pick_stone(s.get("stone_types") if isinstance(s.get("stone_types"), list) else [], profile["palette"])
    eras = history.get("eras") or []
    culture = {"profile": profile, "guide": style_guide(profile, stone and stone.get("name"), history),
               "stone": stone and stone.get("name"), "era": eras[-1]["title"] if eras else None,
               "choices": explain(traits, history), "quirks": describe_quirks(history),
               # what the player turned down, and the targets that tuned themselves
               "learned": learning.brief(memory),
               "tuned": [f"{c['key']}={c['value']} (from {c['default']}: {c['why']})"
                         for c in calibrate.describe(memory, PLANNER_CONFIG)] + calibrate.evidence(memory)[:2],
               # the fort's memory: trends, notable places, the latest of its story
               "memory": memstore.brief(memory)}
    dctx, design_est, design_brief = None, 0, None
    if design_ask:
        dctx = planner_design.design_ctx(state, memory, kinds=build.get("level_kinds"))
        dctx["ask"] = design_ask
        design_brief = planner_design.design_brief(dctx)
        from strategist import DESIGN_INSTRUCTIONS
        from tokens import design_ok
        design_est = (int((len(DESIGN_INSTRUCTIONS[design_ask]) + len(design_brief)) / CHARS_PER_TOKEN)
                      + DESIGN_ANSWER_TOKENS[design_ask])
        e = dctx.get("landmark") or {}
        drawings = 2 if design_ask == "blueprint" and not int(e.get("tries") or 0) else 1
        ok_d, why_d = design_ok(bank, now, int(design_est * token_ratio(memory)), settings, drawings=drawings,
                                today=today)
        if not ok_d:
            # no call for design (rules stand in after the grace): tried again tomorrow
            _design_wait(memory, design_ask, now)
            out.say.append(f"AI design ({design_ask}) skipped: {why_d}")
            if reason == "design":
                out.journal = {"kind": "review_skipped", "reason": reason, "why": why_d,
                               "estimate": design_est}
                return out
            design_ask, dctx, design_est, design_brief = None, None, 0, None
    instr = instructions(sorted(recipes), sorted(tools), build, season_menu=season_due, design=design_ask)
    from planner import player_rules
    lockout = None
    try:      # (0.105.26) the visitor lockout after a heist or a visitor's killing (memory, not the report)
        from planner_visitors import heist_lockout
        last = heist_lockout(s, memory, PLANNER_CONFIG)
        if last:
            days = int(PLANNER_CONFIG.get("heist_lockout_days") or 0) - (now - last[0]) // TICKS_PER_DAY
            lockout = (f"VISITORS KEPT OUT after a heist or a visitor's killing ({len(memory.heists)} on record, "
                       f"last {(now - last[0]) // TICKS_PER_DAY} days ago): about {max(1, days)} more day(s)")
    except Exception:  # noqa: BLE001  (only words for the review)
        pass
    msg = review_message(state, reason, planner_notes, memory.recent_actions, memory.adjust,
                         memory.pending_events, culture, news=plan["news"],
                         proposals=proposals, steer=getattr(memory, "steer", None),
                         wants=getattr(memory, "strategist_wants", None), rules=player_rules(s), lockout=lockout,
                         design=design_brief)
    think = plan["thinking_events"] if important else plan["thinking_routine"]
    effort = {"model": plan["model_events"] if important else plan["model_routine"],
              "thinking": think, "answer_tokens": plan["answer_tokens"]}
    raw_estimate = (int((len(instr) + len(msg)) / CHARS_PER_TOKEN)
                    + min(EXPECTED_ANSWER_TOKENS, plan["answer_tokens"]) + think)
    ask_kw = {}
    if design_ask:
        # (D0) the answer's room for the design (the events model: design-track §8)
        raw_estimate += DESIGN_ANSWER_TOKENS[design_ask]
        ask_kw = {"answer_tokens": plan["answer_tokens"] + DESIGN_ANSWER_TOKENS[design_ask]}
        if reason == "design":
            effort["model"] = plan["model_events"]
    # (0.104.89) corrected by what the calls really cost (14.0's audit: about
    # twice the old estimate)
    estimate = int(raw_estimate * token_ratio(memory))
    ok, why = bank.can_spend(estimate, settings, is_event=important, today=today)
    if ok:      # (R29 W9) logs/ai-window.json's caps: the whole window, each game season
        ok, why = _window_ok(estimate, important)
    if not ok:
        if design_ask:
            _design_wait(memory, design_ask, now)
        if reason == "design":
            out.say.append(f"AI review ({reason}) skipped: {why}")
            out.journal = {"kind": "review_skipped", "reason": reason, "why": why, "estimate": estimate}
            return out
        # Try again tomorrow (game time) rather than every cycle.
        if not important:
            bank.last_routine_tick = now - routine_interval_ticks(plan) + TICKS_PER_DAY
        else:       # (0.105.33, B5) the event review too: tried again tomorrow, not every cycle
            for k in memory.pending_kinds:
                if isinstance(k, dict):
                    k["retry_at"] = now + TICKS_PER_DAY
        if season_due:
            season_mod.wait(memory, now)        # the season's decision: tried again in a week, not every cycle
        out.say.append(f"AI review ({reason}) skipped: {why}")
        out.journal = {"kind": "review_skipped", "reason": reason, "why": why, "estimate": estimate}
        return out

    # Mark it as done before asking, so a failure doesn't cause a retry storm.
    if important:
        bank.event_reviews.append(now)
    elif reason != "design":          # (D0) a design call keeps the routine schedule as it was
        bank.last_routine_tick = now
    try:
        reply = backend.ask(instr, msg, important=important, effort=effort, **ask_kw)
    except Exception as e:  # noqa: BLE001 - any connection problem: log it, carry on with the planner
        bo = note_failure(memory, now, e)
        wait = (f" Not asked again for {bo['wait_days']} game day(s) (failure {bo['fails']} in a row"
                + (", a rate or usage limit" if bo["rate_limited"] else "") + ").")
        if design_ask:
            _design_failed(memory, design_ask, now, f"the call failed ({type(e).__name__})")
        if reason == "design":
            out.say.append(f"AI review ({reason}) failed: {type(e).__name__}: {_scrub(e)[:200]}" + wait)
            out.journal = {"kind": "review_failed", "reason": reason, "error": f"{type(e).__name__}: {_scrub(e)}"[:500],
                           "backoff": dict(bo)}
            return out
        if not important:
            bank.last_routine_tick = now - routine_interval_ticks(plan) + TICKS_PER_DAY
        if season_due:
            season_mod.wait(memory, now)
        out.say.append(f"AI review ({reason}) failed: {type(e).__name__}: {_scrub(e)[:200]}" + wait)
        out.journal = {"kind": "review_failed", "reason": reason, "error": f"{type(e).__name__}: {_scrub(e)}"[:500],
                       "backoff": dict(bo)}
        return out

    cleared = note_success(memory)
    used = reply.budget_tokens
    bank.spend(used, now, reason, today=today)
    learn_token_ratio(memory, used, raw_estimate)
    if not design_ask:              # (r4 k3, B3) a design call's room is not a review's cost
        learn_plan_ratio(bank, used, settings, important)
    try:
        answer = check_answer(reply.text, recipes, tools, my_orders, build,
                              shown=shown_rules(proposals, memory.recent_actions),
                              seen=seen_actions(proposals, memory.recent_actions),
                              **({"design_ctx": dctx} if dctx else {}))
    except Exception as e:  # noqa: BLE001  (r4 k2, B5) never: check_answer reads each part on its own
        from strategist import Answer
        answer = Answer(rejected=[f"the reply could not be checked ({type(e).__name__}): nothing used"])
    design_said = []
    if design_ask:
        # (D0) counted to the design share: the whole call, or its design part
        bank.add_design(used if reason == "design" else int(used * design_est / max(1, raw_estimate)), now)
        design_said = _apply_design(memory, answer, design_ask, now)
    # (0.104.89) its raises and holds of the planner's rules, and what it wants to see
    # ((r4 k5) in advice-only mode said, not kept; the sections it asks for are
    # only words for its next review, so those are kept)
    steer_lines = steer_words(answer.steer) if shadow else apply_steer(memory, answer.steer, now)
    memory.strategist_wants = list(answer.want)

    actions = []
    for a in answer.actions:
        # (0.97) the Rules tab's level switches, the Maintain goal and Mining
        # -100 hold for the strategist's levels as for the planner's
        why = level_refused(s, a.get("kind")) if a["type"] == "start_project" else None
        if why:
            answer.rejected.append(f"start_project {a.get('kind')}: {why}")
            continue
        if a["type"] == "set_style":
            # The style lives with the overseer (and is copied into the save);
            # nothing in the game changes now.
            if shadow:
                actions.append(a)
                continue
            if not memory.culture:
                memory.culture = new_history()
            apply_style(memory.culture, {k: v for k, v in a.items() if k != "type"}, traits)
            actions.append(a)
            continue
        if a["type"] == "start_project":
            a = dict(a, style=layout_style(profile_from(traits, memory.culture or new_history())))
            # (0.105.29) the fort's layout customs, whoever proposes. Only these:
            # the strategist chose its own level, and its placement is not the
            # plan's (planner.plan's customs_pass, the planner's own levels'
            # placement customs, does not run over these; left so by design)
            lc = customs.layout_customs(traits, a.get("kind"))
            if lc:
                a["style"]["customs"], a["customs"] = lc, sorted(lc)
        if a["type"] == "civ_alert" and not a["on"] and s.get("civ_alert") and not memory.ai_alert_raised:
            answer.rejected.append("civ_alert off: the player raised this alert; the AI won't lower it")
            continue
        # (r4 k4, B6/B7) marked as the strategist's: its work orders are tagged
        # its own in the bridge (and it cancels only those); its levels are
        # held in a crisis or in recovery (hold_classes.step_class)
        if a["type"] in STRATEGIST_MARKED:
            a = dict(a, by="strategist")
        actions.append(a)
        if shadow:
            continue          # (r4 k5) journaled as what it would propose, never proposed
        # A new level from the strategist shares the planner's building limits.
        rule = "build" if a["type"] == "start_project" else "strategist"
        out.proposals.append(Proposal(rule, a, f"strategist: {answer.note or 'no reason given'}",
                                      1, a["type"] == "work_order"))
    if not shadow:
        memory.adjust.update(answer.adjust)
        if isinstance(memory.adjust_at, dict):            # (0.97.1) each lasts a season from now
            memory.adjust_at.update({k: now for k in answer.adjust})
    season_said = []
    if season_due and shadow:
        # (r4 k5) what it would choose, said and journaled; asked again next season
        if not isinstance(memory.culture, dict):
            memory.culture = {}
        memory.culture["shadow_season"] = season_key
        if answer.season is not None:
            season_said = [f"would choose {answer.season.get('choice')}"
                           + (f" ({answer.season['name']})" if answer.season.get("name") else "")]
    elif season_due:
        if answer.season is None:
            # nothing chosen: the fort keeps to its ways; asked again next season
            answer.season = {"choice": "keep", "why": "no character decision in the reply"}
        season_said = season_mod.apply(answer.season, state, memory, memory.adjust)
        line = answer.season.get("line")
        chronicle.add(memory, state, "season", line or "; ".join(season_said))
    if reason != "design":            # (D0) the events wait for the next real review
        memory.pending_events = []
        memory.pending_kinds = []

    out.say.append(f"AI review ({reason}, {reply.model}, thinking {plan['effort_word'].lower()}"
                   + (", ADVICE ONLY: nothing applied" if shadow else "")
                   + f"): {used:,} tokens, {int(bank.balance):,} left. {answer.note}")
    for line in season_said:
        out.say.append(f"  Season: {line}" + (f" ({answer.season['why']})" if answer.season.get("why") else ""))
    if season_due and answer.season and answer.season.get("line"):
        out.say.append(f"  {'Chronicle it would write' if shadow else 'Chronicle'}: {answer.season['line']}")
    if answer.adjust:
        out.say.append(f"  AI {'would adjust' if shadow else 'adjusted'} the planner: {answer.adjust}")
    for line in steer_lines:
        out.say.append(f"  AI {'would steer' if shadow else 'steers'}: {line}")
    if shadow:
        for a in actions:
            out.say.append(f"  AI would do: {_action_words(a)}")
    for line in design_said:
        out.say.append(f"  AI design: {line}")
    for r in answer.rejected:
        out.say.append(f"  AI suggestion thrown out: {r}")
    # (r4 k3) the review's tokens on its own line, for a digest summing them per
    # fort per day ("fort" and the real "time" come with every journal line):
    # tokens_in (all input, cached or not), tokens_out, tokens (what the bank
    # was charged), the model, the backend, this fort folder, the real day
    out.journal = {"kind": "review", "reason": reason, "model": reply.model, "tokens": used,
                   "tokens_in": int(reply.input_tokens or 0) + int(reply.cache_write_tokens or 0)
                   + int(reply.cache_read_tokens or 0),
                   "tokens_out": int(reply.output_tokens or 0),
                   "backend": str(getattr(backend, "name", "") or type(backend).__name__),
                   "folder": tokens_mod.FORT_LABEL or None,
                   "real_day": (today or _date.today()).isoformat(),
                   "pc_today": tokens_mod.pc_used_today(today or _date.today()) if tokens_mod.DAY_FILE else None,
                   "usage": {"in": reply.input_tokens, "out": reply.output_tokens,
                             "cache_write": reply.cache_write_tokens, "cache_read": reply.cache_read_tokens},
                   "note": answer.note, "adjust": answer.adjust, "actions": actions,
                   "steer": answer.steer, "want": answer.want,
                   "season": answer.season if season_due else None,
                   "rejected": answer.rejected, "bank_left": int(bank.balance)}
    if cleared:
        out.journal["backoff_cleared"] = cleared
        out.say.append(f"  AI connection back after {cleared['fails']} failed call(s)")
    if shadow:
        # (r4 k5) advice only: everything above is what it WOULD do; nothing was applied
        out.journal.update({"shadow": True, "applied": False,
                            "verdict": {"accepted": len(actions) + len(answer.steer) + len(answer.adjust)
                                        + (1 if answer.season else 0), "refused": len(answer.rejected)},
                            "reply": (reply.text or "")[:SHADOW_REPLY_CHARS]})
    if design_ask:
        out.journal["design"] = {"ask": design_ask, "language": answer.design is not None,
                                 "blueprint": answer.blueprint is not None,
                                 "reasons": [planner_design.reason_text(x) for x in answer.blueprint_reasons]}
    return out


def _scrub(e) -> str:
    """(r4 W3) Error text with any API key removed (backends.scrub)."""
    try:
        from backends import scrub
        return scrub(e)
    except Exception:  # noqa: BLE001
        return "(error text withheld)"


def backoff_active(memory, now: int) -> dict | None:
    """(r4 W2) The back-off record while it still runs (any AI call waits), else None."""
    bo = backoff_state(memory)
    u = bo.get("until")
    return bo if isinstance(u, int) and bo.get("fails") and now < u else None


def backoff_state(memory) -> dict:
    """(r4 k2, B8) The back-off record ({} when the last call worked)."""
    bo = getattr(memory, "ai_backoff", None)
    return bo if isinstance(bo, dict) else {}


def note_failure(memory, now: int, e: BaseException) -> dict:
    """(r4 k2, B8) A failed call: counted, and the next try waits first_days,
    doubling with each failure in a row up to max_days; a rate or usage limit
    waits at least limit_days."""
    from backends import is_rate_limit
    cfg = PLANNER_CONFIG
    first = max(1, int(cfg.get("r4k2_backoff_first_days", 2) or 1))
    most = max(first, int(cfg.get("r4k2_backoff_max_days", 28) or first))
    prev = backoff_state(memory)
    fails = int(prev.get("fails") or 0) + 1 if isinstance(prev.get("fails"), int) else 1
    limited = is_rate_limit(e)
    wait = min(most, first * 2 ** min(fails - 1, 20))
    if limited:
        wait = max(wait, min(most, int(cfg.get("r4k2_backoff_limit_days", 7) or 0)))
    overage = getattr(e, "overage", False) is True
    if overage:
        wait = most          # (r4 merge) extra usage in play: off for the longest wait; the player looks
    bo = {"fails": fails, "wait_days": wait, "until": now + wait * TICKS_PER_DAY, "since": prev.get("since", now),
          "rate_limited": limited, "overage": overage, "error": f"{type(e).__name__}: {_scrub(e)}"[:200]}
    memory.ai_backoff = bo
    return bo


def note_success(memory) -> dict | None:
    """(r4 k2, B8) A call that worked ends the back-off; returns what it was."""
    bo = backoff_state(memory)
    memory.ai_backoff = {}
    return {"fails": bo["fails"], "since": bo.get("since")} if bo.get("fails") else None


def _action_words(a: dict) -> str:
    """(r4 k5) One checked action in words for the log (its style dict left out)."""
    return " ".join(f"{k}={v}" for k, v in a.items() if k not in ("style",))


def _landmark_project_ids(s: dict) -> set:
    """(D0) The project ids of the report's landmarks (every level of one)."""
    out = set()
    for e in _d(s.get("landmarks")).get("list") or []:
        if isinstance(e, dict):
            out |= {i for i in (e.get("project_ids") or []) if isinstance(i, int)}
    return out


def _design_wait(memory, ask: str, now: int) -> None:
    """(D0) No call this time (budget): asked again a day later, no try counted."""
    rec = planner_design.record_of(memory)
    if ask == "language" and rec is not None and isinstance(rec.get("ask"), dict):
        rec["ask"]["last"] = now
    elif ask == "blueprint":
        e = planner_design.active_landmark(memory)
        if e is not None:
            e["asked_last"] = now


def _design_failed(memory, ask: str, now: int, why: str) -> None:
    if ask == "language":
        planner_design.note_ai_language(memory, None, [why], now)
    else:
        planner_design.note_ai_blueprint(memory, None, [{"words": why}], now)


def _apply_design(memory, answer, ask: str, now: int) -> list[str]:
    """(D0) a.design stored by the AI (design.store); a.blueprint kept in
    atlas.landmarks.drawn for the planner (never sent from here)."""
    said = []
    if ask == "language":
        why = [r[len("design: "):] for r in answer.rejected if r.startswith("design: ")]
        planner_design.note_ai_language(memory, answer.design, why, now)
        if answer.design:
            said.append("the fort's language written by the AI"
                        + (f" ({len(why)} field(s) dropped)" if why else ""))
    elif ask == "blueprint":
        planner_design.note_ai_blueprint(memory, answer.blueprint, answer.blueprint_reasons, now)
        if answer.blueprint:
            said.append(f"a drawing for site {answer.blueprint['site']}: {answer.blueprint['name']}")
        else:
            said.append("the drawing was refused: "
                        + "; ".join(planner_design.reason_text(x) for x in answer.blueprint_reasons[:3]))
    return said


def hold_review_proposals(state: dict, memory, proposals: list, notes: list, cfg=None) -> list:
    """(r4 k4, audit A7 B7) The review's proposals through the same crisis and
    recovery holds as the planner's (plan() runs crisis.apply and
    planner_recovery.recovery_apply over its own before the review's are put
    in front): its expansion steps wait (said in `notes`), the rest go. Fails
    closed: a hold that cannot be checked keeps only the survival and defence
    steps."""
    import crisis
    import hold_classes
    from planner_recovery import recovery_apply
    cfg = PLANNER_CONFIG if cfg is None else cfg
    props = list(proposals or [])
    if not props:
        return props
    try:
        why = _d(getattr(memory, "crisis", None)).get("why")
        if why:
            props = crisis.apply(props, why, notes, cfg)
        props = recovery_apply(props, memory, notes)
        return props
    except Exception as e:  # noqa: BLE001  (fails closed: expansion waits)
        kept = []
        for p in props:
            try:
                if hold_classes.step_class(p) != hold_classes.EXPANSION:
                    kept.append(p)
            except Exception:  # noqa: BLE001
                pass
        notes.append(f"strategist: the crisis/recovery check failed ({type(e).__name__}); "
                     f"{len(props) - len(kept)} expansion step(s) wait")
        return kept
