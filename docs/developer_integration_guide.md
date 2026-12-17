# Sauti portal integration guide

Adding Sauti to a portal takes **one token endpoint** in the portal backend and **one script tag** in the frontend. The portal's existing connection to Business Central (BC) does not change.

## How it fits together

Sauti is an AI assistant that opens as a side panel inside the portal. Users ask in English or Kiswahili, and Sauti reads BC through its own connection.

```
 User ──► Portal ──────────────────────────► Business Central
            │  signed token + chat panel            ▲
            ▼                                       │
          Sauti ────────────────────────────────────┘
```

1. The user logs in to the portal as usual.
2. The Sauti panel asks the portal for a token.
3. The portal backend signs a token saying who the user is and what role they have.
4. Sauti checks the token, reads BC directly, and answers in the panel.

The portal never sends BC data or BC passwords to Sauti. Anything that would change BC waits for the user to confirm it.

## Before you start

Sauti must be running and already connected to BC. Ask the Sauti owner for these:

| You need | Value for local development |
| --- | --- |
| Sauti URL | `http://localhost:8765` |
| Portal ID | `greencom-business-portal` |
| Signing secret | Sent privately. Never put it in Git or in frontend code. |
| Allowed portal address | `http://localhost:5173` (already registered) |

The code below is for the Green Com portal: Django REST Framework backend, React and Vite frontend. For another stack, follow the [token rules](#token-rules).

A different portal ID or address must first be added to `PORTALS` in `backend/apps/core/management/commands/seed_sauti.py`, followed by `manage.py seed_sauti`.

## Step 1: Add the secret to the portal backend

Install the token library in the portal backend's virtual environment:

```bash
pip install PyJWT
```

Add the secret to the portal backend's `.env` file, which must be ignored by Git:

```bash
SAUTI_SIGNING_SECRET=paste-the-secret-here
```

If Sauti is on the same machine, this command, run in Sauti's `backend` folder, writes it for you:

```powershell
.\.venv\Scripts\python manage.py export_portal_secret greencom-business-portal "<path to portal backend>\.env"
```

Then add to `config/settings.py`:

```python
SAUTI_PORTAL_SLUG = "greencom-business-portal"
SAUTI_SIGNING_SECRET = env("SAUTI_SIGNING_SECRET", default="")
```

## Step 2: Create the token endpoint

Create `portal/sauti_token.py`:

```python
import time

import jwt
from django.conf import settings
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .roles import ADMIN, FINANCE, HR, INVENTORY, user_roles

# Portal roles -> Sauti roles. First match wins; anyone else is a plain EMPLOYEE.
ROLE_MAP = [(ADMIN, "ADMIN"), (FINANCE, "FINANCE_MANAGER"), (HR, "HR_MANAGER"), (INVENTORY, "PROCUREMENT_OFFICER")]


class SautiToken(APIView):
    """Signs WHO the logged-in user is. Sauti trusts only this, never what the user types."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        roles = user_roles(request.user)
        profile = getattr(request.user, "portal_profile", None)
        now = int(time.time())
        claims = {
            "portal": settings.SAUTI_PORTAL_SLUG,
            "sub": str(request.user.pk),
            "username": request.user.get_username(),
            "role": next((s for r, s in ROLE_MAP if r in roles), "EMPLOYEE"),
            "bc_employee_no": profile.employee_no if profile and profile.employee_no else "",
            "lang": "",
            "iat": now,
            "exp": now + 600,  # 10 minutes
        }
        return Response({"token": jwt.encode(claims, settings.SAUTI_SIGNING_SECRET, algorithm="HS256")})
```

In `portal/urls.py`, add the import `from . import sauti_token` and this line inside `urlpatterns`:

```python
path("sauti/token/", sauti_token.SautiToken.as_view()),
```

### Token rules

The endpoint returns `{"token": "<JWT>"}`, signed with HS256, to logged-in users only.

| Claim | Required | Value |
| --- | --- | --- |
| `portal` | Yes | The portal ID |
| `sub` | Yes | The user's unique ID, as text |
| `role` | Yes | `ADMIN`, `FINANCE_MANAGER`, `ACCOUNTANT`, `PROCUREMENT_OFFICER`, `HR_MANAGER` or `EMPLOYEE` |
| `exp` | Yes | Expiry time, at most 15 minutes ahead (use 10) |
| `username` | No | The user's login name |
| `bc_employee_no` | No | Their BC employee number, needed for their own HR records |
| `lang` | No | Starting reply language; leave empty |

## Step 3: Add the chat panel

In `frontend/src/App.jsx`, add this inside `App()`, after the `useEffect` that calls `api.me()`:

```jsx
useEffect(() => {
  if (!user) return; // only after login
  const s = document.createElement("script");
  s.src = "http://localhost:8765/widget/loader.js";
  s.dataset.portal = "greencom-business-portal";
  s.dataset.tokenUrl = "/api/sauti/token/";
  s.dataset.sautiUrl = "http://localhost:8765";
  s.async = true;
  document.body.appendChild(s);
  return () => {
    s.remove();
    document.getElementById("sauti-root")?.remove();
  };
}, [user]);
```

The loader adds a round **S** button at the bottom right, which opens the panel. It fetches the token with the user's session cookie.

For a portal without React, put the script tag directly on pages shown after login:

```html
<script src="http://localhost:8765/widget/loader.js"
        data-portal="greencom-business-portal"
        data-token-url="/api/sauti/token/"
        data-sauti-url="http://localhost:8765" async></script>
```

## Step 4: Run and test

Start each in its own terminal:

1. Sauti, from the Sauti folder: `.\scripts\start_sauti.ps1`. It also starts the AI server, which needs the owner's Azure and Tailscale access.
2. Portal backend: `python manage.py runserver 8010`
3. Portal frontend: `npm run dev`

Open `http://localhost:5173`, log in, and check:

- [ ] The **S** button appears after login
- [ ] The panel opens without a sign-in error
- [ ] A finance user asking "Show me unpaid customers" gets a table
- [ ] An employee asking the same is refused
- [ ] The button disappears after logout

Replies can take a minute or more, because the AI model runs on a server without a GPU. The panel had not been tested in a browser when this guide was written (December 2026), so report any display problems to the Sauti owner.

## Troubleshooting

| What you see | Likely cause and fix |
| --- | --- |
| No **S** button | The script did not load. Check Sauti is running at `http://localhost:8765/api/v1/health`. |
| "not signed in" | The token endpoint failed. Check the URL is `/api/sauti/token/` and the user is logged in. |
| "Unknown portal" | The portal ID does not match the one registered in Sauti. |
| "Invalid token" | The secret in the portal `.env` is wrong. Copy it again and restart the backend. |
| "Unknown role" | The `role` claim is not one of the six listed in the token rules. |
| Blocked origin (403) or blank panel | The portal address differs from the registered one. `localhost` and `127.0.0.1` count as different. |

## Security rules

- The signing secret stays in the portal backend only.
- The role comes from the portal's own user records, never from anything the user typed.
- BC is never exposed to the internet.

## Going to production

Sauti currently runs only on a development laptop. Before real users, it needs:

- A server with an HTTPS address that users' browsers can reach, with private access to BC
- That address in place of `http://localhost:8765` in the script
- The portal's real address registered as an allowed origin
- Debug mode off, and a dedicated BC service account instead of a personal login
