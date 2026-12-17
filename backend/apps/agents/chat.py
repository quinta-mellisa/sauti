"""Orchestrator: one user message in -> understand -> language rules -> route -> specialist agent -> reply."""
import time

from apps.audit.service import record_usage
from apps.core.models import Portal, ReplyLanguage, UserPreference
from apps.approvals import service as approvals
from apps.approvals.cards import render
from apps.approvals.models import PendingAction
from apps.approvals.words import classify
from apps.llm.providers import AIServerUnavailable, OllamaProvider
from apps.nlu.service import (LANGUAGE_BUTTONS, LANGUAGE_QUESTION, resolve_reply_language, should_ask_language,
                              understand)
from apps.tools.registry import call_tool  # noqa: F401  (re-exported for callers)

from .loop import run_agent
from .messages import msg
from .router import agent_for


def get_preference(ctx) -> UserPreference:
    """Load or create the user's preference; the token's 'lang' claim sets the initial default."""
    portal = Portal.objects.get(slug=ctx.portal)
    pref, created = UserPreference.objects.get_or_create(portal=portal, user_ref=ctx.user_ref)
    if created and ctx.lang in ("sw", "en"):
        pref.reply_language = ReplyLanguage.SW if ctx.lang == "sw" else ReplyLanguage.EN
        pref.explicitly_set = True
        pref.save()
    return pref


def save_language(pref, choice: str):
    pref.reply_language = choice
    pref.explicitly_set = True
    pref.save()


def handle_message(ctx, text: str, provider: OllamaProvider = None, on_step=None, intent: dict = None, via: str = "typed") -> dict:
    """Handle one message and record a UsageEvent for the value page."""
    started = time.perf_counter()
    result = _handle(ctx, text, provider, on_step, intent, via)
    record_usage(ctx, result, time.perf_counter() - started)
    return result


def _handle(ctx, text, provider, on_step, intent, via):
    """Returns {type: reply|ask_language, reply, tables, steps, pending_action, language, intent}."""
    provider = provider or OllamaProvider()
    pref = get_preference(ctx)
    waiting = approvals.pending_for(ctx)
    if waiting:                                  # a task is paused for approval: this message is the answer
        return answer_pending(ctx, waiting, text, via)
    try:
        intent = intent or understand(text, provider)[0]
    except AIServerUnavailable:
        return {"type": "reply", "reply": msg("ai_down", "en") + " / " + msg("ai_down", "sw"), "tables": [], "steps": []}
    except ValueError:
        return {"type": "reply", "reply": msg("unclear", "en"), "tables": [], "steps": []}
    lang = resolve_reply_language(pref.reply_language, intent["language"])
    base = {"type": "reply", "tables": [], "steps": [], "pending_action": None, "language": lang, "intent": intent}

    if intent["intent"] == "set_reply_language":            # changing the preference never needs an agent
        choice = intent["entities"]["language"]
        save_language(pref, choice)
        new_lang = resolve_reply_language(choice, intent["language"])
        name = {"SW": "Kiswahili", "EN": "English"}.get(choice) or {"sw": "lugha unayoandika", "en": "the language you write in"}[new_lang]
        return {**base, "language": new_lang, "reply": msg("language_set", new_lang, language=name)}

    if should_ask_language(pref.explicitly_set, intent["language"]):   # ask once, then continue this request
        return {**base, "type": "ask_language", "reply": LANGUAGE_QUESTION, "buttons": LANGUAGE_BUTTONS,
                "original_text": text}

    if intent["intent"] == "greeting":                      # small talk needs no agent and no model call
        return {**base, "reply": msg("greeting", lang)}

    agent, denied_module = agent_for(ctx, intent)
    if denied_module:
        return {**base, "reply": msg("not_allowed", lang, role=ctx.role, module=denied_module)}
    if agent is None or intent["needs_clarification"]:
        return {**base, "reply": intent["clarification_question"] or msg("unclear", lang)}

    try:
        out = run_agent(ctx, agent, intent["normalized_english"] or text, lang, provider, on_step, quick_reports=True)
    except AIServerUnavailable:
        return {**base, "reply": msg("ai_down", lang)}
    if out["pending_action"]:                    # deterministic approval card in the reply language
        pa = PendingAction.objects.get(pk=out["pending_action"]["id"])
        pa.summary = (render(pa.tool, pa.display, lang) or pa.summary)[:300]
        pa.language, pa.original_request = lang, text[:500]
        pa.save()
        out["pending_action"]["summary"] = pa.summary
        out["reply"] = msg("pending", lang, summary=pa.summary)
        return {**base, "reply": out["reply"], "tables": out["tables"], "steps": out["steps"],
                "pending_action": {**out["pending_action"], "expires_at": pa.expires_at.isoformat()}}
    if out["error"] == "too_many_steps":
        out["reply"] = msg("too_long", lang)
    return {**base, "reply": out["reply"], "tables": out["tables"], "steps": out["steps"],
            "pending_action": out["pending_action"]}


def answer_language_choice(ctx, choice: str, original_text: str, provider=None, on_step=None) -> dict:
    """The user pressed [Kiswahili] / [English] / [Match how I write]: save it and carry on with the original request."""
    save_language(get_preference(ctx), choice)
    return handle_message(ctx, original_text, provider, on_step)


def answer_pending(ctx, pa, text: str, via: str = "typed") -> dict:
    """Yes/no words are matched in code. 'No' always wins; anything unclear asks again."""
    lang = pa.language
    base = {"type": "reply", "tables": [], "steps": [], "pending_action": None, "language": lang}
    verdict = classify(text)
    if verdict == "unclear":
        return {**base, "reply": msg("confirm_again", lang, summary=pa.summary),
                "pending_action": {"id": pa.id, "summary": pa.summary}}
    return decision_reply(ctx, pa.id, verdict == "yes", via, text, lang, base)


def decision_reply(ctx, pa_id, approve, via, text, lang, base=None):
    """Used for typed/spoken words and for the Confirm/Cancel buttons alike."""
    base = base or {"type": "reply", "tables": [], "steps": [], "pending_action": None, "language": lang}
    out = approvals.decide(ctx, pa_id, approve, via, text)
    pa = PendingAction.objects.get(pk=pa_id)
    if out.get("error", "").startswith("already_") or pa.status == "EXPIRED":
        return {**base, "reply": msg("expired", lang)}
    if not out["ok"] and out.get("status") != "FAILED":
        return {**base, "reply": msg("failed", lang, error=out.get("error", ""))}
    if out["status"] == "CANCELLED":
        return {**base, "reply": msg("cancelled", lang, summary=pa.summary)}
    if out["status"] == "FAILED":
        return {**base, "reply": msg("failed", lang, error=out["result"].get("error", ""))}
    return {**base, "reply": msg("approved", lang, summary=pa.summary), "action_result": out["result"],
            "steps": [{"label": pa.tool, "status": "done"}]}
