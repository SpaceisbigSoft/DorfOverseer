"""How the strategist reaches Claude. Two backends, same interface:

  api           Claude API key (in .env). Uses prompt caching. With a Max plan,
                the key's Console organization can be linked to the plan's
                monthly API credits, so nothing extra is spent.
  subscription  Your Pro/Max sign-in, through the Claude Agent SDK
                (pip install claude-agent-sdk; sign in once with `claude`).
                Uses your plan's normal usage limits. Personal use only:
                Anthropic doesn't allow sharing claude.ai sign-in in programs
                given to other people.

Both run with NO tools: the model can only answer in text. Its answer is then
checked by strategist.check_answer() before anything reaches the game.

config.json keys (all optional):
  "strategist_backend": "subscription" (the default) | "api"
      (r4 k2, B9) an API key is used ONLY when this says "api": a key in the
      environment or .env never switches reviews to paid calls by itself. The
      old "auto" means "subscription" now.
  "strategist_model": model for routine reviews  (api: "claude-haiku-5-5", subscription: "haiku")
  "strategist_model_events": model for event reviews (api: "claude-sonnet-5-5", subscription: "sonnet")
  "strategist_model_top": the largest model, for event reviews at Very long thinking
                          (api: "claude-opus-5-5", subscription: "opus")

Which of the three a review uses, and how long it may think, comes from the
panel's How long slider (tokens.ai_plan): ask(..., effort={"model": "small" |
"large" | "top", "thinking": tokens (0 = off), "answer_tokens": n}).
"""

from __future__ import annotations

import asyncio
import os
import re
from dataclasses import dataclass

from dfhack import PROJECT_ROOT, read_config

MAX_ANSWER_TOKENS = 1200
SANDBOX = PROJECT_ROOT / "logs" / "strategist-sandbox"   # empty folder: no project files visible


@dataclass
class Reply:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    model: str = ""

    @property
    def budget_tokens(self) -> int:
        """What a review costs against the token bank. Cache reads are billed at a
        small fraction of normal input (5-10% on current models), so they count 10%."""
        return int(self.input_tokens + self.output_tokens + self.cache_write_tokens
                   + 0.1 * self.cache_read_tokens)


class BackendUnavailable(RuntimeError):
    pass


class RateLimited(RuntimeError):
    """(r4 k2, B8) The service said no for now (a rate or usage limit): the
    review backs off (note_failure below) rather than asking every game day.
    (r4 merge) overage=True: pay-as-you-go extra usage was in play; the longest wait."""
    rate_limited = True

    def __init__(self, *args, overage: bool = False):
        super().__init__(*args)
        self.overage = overage


class PaidSignIn(RuntimeError):
    """(0.109.2) Claude Code on this PC would bill an API key (a Console sign-in, a key helper): the
    subscription backend asks nothing that way. The player spends no extra money."""
    paid_key = True


def is_rate_limit(e: BaseException) -> bool:
    """A refusal for a rate or usage limit, from either backend (never raises)."""
    try:
        if getattr(e, "rate_limited", False) or type(e).__name__ in ("RateLimitError", "RateLimited"):
            return True
        if getattr(e, "status_code", None) == 429:
            return True
        words = str(e).lower()
        return "rate limit" in words or "rate_limit" in words or "usage limit" in words or " 429" in words
    except Exception:  # noqa: BLE001
        return False


ASK_TIMEOUT_S = 480   # (0.104.81) seconds a strategist call may take (the keeper restarts a 600 s silence)


def _config() -> dict:
    return read_config()


_KEY_RX = re.compile(r"sk-ant-[A-Za-z0-9_\-]+")


def scrub(text) -> str:
    """(r4 W3) Any error text before it is said, journaled or saved: an API key
    (the sk-ant- shape, and the configured key itself) replaced by [key removed]."""
    t = str(text)
    t = _KEY_RX.sub("[key removed]", t)
    try:
        k = load_api_key()
        if k and len(k) >= 8:
            t = t.replace(k, "[key removed]")
    except Exception:  # noqa: BLE001
        pass
    return t


def load_api_key() -> str | None:
    """From the environment or the project's .env file. Never printed or logged."""
    if (os.environ.get("ANTHROPIC_API_KEY") or "").strip():
        return os.environ["ANTHROPIC_API_KEY"].strip().strip('"').strip("'") or None   # (r4 W3) a stray \r
    env = PROJECT_ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("ANTHROPIC_API_KEY="):
                value = line.split("=", 1)[1].strip().strip('"').strip("'")
                return value or None
    return None


# --- API key backend -------------------------------------------------------------

class ApiBackend:
    name = "api"

    def __init__(self, cfg: dict):
        try:
            import anthropic
        except ImportError as e:
            raise BackendUnavailable("the anthropic package isn't installed (pip install anthropic)") from e
        key = load_api_key()
        if not key:
            raise BackendUnavailable("no ANTHROPIC_API_KEY in .env or the environment")
        # (0.104.81) a call may not outlast the keeper's 10-minute heartbeat check
        self.client = anthropic.Anthropic(api_key=key, timeout=ASK_TIMEOUT_S, max_retries=1)
        self.model = cfg.get("strategist_model", "claude-haiku-5-5")
        self.model_events = cfg.get("strategist_model_events", "claude-sonnet-5-5")
        self.model_top = cfg.get("strategist_model_top", "claude-opus-5-5")

    def ask(self, instructions: str, message: str, important: bool = False, effort: dict | None = None,
            answer_tokens: int | None = None) -> Reply:
        model, thinking, answer = pick(self, important, effort)
        if answer_tokens:                 # (D0) the answer size per call (a blueprint: 2,500)
            answer = int(answer_tokens)
        body, max_tokens = thinking_params(model, thinking, answer)
        extra = {"extra_body": body} if body else {}
        resp = self.client.messages.create(
            model=model,
            max_tokens=max_tokens,
            # The fixed instructions are cached for an hour: later reviews read
            # them at a fraction of the normal price.
            system=[{"type": "text", "text": instructions,
                     "cache_control": {"type": "ephemeral", "ttl": "1h"}}],
            messages=[{"role": "user", "content": message}],
            **extra,
        )
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        u = resp.usage
        return Reply(text=text, model=model,
                     input_tokens=u.input_tokens or 0, output_tokens=u.output_tokens or 0,
                     cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
                     cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0)


def pick(backend, important: bool, effort: dict | None) -> tuple[str, int, int]:
    """(model, thinking tokens, answer tokens) for one review. Without an
    effort (an older caller): small model for routine, large for events."""
    if not effort:
        return (backend.model_events if important else backend.model), 0, MAX_ANSWER_TOKENS
    model = {"small": backend.model, "large": backend.model_events,
             "top": backend.model_top}.get(effort.get("model"), backend.model)
    thinking = int(effort.get("thinking") or 0)
    return model, (thinking if thinking >= 1024 else 0), int(effort.get("answer_tokens") or MAX_ANSWER_TOKENS)


ADAPTIVE_HEADROOM = 2048   # (0.105.26) output room for a model's own thinking above the answer


def _generation(model: str) -> tuple:
    """(major, minor) from a model id ("claude-haiku-5-5" -> (5, 5),
    "claude-3-5-haiku-20241022" -> (3, 5), "claude-sonnet-4-20250514" -> (4, 0));
    () when it names none (an alias such as "haiku")."""
    nums = [int(x) for x in str(model).split("-") if x.isdigit() and len(x) <= 2]
    return tuple((nums + [0])[:2]) if nums else ()


def thinking_params(model: str, thinking: int, answer: int) -> tuple[dict, int]:
    """(0.105.26) The thinking request and max_tokens for one call. Models
    before 4.6 take the manual {"type": "enabled", "budget_tokens"}; from 4.6
    on the API wants adaptive thinking steered by effort (manual thinking is
    refused on the newest models, and Opus 5.5 thinks always): there, no
    thinking asked means effort "low", and the answer gets headroom so the
    model's own thinking can't eat it."""
    gen = _generation(model)
    if gen and gen < (4, 6):
        if thinking:
            return {"thinking": {"type": "enabled", "budget_tokens": thinking}}, answer + thinking
        return {}, answer
    effort = "low" if not thinking else "medium" if thinking < 3000 else "high"
    body = {"output_config": {"effort": effort}}
    if thinking:
        body["thinking"] = {"type": "adaptive"}
    return body, answer + max(thinking, ADAPTIVE_HEADROOM)


def _options(cls, extra, **kw):
    """ClaudeAgentOptions, with thinking and the newer options this SDK
    version knows: each optional group in `extra` is kept if it's accepted
    (an older SDK refuses an unknown option with a TypeError).
    (0.105.33, B5) A group may be a tuple of alternatives, tried in order
    (the newer option first). Groups are listed least important first: a
    refused one is dropped on its own, so a later one the SDK does know (the
    `tools=[]` lock) is never lost with it."""
    groups = []
    for g in (extra if isinstance(extra, list) else [extra]):
        alts = [a for a in (g if isinstance(g, tuple) else (g,)) if a]
        if alts:
            groups.append(alts)

    def build(choice):
        merged = {k: v for alts, i in zip(groups, choice) if i is not None for k, v in alts[i].items()}
        return cls(**kw, **merged)

    choice = [0] * len(groups)
    while True:
        try:
            return build(choice)
        except TypeError:
            pass
        # which one group is refused: change it alone (next alternative, then none)
        for n in range(len(groups)):
            if choice[n] is None:
                continue
            nxt = choice[n] + 1 if choice[n] + 1 < len(groups[n]) else None
            trial = choice[:n] + [nxt] + choice[n + 1:]
            try:
                return build(trial)
            except TypeError:
                continue
        # more than one refused: step the least important that's left, and go on
        live = [n for n in range(len(groups)) if choice[n] is not None]
        if not live:
            return build(choice)     # (the base options themselves: let its TypeError through)
        n = live[0]
        choice[n] = choice[n] + 1 if choice[n] + 1 < len(groups[n]) else None


# --- Subscription backend (Claude Agent SDK) -----------------------------------------

class SubscriptionBackend:
    name = "subscription"

    def __init__(self, cfg: dict):
        try:
            import claude_agent_sdk  # noqa: F401
        except ImportError as e:
            raise BackendUnavailable(
                "the Claude Agent SDK isn't installed (pip install claude-agent-sdk)") from e
        # An API key in the environment would take priority over the subscription
        # sign-in. Remove it from THIS program's environment so the plan is used.
        # (0.109.2) So would a cloud's billing or a gateway: ruler_call.paid_name.
        from ruler_call import paid_name
        for key in [k for k in os.environ if paid_name(k)]:
            os.environ.pop(key, None)
        SANDBOX.mkdir(parents=True, exist_ok=True)
        self.model = cfg.get("strategist_model", "haiku")
        self.model_events = cfg.get("strategist_model_events", "sonnet")
        self.model_top = cfg.get("strategist_model_top", "opus")

    def ask(self, instructions: str, message: str, important: bool = False, effort: dict | None = None,
            answer_tokens: int | None = None) -> Reply:
        # (D0) answer_tokens: the SDK has no answer cap (see _ask); taken for the same interface
        # (0.104.81) cut off before the keeper's 10-minute heartbeat check
        return asyncio.run(asyncio.wait_for(self._ask(instructions, message, important, effort), ASK_TIMEOUT_S))

    async def _ask(self, instructions: str, message: str, important: bool, effort: dict | None) -> Reply:
        from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

        model, thinking, _answer = pick(self, important, effort)
        # (0.105.33, B5) the same effort as the API path (low with no thinking);
        # `thinking` replaces the deprecated max_thinking_tokens, which stays as
        # the fallback for an older SDK. (The answer cap has no SDK option.)
        level = "low" if not thinking else "medium" if thinking < 3000 else "high"
        # (0.100, security pass) no tools at all: tools=[] is the SDK's own
        # switch for "no built-in tools" (the "*" rule is kept as a second
        # lock for an older SDK). No settings files either: the user's
        # settings may hold allow rules or hooks that run commands.
        # (each group is dropped on its own if the SDK refuses it, least
        # important first: `tools` is kept by any SDK that knows it)
        groups = [{"effort": level},
                  ({"thinking": {"type": "adaptive"} if thinking else {"type": "disabled"}},
                   {"max_thinking_tokens": thinking} if thinking else {}),
                  {"tools": []}]
        options = _options(ClaudeAgentOptions, groups,
            system_prompt=instructions,   # replaces Claude Code's coding prompt
            disallowed_tools=["*"],       # no tools of any kind: text answers only
            max_turns=1,
            permission_mode="dontAsk",
            setting_sources=[],           # no user, project or local settings
            cwd=str(SANDBOX),             # an empty folder: no project files or CLAUDE.md
            mcp_servers={},
            strict_mcp_config=True,       # and no MCP servers
            model=model,
        )
        try:
            await _signed_in(options)     # (before the prompt: the first message below comes when it is already on its way)
        except Exception as e:
            e.unsent = True               # (0.117: ruler_call gives the reservation back)
            raise
        result, limited = None, None
        said = query(prompt=message, options=options)
        try:
            async for msg in said:
                if isinstance(msg, ResultMessage):
                    result = msg
                elif _paid_key(msg):
                    raise PaidSignIn("Claude Code on this PC is signed in with a paid API key, not with the subscription: "
                                     "call dropped. Run `claude`, type /login and choose the claude.ai account")
                elif _overage_event(msg):
                    # (r4 merge) pay-as-you-go "extra usage" would be (or is being) used: the player
                    # spends no extra money, so the call is dropped at once and the AI stays off
                    raise RateLimited("the subscription would use pay-as-you-go extra usage: call dropped, "
                                      "the AI stays off (the player spends no extra money)", overage=True)
                elif _rate_limit_event(msg):
                    limited = msg       # (r4 k2, B8) the SDK's RateLimitEvent: the plan's limit is reached
        finally:
            await said.aclose()           # the program is ended now, not when Python gets to it
        if result is None:
            if limited is not None:
                raise RateLimited("the subscription's usage limit is reached (rate-limit event)")
            raise RuntimeError("no answer from Claude")
        if getattr(result, "is_error", False):
            status = getattr(result, "api_error_status", None)
            text = f"Claude returned an error: {getattr(result, 'result', '')}"[:300]
            if status == 429 or limited is not None:
                raise RateLimited(text)
            failed = RuntimeError(text)
            failed.status = status        # (0.117)
            raise failed
        u = result.usage or {}
        return Reply(text=result.result or "", model=model,
                     input_tokens=u.get("input_tokens", 0) or 0,
                     output_tokens=u.get("output_tokens", 0) or 0,
                     cache_write_tokens=u.get("cache_creation_input_tokens", 0) or 0,
                     cache_read_tokens=u.get("cache_read_input_tokens", 0) or 0)


async def _signed_in(options):
    """(0.109.2) Who would pay, asked of Claude Code before anything is sent to the model (its answer to the first
    handshake; no tokens). Seen with the real program and a made-up service: its first message comes with the prompt
    already on its way, so a call dropped there was already billed. Only a claude.ai plan's sign-in goes on; an answer
    that names none, or that has another form than today's, stops the call. Returns that answer (0.112: it also lists the
    plan's models, ruler_ready.offered)."""
    try:
        from claude_agent_sdk import ClaudeSDKClient
    except ImportError as e:
        raise BackendUnavailable("the Claude Agent SDK is too old to say who pays (pip install -U claude-agent-sdk)") from e
    async with ClaudeSDKClient(options) as c:
        info = await c.get_server_info()
    why = _who_pays(info.get("account") if isinstance(info, dict) else None)
    if why == "not signed in":
        raise RuntimeError("not logged in to claude.ai: run `claude` and type /login")
    if why:
        raise PaidSignIn(f"Claude Code on this PC would not use the subscription ({why}): nothing was asked. "
                         "Run `claude`, type /login and choose the claude.ai account")
    return info


def _who_pays(account) -> str:
    """"" for a claude.ai plan; else why not, in words that name no key."""
    if not isinstance(account, dict) or not account:
        return "it doesn't say who pays"
    provider, plan, token = (account.get(k) for k in ("apiProvider", "subscriptionType", "tokenSource"))
    if provider not in (None, "", "firstParty"):
        return f"another service: {str(provider)[:20]}"
    if account.get("apiKeySource") not in (None, "", "none", "oauth"):
        return "a paid API key"
    if token not in (None, "", "none"):
        return "" if token == "claude.ai" or str(token).startswith("CLAUDE_CODE_OAUTH_TOKEN") else "a paid key or gateway"
    if isinstance(plan, str) and plan.strip():
        return "an API account" if "api" in plan.casefold() else ""
    return "not signed in" if token == "none" else "it doesn't say who pays"


def _paid_key(msg) -> bool:
    """(0.109.2) The session's first message says where its API key came from: "none" with the claude.ai
    sign-in; "/login managed key" (a Console sign-in, stored outside the environment), "apiKeyHelper" or a
    key's name are paid use. Older versions don't say."""
    if type(msg).__name__ != "SystemMessage" or getattr(msg, "subtype", None) != "init":
        return False
    data = getattr(msg, "data", None)
    source = data.get("apiKeySource") if isinstance(data, dict) else None
    return source not in (None, "", "none", "oauth")


def _info_get(info, k):
    v = getattr(info, k, None)
    if v is None and isinstance(info, dict):
        v = info.get(k)
    return v


def _overage_event(msg) -> bool:
    """(r4 merge) A RateLimitEvent saying pay-as-you-go "extra usage" is in play: the
    window that applies is the overage one, or the plan's limit is reached and overage
    is allowed (the answer would be billed as extra usage). Any doubt counts as in play."""
    if type(msg).__name__ != "RateLimitEvent":
        return False
    info = getattr(msg, "rate_limit_info", None) or getattr(msg, "info", None) or msg
    raw = _info_get(info, "raw") if not isinstance(info, dict) else info
    raw = raw if isinstance(raw, dict) else {}
    kind = _info_get(info, "rate_limit_type") or raw.get("rateLimitType")
    status = _info_get(info, "status") or raw.get("status")
    over = _info_get(info, "overage_status") or raw.get("overageStatus")
    if kind == "overage" or raw.get("isUsingOverage") is True or raw.get("overageInUse") is True:
        return True
    return status == "rejected" and over in ("allowed", "allowed_warning")


def _rate_limit_event(msg) -> bool:
    """(r4 k2, B8) A rate-limit message from the SDK (RateLimitEvent, by name:
    an older SDK has no such class). Only a 'rejected' status, or none given,
    counts: an 'allowed_warning' is a warning, the answer still comes."""
    if type(msg).__name__ != "RateLimitEvent":
        return False
    info = getattr(msg, "rate_limit_info", None) or getattr(msg, "info", None) or msg
    status = getattr(info, "status", None)
    if status is None and isinstance(info, dict):
        status = info.get("status")
    return status in (None, "rejected")


# --- Choosing ---------------------------------------------------------------------------

DEFAULT_BACKEND = "subscription"   # (r4 k2, B9) never the API unless config.json says "api"


def get_backend():
    """The configured backend: "subscription" unless config.json says "api".
    (r4 k2, B9) "auto" used to try an API key first (one in the environment
    turned reviews into paid calls); it now means the subscription."""
    cfg = _config()
    choice = cfg.get("strategist_backend") or DEFAULT_BACKEND
    order = {"api": [ApiBackend], "subscription": [SubscriptionBackend],
             "auto": [SubscriptionBackend]}.get(choice) if isinstance(choice, str) else None
    if order is None:
        raise BackendUnavailable(f'strategist_backend must be "subscription" or "api", not {str(choice)[:40]!r}')
    problems = []
    for cls in order:
        try:
            return cls(cfg)
        except BackendUnavailable as e:
            problems.append(f"{cls.name}: {e}")
    raise BackendUnavailable("; ".join(problems))


# --- a failing connection: every AI call waits (the reviews, the chronicle; memory.ai_backoff) ---

def safe_error(e) -> str:
    """(r4 W3) Error text with any API key removed (scrub)."""
    try:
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
    from planner import PLANNER_CONFIG, TICKS_PER_DAY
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
          "rate_limited": limited, "overage": overage, "error": f"{type(e).__name__}: {safe_error(e)}"[:200]}
    memory.ai_backoff = bo
    return bo


def note_success(memory) -> dict | None:
    """(r4 k2, B8) A call that worked ends the back-off; returns what it was."""
    bo = backoff_state(memory)
    memory.ai_backoff = {}
    return {"fails": bo["fails"], "since": bo.get("since")} if bo.get("fails") else None
