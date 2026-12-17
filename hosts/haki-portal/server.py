"""Haki Client Services Portal: a tiny second HOST page (made-up name, own colours, no real branding).

It has its OWN login and its OWN token endpoint, only to show that Sauti plugs into any portal with one script tag.
Python standard library + PyJWT only.   Run:  python server.py      then open http://localhost:5174
"""
import http.cookies
import http.server
import json
import os
import secrets
import time
from pathlib import Path

import jwt

HERE = Path(__file__).parent
PORT = int(os.environ.get("PORT", "5174"))
SAUTI_URL = os.environ.get("SAUTI_URL", "http://localhost:8765")
PORTAL_SLUG = "haki-client-portal"


def load_env():
    f = HERE / ".env"
    for line in (f.read_text().splitlines() if f.exists() else []):
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


load_env()
SECRET = os.environ.get("SAUTI_SIGNING_SECRET", "")

# Demo accounts. Passwords are generated on first start into users.local.json (git-ignored) - none are stored in code.
USERS_FILE = HERE / "users.local.json"
PROFILES = {"wanjiru": ("FINANCE_MANAGER", "E0010", "sw"), "otieno": ("HR_MANAGER", "E0030", "en"), "client1": ("EMPLOYEE", "E0060", "")}


def users():
    if not USERS_FILE.exists():
        data = {u: secrets.token_urlsafe(9) for u in PROFILES}
        USERS_FILE.write_text(json.dumps(data, indent=2))
        print("Demo logins created (saved in users.local.json):")
        for u, p in data.items():
            print(f"  {u} / {p}   role {PROFILES[u][0]}")
    return json.loads(USERS_FILE.read_text())


SESSIONS = {}   # cookie -> username

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Haki Client Services Portal</title>
<style>body{margin:0;font-family:Georgia,serif;background:#fbf6ee;color:#3b2a14}header{background:#7a3e00;color:#fff;padding:14px 24px}
main{padding:24px;max-width:760px}.card{background:#fff;border:1px solid #e4d5bd;padding:16px;margin:12px 0;border-radius:4px}
form{max-width:320px;margin:60px auto;background:#fff;padding:24px;border:1px solid #e4d5bd}input,button{display:block;width:100%;margin:8px 0;padding:8px}
button{background:#7a3e00;color:#fff;border:0}</style></head><body>__BODY__</body></html>"""
LOGIN = """<form method="post" action="/login"><h2>Haki Client Services</h2><input name="username" placeholder="Username" autofocus>
<input name="password" type="password" placeholder="Password"><button>Sign in</button>__ERR__</form>"""
HOME = """<header><strong>Haki Client Services Portal</strong> &nbsp; (demo) &nbsp; <small>__USER__ (__ROLE__)</small>
 &nbsp; <a style="color:#fff" href="/logout">Sign out</a></header>
<main><div class="card"><h3>Client matters</h3><p>This is a demonstration page. It is not a real court or Judiciary system.</p></div>
<div id="assistant-slot"></div></main>
<script src="__SAUTI__/widget/loader.js" data-portal="__SLUG__" data-token-url="/api/sauti-token" data-sauti-url="__SAUTI__" async></script>"""


class Handler(http.server.BaseHTTPRequestHandler):
    def user(self):
        c = http.cookies.SimpleCookie(self.headers.get("Cookie", ""))
        return SESSIONS.get(c["sid"].value) if "sid" in c else None

    def send(self, code, body, ctype="text/html; charset=utf-8", headers=()):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = self.user()
        if self.path == "/api/sauti-token":
            if not u or not SECRET:
                return self.send(401, json.dumps({"error": "not signed in"}), "application/json")
            role, emp, lang = PROFILES[u]
            now = int(time.time())
            claims = {"portal": PORTAL_SLUG, "sub": f"haki:{u}", "username": u, "role": role, "bc_employee_no": emp,
                      "lang": lang, "iat": now, "exp": now + 600}       # 10 minutes
            return self.send(200, json.dumps({"token": jwt.encode(claims, SECRET, algorithm="HS256")}), "application/json")
        if self.path == "/logout":
            return self.send(302, "", headers=[("Location", "/"), ("Set-Cookie", "sid=; Max-Age=0; Path=/")])
        if u:
            return self.send(200, PAGE.replace("__BODY__", HOME).replace("__USER__", u).replace("__ROLE__", PROFILES[u][0])
                             .replace("__SAUTI__", SAUTI_URL).replace("__SLUG__", PORTAL_SLUG))
        self.send(200, PAGE.replace("__BODY__", LOGIN.replace("__ERR__", "")))

    def do_POST(self):
        if self.path != "/login":
            return self.send(404, "")
        form = dict(p.split("=", 1) for p in self.rfile.read(int(self.headers.get("Content-Length", 0))).decode().split("&") if "=" in p)
        from urllib.parse import unquote_plus
        name, pw = unquote_plus(form.get("username", "")), unquote_plus(form.get("password", ""))
        if name in PROFILES and secrets.compare_digest(users().get(name, ""), pw):
            sid = secrets.token_urlsafe(24)
            SESSIONS[sid] = name
            return self.send(302, "", headers=[("Location", "/"), ("Set-Cookie", f"sid={sid}; HttpOnly; SameSite=Lax; Path=/")])
        self.send(200, PAGE.replace("__BODY__", LOGIN.replace("__ERR__", "<p style='color:#a00'>Invalid username or password.</p>")))


if __name__ == "__main__":
    users()
    if not SECRET:
        print("WARNING: no SAUTI_SIGNING_SECRET. Run: manage.py export_portal_secret haki-client-portal hosts/haki-portal/.env")
    print(f"Haki Client Services Portal on http://localhost:{PORT}")
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
