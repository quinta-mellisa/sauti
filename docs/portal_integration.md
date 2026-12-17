# Plugging Sauti into the Green Com portal (exact small changes)

Nothing in `Documents\portal demo` has been changed. Make these four edits yourself.

## 0. One-off: share the signing secret (never printed or pasted)
```powershell
cd C:\Users\HP\Documents\sauti\backend
.\.venv\Scripts\python manage.py export_portal_secret greencom-business-portal "C:\Users\HP\Documents\portal demo\backend\.env"
cd "C:\Users\HP\Documents\portal demo\backend"; .\.venv\Scripts\python -m pip install PyJWT
```

## 1. portal-backend: token endpoint
`backend/config/settings.py` (next to the other `env(...)` settings):
```python
SAUTI_PORTAL_SLUG = "greencom-business-portal"
SAUTI_SIGNING_SECRET = env("SAUTI_SIGNING_SECRET", default="")
```
New file `backend/portal/sauti_token.py`:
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
        claims = {"portal": settings.SAUTI_PORTAL_SLUG, "sub": str(request.user.pk), "username": request.user.get_username(),
                  "role": next((s for r, s in ROLE_MAP if r in roles), "EMPLOYEE"),
                  "bc_employee_no": profile.employee_no if profile and profile.employee_no else "",
                  "lang": "", "iat": now, "exp": now + 600}        # valid for 10 minutes
        return Response({"token": jwt.encode(claims, settings.SAUTI_SIGNING_SECRET, algorithm="HS256")})
```
`backend/portal/urls.py` add: `path("sauti/token/", sauti_token.SautiToken.as_view()),` (and `from . import sauti_token`).

## 2. portal-frontend: the slot and the one script tag
`frontend/src/App.jsx`: inside the final `return (<div className="app"> ... </div>)` add `<div id="assistant-slot" />` after `</main>`, and add this effect inside `App()` after the `useEffect` that calls `api.me()`:
```jsx
useEffect(() => {
  if (!user) return;                     // only after login
  const s = document.createElement("script");
  s.src = "http://localhost:8765/widget/loader.js";
  s.dataset.portal = "greencom-business-portal";
  s.dataset.tokenUrl = "/api/sauti/token/";
  s.dataset.sautiUrl = "http://localhost:8765";
  s.async = true;
  document.body.appendChild(s);
  return () => { s.remove(); document.getElementById("sauti-root")?.remove(); };
}, [user]);
```
Sauti must list `http://localhost:5173` in the portal's allowed origins (the seed does this).

## 3. Run both
```powershell
.\scripts\ai_server.ps1 start
cd backend; .\.venv\Scripts\daphne -b 127.0.0.1 -p 8765 sauti.asgi:application      # Sauti (HTTP + WebSocket)
cd "..\..\portal demo\backend"; python manage.py runserver 8010                          # portal backend
cd "..\frontend"; npm run dev                                                           # portal on :5173
```

## Haki Client Services Portal (the second host)
```powershell
cd C:\Users\HP\Documents\sauti\backend
.\.venv\Scripts\python manage.py export_portal_secret haki-client-portal ..\hosts\haki-portal\.env
cd ..\hosts\haki-portal; ..\..\backend\.venv\Scripts\python server.py      # prints demo logins once; open http://localhost:5174
```
It has its own login (`/login`), its own token endpoint (`/api/sauti-token`), different colours, and Sauti only enables the
Finance and HR agents for it (no Procurement).
