"""python manage.py check_models  - list models on the VM and test English + Kiswahili replies."""
from django.core.management.base import BaseCommand

from apps.llm.providers import AIServerUnavailable, OllamaProvider, Role, model_for

PROMPTS = {
    "English": "Reply in one short sentence: what is an unpaid invoice?",
    "Kiswahili": "Jibu kwa sentensi moja fupi: ankara ambayo haijalipwa ni nini?",
}


class Command(BaseCommand):
    help = "List models on the AI server and send a short English and Kiswahili test to each role."

    def handle(self, *args, **options):
        ai = OllamaProvider(retries=0)
        try:
            self.stdout.write("Models on the VM: " + ", ".join(ai.list_models()))
            for role in Role:
                self.stdout.write(self.style.MIGRATE_HEADING(f"\n{role.value} -> {model_for(role)}"))
                for label, prompt in PROMPTS.items():
                    res = ai.chat([{"role": "user", "content": prompt}], role=role)
                    self.stdout.write(f"  [{label}] {res.seconds:.1f}s: {res.content.strip()[:200]}")
        except AIServerUnavailable as exc:
            self.stderr.write(self.style.ERROR(f"{exc}\nStart it with: scripts/ai_server.ps1 start"))
        except RuntimeError as exc:
            self.stderr.write(self.style.ERROR(str(exc)))
