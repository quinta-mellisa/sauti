"""Tool registry + the single gate every tool call passes through (permission check -> run -> audit)."""
from dataclasses import dataclass, field
from typing import Callable

from bc.errors import BCError

from apps.audit.models import AuditLog
from apps.approvals.models import PendingAction
from apps.core.models import READ_ANY, WRITE_ANY, Mode, RolePermission

REGISTRY: dict = {}


@dataclass
class Tool:
    name: str
    agent: str                  # FINANCE | PROCUREMENT | HR
    description: str            # clear English: the model reads this to choose the tool
    fn: Callable
    kind: str = "read"          # read | write (write = prepares a request; a human must approve it)
    risk: str = "low"
    own_records_only: bool = False
    parameters: dict = field(default_factory=lambda: {"type": "object", "properties": {}})

    def spec(self):
        """Ollama/OpenAI-style function spec for tool calling."""
        return {"type": "function", "function": {"name": self.name, "description": self.description,
                                                 "parameters": self.parameters}}


def tool(name, agent, description, kind="read", risk="low", own_records_only=False, **props):
    """Decorator. props: parameter name -> (json type, description); all optional for the model."""
    params = {"type": "object", "properties": {k: {"type": t, "description": d} for k, (t, d) in props.items()}}

    def wrap(fn):
        REGISTRY[name] = Tool(name, agent, description, fn, kind, risk, own_records_only, params)
        return fn
    return wrap


def tools_for(agent: str):
    return [t for t in REGISTRY.values() if t.agent == agent]


def permission_mode(ctx, t: Tool) -> str:
    """A specific row for the tool beats the wildcard; no row at all means DENY."""
    wildcard = WRITE_ANY if t.kind == "write" else READ_ANY
    rows = {r.tool: r.mode for r in RolePermission.objects.filter(
        portal__slug=ctx.portal, role=ctx.role, agent=t.agent, tool__in=[t.name, wildcard])}
    return rows.get(t.name) or rows.get(wildcard) or Mode.DENY


def _audit(ctx, name, args, outcome, detail=""):
    AuditLog.objects.create(portal=ctx.portal, user_ref=ctx.user_ref, role=ctx.role, tool=name,
                            arguments=args, outcome=outcome, detail=detail[:300])


def call_tool(ctx, name: str, args: dict = None) -> dict:
    """Run one tool for one user. Always returns a dict with ok True/False; never raises for expected failures."""
    args = args or {}
    t = REGISTRY.get(name)
    if t is None:
        return {"ok": False, "error": "unknown_tool"}
    if permission_mode(ctx, t) == Mode.DENY:
        _audit(ctx, name, args, "denied", f"role {ctx.role} may not use {name}")
        return {"ok": False, "error": "not_permitted",
                "detail": f"Your role ({ctx.role}) is not allowed to use this."}
    allowed = t.parameters["properties"]
    clean = {k: v for k, v in args.items() if k in allowed}  # drop anything the model invented
    if t.own_records_only and not ctx.employee_no:
        return {"ok": False, "error": "no_employee_number", "detail": "Your account has no BC employee number."}
    try:
        result = t.fn(ctx, **clean)
    except BCError as exc:
        _audit(ctx, name, clean, "error", str(exc))
        return {"ok": False, "error": "bc_unavailable", "detail": str(exc)}
    except (ValueError, TypeError) as exc:
        _audit(ctx, name, clean, "error", str(exc))
        return {"ok": False, "error": "bad_request", "detail": str(exc)}
    if t.kind == "write" and result.get("ok", True) and "proposal" in result:
        # Sauti never writes to BC itself: store the proposal and wait for a human to confirm.
        pa = PendingAction.objects.create(portal=ctx.portal, user_ref=ctx.user_ref, role=ctx.role, tool=name,
                                          payload=result["proposal"], summary=result["summary"][:300],
                                          display=result.get("display", {}))
        _audit(ctx, name, clean, "pending_approval", f"PendingAction #{pa.pk}")
        return {"ok": True, "status": "pending_approval", "pending_action_id": pa.pk,
                "summary": result["summary"], "proposal": result["proposal"]}
    _audit(ctx, name, clean, "ok")
    return {"ok": True, **result}
