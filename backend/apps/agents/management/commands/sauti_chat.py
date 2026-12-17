"""Try Sauti from the terminal:  python manage.py sauti_chat --role ACCOUNTANT --user brian --employee KEN-E002 --text "..."

Without --text it starts an interactive chat. Identity comes from these flags (standing in for the portal token).
"""
from django.core.management.base import BaseCommand

from apps.agents.chat import answer_language_choice, handle_message
from apps.tools.context import UserContext


class Command(BaseCommand):
    help = "Chat with Sauti as a given role (development tool; the real identity comes from the portal token)."

    def add_arguments(self, p):
        p.add_argument("--role", required=True)
        p.add_argument("--user", default="dev-user")
        p.add_argument("--employee", default="")
        p.add_argument("--portal", default="greencom-business-portal")
        p.add_argument("--lang", default="", help="token 'lang' claim: sw|en")
        p.add_argument("--text", default="")

    def handle(self, *a, **o):
        ctx = UserContext(portal=o["portal"], user_ref=o["user"], role=o["role"], employee_no=o["employee"], lang=o["lang"])
        texts = [o["text"]] if o["text"] else None
        while True:
            text = texts.pop(0) if texts else (input("you> ").strip() if not o["text"] else None)
            if not text:
                break
            out = handle_message(ctx, text, on_step=lambda s: self.stdout.write(f"   [{s['status']}] {s['label']}"))
            if out["type"] == "ask_language":
                self.stdout.write(out["reply"])
                choice = {"1": "SW", "2": "EN", "3": "AUTO"}.get(input("  1=Kiswahili 2=English 3=Match> ").strip(), "AUTO") if not o["text"] else "AUTO"
                out = answer_language_choice(ctx, choice, text, on_step=lambda s: self.stdout.write(f"   [{s['status']}] {s['label']}"))
            self.stdout.write(self.style.SUCCESS(f"sauti> {out['reply']}"))
            for t in out.get("tables", []):
                self.stdout.write(f"   table from {t['tool']}: {len(t['rows'])} rows; first: {t['rows'][0]}")
            if out.get("pending_action"):
                self.stdout.write(f"   PENDING APPROVAL #{out['pending_action']['id']}")
            if o["text"]:
                break
