from urllib.parse import urlsplit

from django import forms

from apps.core.models import Agent

from . import connection


class ConnectionForm(forms.Form):
    BC_BASE_URL = forms.CharField(label="Sauti API address", help_text="Ends in /api/greencom/sauti/v1.0")
    BC_STANDARD_API_URL = forms.CharField(label="Standard API address", help_text="Ends in /api/v2.0")
    BC_COMPANY_NAME = forms.CharField(label="Company name")
    BC_LOCAL_CURRENCY = forms.CharField(label="Local currency", max_length=5, help_text="e.g. GBP or KES")
    BC_AUTH_MODE = forms.ChoiceField(label="Sign-in method", choices=[
        ("sspi", "Windows login (this computer)"), ("basic", "Username and web service key"),
        ("oauth", "Microsoft Entra ID (cloud BC)")])
    BC_USERNAME = forms.CharField(label="Username", required=False)
    BC_PASSWORD = forms.CharField(label="Web service key", required=False, widget=forms.PasswordInput)
    BC_TENANT_ID = forms.CharField(label="Tenant ID", required=False)
    BC_CLIENT_ID = forms.CharField(label="Client ID", required=False)
    BC_CLIENT_SECRET = forms.CharField(label="Client secret", required=False, widget=forms.PasswordInput)

    def clean(self):
        data = super().clean()
        saved = connection.current()
        mode, url = data.get("BC_AUTH_MODE"), data.get("BC_BASE_URL", "")
        for name in ("BC_BASE_URL", "BC_STANDARD_API_URL"):
            if data.get(name) and not data[name].startswith(("http://", "https://")):
                self.add_error(name, "Must start with http:// or https://")
        if mode != "sspi" and url.startswith("http://"):
            self.add_error("BC_BASE_URL", "This sign-in method sends a secret, so the address must use https://")
        # A blank secret keeps the saved one, but only for the same server: never send it somewhere new.
        same_server = url.rstrip("/") == saved["BC_BASE_URL"].rstrip("/")
        for name in connection.SECRET_KEYS:
            if not data.get(name) and same_server:
                data[name] = saved[name]
        needed = {"basic": ["BC_USERNAME", "BC_PASSWORD"],
                  "oauth": ["BC_TENANT_ID", "BC_CLIENT_ID", "BC_CLIENT_SECRET"]}.get(mode, [])
        for name in needed:
            if not data.get(name):
                self.add_error(name, "Required for this sign-in method.")
        return data


def clean_origin(text: str) -> str:
    """'http://localhost:3000/login' -> 'http://localhost:3000'. Raises if it is not a web address."""
    parts = urlsplit(text.strip())
    if parts.scheme not in ("http", "https") or not parts.netloc or any(c in parts.netloc for c in " *;,'\"@"):
        raise forms.ValidationError(f"'{text}' is not a web address like https://portal.example.com")
    return f"{parts.scheme}://{parts.netloc.lower()}"


class PortalForm(forms.Form):
    name = forms.CharField(label="Portal name", max_length=120)
    allowed_origins = forms.CharField(label="Portal address", widget=forms.Textarea(attrs={"rows": 2}),
                                      help_text="Where users open the portal, e.g. http://localhost:3000. One per line.")
    enabled_agents = forms.MultipleChoiceField(label="What Sauti may help with", choices=Agent.choices,
                                               widget=forms.CheckboxSelectMultiple, initial=[a for a, _ in Agent.choices])
    theme_colour = forms.RegexField(label="Panel colour", regex=r"^#[0-9a-fA-F]{6}$", initial="#0f6cbd",
                                    widget=forms.TextInput(attrs={"type": "color"}))

    def clean_allowed_origins(self):
        lines = [l for l in self.cleaned_data["allowed_origins"].splitlines() if l.strip()]
        return "\n".join(dict.fromkeys(clean_origin(l) for l in lines))
