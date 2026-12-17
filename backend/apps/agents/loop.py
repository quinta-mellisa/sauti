"""Specialist agent loop: decide -> call tool -> observe, at most MAX_STEPS, one retry for a failing tool."""
import datetime
import json
import re

from apps.core.models import Mode
from apps.llm.providers import OllamaProvider, Role
from apps.tools.registry import call_tool, permission_mode, tools_for

from . import quick

MAX_STEPS = 6
LANG_NAME = {"sw": "Kiswahili", "en": "English"}

AGENT_PROMPTS = {
    "FINANCE": "You are Sauti's Finance specialist for Business Central: receivables, payments, vendor balances.",
    "PROCUREMENT": "You are Sauti's Procurement specialist for Business Central: stock, vendors, purchase orders, requisitions.",
    "HR": "You are Sauti's HR specialist for Business Central: employees and leave.",
}


def system_prompt(agent: str, reply_lang: str) -> str:
    return (f"{AGENT_PROMPTS[agent]}\n"
            f"Today is {datetime.date.today():%Y-%m-%d}. Think in English. Use the tools to get facts.\n"
            "Rules:\n- Never invent numbers, names or codes; use only what tools return.\n"
            "- If a tool says needs_clarification, ask the user which option they mean and stop.\n"
            "- You can only PREPARE requests; a human approves them. Never say something was posted or paid.\n"
            "- Tables from tools are shown to the user separately, so summarise briefly instead of repeating every row.\n"
            f"- Write your FINAL answer in {LANG_NAME[reply_lang]}. Keep it short. "
            "Never translate customer/vendor names, document numbers, item codes, amounts or currency codes.")


def visible_tools(ctx, agent):
    """The model only sees tools this role may use."""
    return [t for t in tools_for(agent) if permission_mode(ctx, t) != Mode.DENY]


def _numbers(text: str) -> set:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*\.?\d*", text)}


def numbers_grounded(reply: str, results: list) -> bool:
    """Guard against invented numbers: every number in the reply must appear in a tool result (or the question)."""
    source = _numbers(json.dumps(results, default=str))
    # accept rounded forms too (1500.0 -> 1500)
    source |= {n.rstrip("0").rstrip(".") for n in source if "." in n}
    return all(n.rstrip("0").rstrip(".") in source or n in source or len(n) <= 1 for n in _numbers(reply))


def run_agent(ctx, agent: str, request_english: str, reply_lang: str, provider: OllamaProvider = None, on_step=None,
              quick_reports: bool = False):
    """Returns {reply, steps, tables, pending_action, error}. on_step(dict) is called live for the UI checklist."""
    provider = provider or OllamaProvider()
    tools = visible_tools(ctx, agent)
    specs = [t.spec() for t in tools]
    messages = [{"role": "system", "content": system_prompt(agent, reply_lang)},
                {"role": "user", "content": request_english}]
    steps, tables, results, pending = [], [], [], None

    def step(entry):
        steps.append(entry)
        if on_step:
            on_step(entry)

    for turn in range(MAX_STEPS):
        res = provider.chat(messages, role=Role.AGENT, tools=specs)
        if not res.tool_calls:
            reply = res.content.strip()
            if reply and not numbers_grounded(reply, results + [request_english]):
                step({"label": "check numbers", "status": "failed"})
                reply = " ".join(r.get("summary", "") for r in results if isinstance(r, dict) and r.get("summary"))
            return {"reply": reply, "steps": steps, "tables": tables, "pending_action": pending, "error": None}
        messages.append({"role": "assistant", "content": res.content,
                         "tool_calls": [{"function": {"name": c["name"], "arguments": c["arguments"]}} for c in res.tool_calls]})
        for call in res.tool_calls:
            if call["name"] not in {t.name for t in tools}:   # the model asked for a tool it may not see
                out = {"ok": False, "error": "unknown_tool"}
            else:
                step({"label": call["name"], "status": "running"})
                out = call_tool(ctx, call["name"], call["arguments"])
                if not out["ok"] and out.get("error") == "bc_unavailable":   # retry a failing tool once
                    out = call_tool(ctx, call["name"], call["arguments"])
                step({"label": call["name"], "status": "done" if out["ok"] else "failed"})
            results.append(out)
            if out.get("rows"):
                tables.append({"tool": call["name"], "rows": out["rows"], "currency": out.get("currency")})
            if out.get("status") == "pending_approval":
                pending = {"id": out["pending_action_id"], "summary": out["summary"]}
            messages.append({"role": "tool", "tool_name": call["name"], "content": json.dumps(out, default=str)[:6000]})
        # One list tool, chosen straight away, that fully answers the question: no need to wait for the model again.
        if quick_reports and turn == 0 and len(res.tool_calls) == 1:
            reply = quick.answer(request_english, res.tool_calls[0]["name"], results[-1], reply_lang)
            if reply:
                return {"reply": reply, "steps": steps, "tables": tables, "pending_action": pending, "error": None}
    return {"reply": "", "steps": steps, "tables": tables, "pending_action": pending, "error": "too_many_steps"}
