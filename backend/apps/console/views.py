"""Console pages. Superusers only: whoever gets in here can read every portal's API key."""
import secrets
import time
from functools import wraps
from urllib.parse import urlencode

import jwt
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.views import LoginView, LogoutView
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_deny
from django.views.decorators.http import require_POST

from apps.core import health
from apps.core.management.commands.seed_sauti import MATRIX
from apps.core.models import Agent, Organization, Portal, RolePermission
from apps.core.tokens import ROLES

from . import connection, guide
from .forms import ConnectionForm, PortalForm


def admin_only(view):
    guarded = user_passes_test(lambda u: u.is_active and u.is_superuser, login_url="/console/login/")(view)
    return wraps(view)(never_cache(xframe_options_deny(guarded)))


login = xframe_options_deny(LoginView.as_view(template_name="console/login.html", next_page="/console/"))
logout = LogoutView.as_view(next_page="/console/login/")


@admin_only
def overview(request):
    checks = [("Business Central", health.check_bc()), ("AI server", health.check_ai()), ("Database", health.check_db())]
    return render(request, "console/overview.html",
                  {"checks": checks, "portals": Portal.objects.exclude(slug=CHAT_PORTAL).count(), "url": settings.SAUTI_PUBLIC_ORIGIN})


@admin_only
def business_central(request):
    if request.method == "POST":
        form = ConnectionForm(request.POST)
        if form.is_valid():
            values = {**connection.current(), **form.cleaned_data, "BC_COMPANY_ID": ""}
            try:
                connection.test(values)
            except Exception as exc:  # noqa: BLE001 - show BC's reason to the admin
                messages.error(request, f"Not saved. Could not read Business Central: {exc}")
            else:
                connection.save(values)
                messages.success(request, "Connected to Business Central and saved.")
                return redirect("/console/business-central/")
    else:
        form = ConnectionForm(initial=connection.current())
    return render(request, "console/business_central.html", {"form": form, "status": health.check_bc()})


def _apply_permissions(portal):
    """Give the portal the standard role rules for its enabled agents, and drop rules for disabled ones."""
    portal.permissions.exclude(agent__in=portal.enabled_agents).delete()
    for role, agent, tool, mode in MATRIX:
        if agent in portal.enabled_agents:
            RolePermission.objects.get_or_create(portal=portal, role=role, agent=agent, tool=tool, defaults={"mode": mode})


@admin_only
def portals(request):
    form = PortalForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        base = slugify(data["name"])[:40] or "portal"
        slug, n = base, 2
        while Portal.objects.filter(slug=slug).exists():
            slug, n = f"{base}-{n}", n + 1
        org, _ = Organization.objects.get_or_create(name=data["name"])
        portal = Portal.objects.create(organization=org, slug=slug, **data)
        _apply_permissions(portal)
        messages.success(request, "Portal added. Send its developer the guide, and the API key separately.")
        return redirect(f"/console/portals/{slug}/")
    return render(request, "console/portals.html",
                  {"form": form, "portals": Portal.objects.exclude(slug=CHAT_PORTAL).order_by("name")})


@admin_only
def portal_detail(request, slug):
    portal = get_object_or_404(Portal, slug=slug)
    initial = {"name": portal.name, "allowed_origins": portal.allowed_origins,
               "enabled_agents": portal.enabled_agents, "theme_colour": portal.theme_colour}
    form = PortalForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        for key, value in form.cleaned_data.items():
            setattr(portal, key, value)
        portal.save()
        _apply_permissions(portal)
        messages.success(request, "Saved.")
        return redirect(f"/console/portals/{slug}/")
    return render(request, "console/portal_detail.html",
                  {"portal": portal, "form": form, "url": settings.SAUTI_PUBLIC_ORIGIN, "guide": guide.build(portal)})


@admin_only
@require_POST
def new_key(request, slug):
    portal = get_object_or_404(Portal, slug=slug)
    portal.signing_secret = secrets.token_urlsafe(32)
    portal.save(update_fields=["signing_secret"])
    messages.success(request, "New API key created. The old one no longer works: update the portal.")
    return redirect(f"/console/portals/{slug}/")


@admin_only
@require_POST
def toggle(request, slug):
    portal = get_object_or_404(Portal, slug=slug)
    portal.enabled = not portal.enabled
    portal.save(update_fields=["enabled"])
    messages.success(request, f"{portal.name} is now {'connected' if portal.enabled else 'disconnected'}.")
    return redirect(f"/console/portals/{slug}/")


@admin_only
def download_guide(request, slug):
    portal = get_object_or_404(Portal, slug=slug)
    response = HttpResponse(guide.build(portal), content_type="text/markdown; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="sauti-integration-{portal.slug}.md"'
    return response


# ---- Sauti's own chat screen ------------------------------------------------
# The console behaves like any other host page: it is a built-in portal that signs a token for the logged-in admin,
# so the chat goes through exactly the same permission checks, approvals and audit log as a real portal.
CHAT_PORTAL = "sauti-console"


def _chat_portal(request):
    org, _ = Organization.objects.get_or_create(name="Sauti")
    portal, _ = Portal.objects.get_or_create(
        slug=CHAT_PORTAL, defaults={"organization": org, "name": "Sauti", "enabled_agents": [a for a, _ in Agent.choices]})
    here = f"{request.scheme}://{request.get_host()}"   # get_host() is already limited by ALLOWED_HOSTS
    origins = "\n".join(dict.fromkeys([settings.SAUTI_PUBLIC_ORIGIN, here]))
    if portal.allowed_origins != origins:
        portal.allowed_origins = origins
        portal.save(update_fields=["allowed_origins"])
    _apply_permissions(portal)
    return portal


def _chosen(request):
    role = request.GET.get("role", "")
    return (role if role in ROLES else "ADMIN"), request.GET.get("employee", "").strip()[:20]


@admin_only
def chat(request):
    portal = _chat_portal(request)
    role, employee = _chosen(request)
    return render(request, "console/chat.html",
                  {"portal": portal, "role": role, "employee": employee, "roles": sorted(ROLES),
                   "query": urlencode({"role": role, "employee": employee})})


@admin_only
def chat_token(request):
    portal = _chat_portal(request)
    role, employee = _chosen(request)
    now = int(time.time())
    claims = {"portal": portal.slug, "sub": f"console-{request.user.pk}", "username": request.user.get_username(),
              "role": role, "bc_employee_no": employee, "iat": now, "exp": now + 600}
    return JsonResponse({"token": jwt.encode(claims, portal.signing_secret, algorithm="HS256")})
