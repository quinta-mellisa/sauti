"""Router: intent.module + the user's role -> which specialist agent may handle it (or a refusal)."""
from apps.core.models import Mode, RolePermission
from apps.nlu.catalog import CATALOG


def agent_for(ctx, intent: dict):
    """Returns (agent_name, None) when allowed, (None, module) when the role may not use that module,
    (None, None) when the request is not a business-module request."""
    module = intent["module"]
    if module == "NONE":
        return None, None
    allowed = RolePermission.objects.filter(portal__slug=ctx.portal, role=ctx.role, agent=module).exclude(mode=Mode.DENY)
    # A role needs at least one non-denied row for the agent.
    return (module, None) if allowed.exists() else (None, module)


def first_tool(intent: dict):
    return CATALOG[intent["intent"]][1]
