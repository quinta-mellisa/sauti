"""Core data: who the portals are and what each portal role may do."""
import secrets

from django.db import models


class Organization(models.Model):
    name = models.CharField(max_length=120, unique=True)

    def __str__(self):
        return self.name


class Agent(models.TextChoices):
    FINANCE = "FINANCE"
    PROCUREMENT = "PROCUREMENT"
    HR = "HR"


class Portal(models.Model):
    """A host portal that embeds Sauti. Each has its own secret for verifying tokens."""

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="portals")
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=120)
    # Used to verify the portal-signed token (HS256). Never shown outside the admin.
    signing_secret = models.CharField(max_length=128, default=secrets.token_urlsafe)
    # One origin per line; the widget only works when embedded from these.
    allowed_origins = models.TextField(blank=True, help_text="One origin per line, e.g. http://localhost:5173")
    theme_colour = models.CharField(max_length=7, default="#0f6cbd")
    logo = models.ImageField(upload_to="portal_logos/", blank=True)
    enabled_agents = models.JSONField(default=list, help_text='e.g. ["FINANCE","PROCUREMENT","HR"]')
    enabled = models.BooleanField(default=True)

    def origins(self):
        return [o.strip() for o in self.allowed_origins.splitlines() if o.strip()]

    def __str__(self):
        return self.slug


class Mode(models.TextChoices):
    ALLOW = "ALLOW"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    DENY = "DENY"


# Tool wildcards used in RolePermission.tool:
READ_ANY = "*"        # every read tool of the agent
WRITE_ANY = "@write"  # every write (prepare/draft) tool of the agent


class RolePermission(models.Model):
    """What a portal role may do with one agent's tools. Missing row = DENY."""

    portal = models.ForeignKey(Portal, on_delete=models.CASCADE, related_name="permissions")
    role = models.CharField(max_length=40)
    agent = models.CharField(max_length=20, choices=Agent.choices)
    tool = models.CharField(max_length=80, default=READ_ANY, help_text="Tool name, '*' (all reads) or '@write' (all writes)")
    mode = models.CharField(max_length=20, choices=Mode.choices, default=Mode.ALLOW)

    class Meta:
        unique_together = ("portal", "role", "agent", "tool")

    def __str__(self):
        return f"{self.role} / {self.agent} / {self.tool} = {self.mode}"


class ReplyLanguage(models.TextChoices):
    AUTO = "AUTO"
    SW = "SW"
    EN = "EN"


class UserPreference(models.Model):
    """Per-user reply language. user_ref comes from the verified token, never from user text."""

    portal = models.ForeignKey(Portal, on_delete=models.CASCADE)
    user_ref = models.CharField(max_length=120)
    reply_language = models.CharField(max_length=4, choices=ReplyLanguage.choices, default=ReplyLanguage.AUTO)
    # False until the user has actually chosen (or the token's "lang" set a default), so we ask only once.
    explicitly_set = models.BooleanField(default=False)
    set_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("portal", "user_ref")

    def __str__(self):
        return f"{self.user_ref}: {self.reply_language}"
