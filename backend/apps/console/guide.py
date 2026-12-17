"""The integration guide for one portal, filled in with its real address and ID. It never contains the API key."""
from django.conf import settings

TEMPLATE = """# Connect __NAME__ to Sauti

You need three things. The API key is sent to you separately.

| Setting | Value |
| --- | --- |
| Sauti address | __URL__ |
| Portal ID | __SLUG__ |
| API key | keep it in your backend's .env as SAUTI_API_KEY |

Sauti reads Business Central itself. Your portal does not send it any Business Central data.

## 1. Backend: add a token endpoint

Add GET /api/sauti-token, for logged-in users only. It returns {"token": "..."}: a JWT signed with the
API key (HS256) saying who the user is.

| Claim | Required | Value |
| --- | --- | --- |
| portal | yes | __SLUG__ |
| sub | yes | the user's ID, as text |
| role | yes | ADMIN, FINANCE_MANAGER, ACCOUNTANT, PROCUREMENT_OFFICER, HR_MANAGER or EMPLOYEE |
| exp | yes | expiry time, at most 15 minutes ahead (use 10) |
| username | no | the user's login name |
| bc_employee_no | no | their Business Central employee number, needed for their own HR records |

Take the role from your own user records, never from anything the user typed.

### Python (pip install PyJWT)

```python
import os, time, jwt

def sauti_token(user):  # call only for a logged-in user
    now = int(time.time())
    claims = {"portal": "__SLUG__", "sub": str(user.id), "username": user.username,
              "role": "EMPLOYEE",  # map your portal's role to one of the six above
              "bc_employee_no": "", "iat": now, "exp": now + 600}
    return {"token": jwt.encode(claims, os.environ["SAUTI_API_KEY"], algorithm="HS256")}
```

### Node.js (npm install jsonwebtoken)

```js
const jwt = require("jsonwebtoken");

app.get("/api/sauti-token", requireLogin, (req, res) => {
  const token = jwt.sign(
    { portal: "__SLUG__", sub: String(req.user.id), username: req.user.username,
      role: "EMPLOYEE", bc_employee_no: "" },   // map your portal's role
    process.env.SAUTI_API_KEY, { algorithm: "HS256", expiresIn: "10m" });
  res.json({ token });
});
```

## 2. Frontend: add one script tag

Put this on pages shown after login:

```html
<script src="__URL__/widget/loader.js"
        data-portal="__SLUG__"
        data-token-url="/api/sauti-token"
        data-sauti-url="__URL__" async></script>
```

A round S button appears at the bottom right and opens Sauti. The token is requested with the user's cookies.

## 3. Test

- The S button appears after login and the panel opens without an error.
- A finance user asking "Show me unpaid customers" gets a table.
- An employee asking the same is refused.

## If something is wrong

| Message | Fix |
| --- | --- |
| No S button | Check __URL__/widget/loader.js opens in your browser |
| not signed in | Your token endpoint failed or the user is logged out |
| Unknown portal | The portal claim must be __SLUG__ |
| Invalid token | The API key is wrong |
| Blank panel or 403 | Your portal must be opened at one of: __ORIGINS__ |

Never put the API key in frontend code or in Git.
"""


def build(portal) -> str:
    return (TEMPLATE.replace("__NAME__", portal.name).replace("__SLUG__", portal.slug)
            .replace("__URL__", settings.SAUTI_PUBLIC_ORIGIN)
            .replace("__ORIGINS__", ", ".join(portal.origins())))
