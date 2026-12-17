"""python manage.py eval_models --role understanding --models afriqueqwen3.5-4b-instruct,qwen3.5:9b --limit 8

Runs the labelled sets against each model on the VM and writes apps/evals/results/<date>.md.
 understanding: intent / module / entity accuracy, invalid-JSON rate, language + reply-language correctness, latency
 agent:         tool-selection accuracy (given the English request, which tool would it call first?)
"""
import datetime
import json
import statistics
from pathlib import Path

from django.core.management.base import BaseCommand

from apps.evals.datasets.cases import SETS, all_cases
from apps.llm.providers import AIServerUnavailable, OllamaProvider, Role
from apps.nlu.catalog import CATALOG
from apps.nlu.service import resolve_reply_language, understand

RESULTS_DIR = Path(__file__).resolve().parents[2] / "results"


def entities_match(expected: dict, got: dict) -> bool:
    """Every expected entity must be present with the same value (case-insensitive, numbers as text)."""
    return all(str(got.get(k, "")).strip().lower() == str(v).strip().lower() for k, v in expected.items())


def pct(n, d):
    return f"{100 * n / d:.0f}%" if d else "-"


def p95(values):
    return sorted(values)[max(0, int(len(values) * 0.95) - 1)] if values else 0.0


def pick_cases(limit, sets):
    cases = [c for c in all_cases() if c["set"] in sets]
    if not limit:
        return cases
    per = {}  # take the first `limit` cases from each set so every set is represented
    out = []
    for c in cases:
        per[c["set"]] = per.get(c["set"], 0) + 1
        if per[c["set"]] <= limit:
            out.append(c)
    return out


class Command(BaseCommand):
    help = "Evaluate models on the labelled English / Kiswahili / mixed / spoken sets."

    def add_arguments(self, parser):
        parser.add_argument("--role", choices=["understanding", "agent"], default="understanding")
        parser.add_argument("--models", required=True, help="comma-separated Ollama model names")
        parser.add_argument("--limit", type=int, default=0, help="cases per set (0 = all); CPU VM is slow")
        parser.add_argument("--sets", default=",".join(SETS), help="subset of EN,SW,MIXED,SPOKEN")

    def handle(self, *args, **o):
        ai = OllamaProvider(retries=1)
        cases = pick_cases(o["limit"], o["sets"].split(","))
        lines = [f"# Model evaluation ({o['role']}) - {datetime.date.today()}", "",
                 f"{len(cases)} cases per model. VM: CPU-only B4as_v2, so latency is much higher than on a GPU.", ""]
        try:
            for model in o["models"].split(","):
                self.stdout.write(f"\n== {model}")
                lines += (self.run_understanding if o["role"] == "understanding" else self.run_agent)(ai, model, cases)
        except AIServerUnavailable as exc:
            self.stderr.write(self.style.ERROR(str(exc)))
            return
        RESULTS_DIR.mkdir(exist_ok=True)
        path = RESULTS_DIR / f"{datetime.date.today()}-{o['role']}.md"
        path.write_text("\n".join(lines), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"\nSaved {path}"))

    # -- understanding ----------------------------------------------------------------------------------------
    def run_understanding(self, ai, model, cases):
        stats = {"n": 0, "intent": 0, "module": 0, "ent": 0, "bad": 0, "lang": 0, "reply": 0}
        by_set, times, misses = {}, [], []
        for c in cases:
            s = by_set.setdefault(c["set"], {"n": 0, "intent": 0})
            stats["n"] += 1
            s["n"] += 1
            try:
                got, secs = understand(c["text"], ai, model)
            except ValueError:
                stats["bad"] += 1
                continue
            times.append(secs)
            stats["intent"] += got["intent"] == c["intent"]
            s["intent"] += got["intent"] == c["intent"]
            stats["module"] += got["module"] == c["module"]
            stats["ent"] += got["intent"] == c["intent"] and entities_match(c["entities"], got["entities"])
            stats["lang"] += got["language"] == c["lang"]
            stats["reply"] += resolve_reply_language("AUTO", got["language"]) == resolve_reply_language("AUTO", c["lang"])
            if got["intent"] != c["intent"] and len(misses) < 8:
                misses.append(f"- `{c['text']}` expected `{c['intent']}`, got `{got['intent']}`")
            self.stdout.write(f"  {c['set']:6} {'ok ' if got['intent'] == c['intent'] else 'BAD'} {c['text'][:60]}")
        n = stats["n"]
        out = [f"## {model}", "", "| Metric | Result |", "|---|---|",
               f"| Intent accuracy | {pct(stats['intent'], n)} |", f"| Module accuracy | {pct(stats['module'], n)} |",
               f"| Entity accuracy (given right intent) | {pct(stats['ent'], n)} |",
               f"| Invalid JSON rate | {pct(stats['bad'], n)} |",
               f"| Input language detected correctly | {pct(stats['lang'], n)} |",
               f"| Reply-language correctness (AUTO) | {pct(stats['reply'], n)} |",
               f"| Latency avg / p95 | {statistics.mean(times) if times else 0:.1f}s / {p95(times):.1f}s |", "",
               "Intent accuracy by set: " + ", ".join(f"{k} {pct(v['intent'], v['n'])}" for k, v in by_set.items()), ""]
        return out + (["Sample misses:", *misses, ""] if misses else [])

    # -- agent (tool selection) -------------------------------------------------------------------------------
    def run_agent(self, ai, model, cases):
        tools = sorted({t for _m, t, _e in CATALOG.values() if t})
        schema = {"type": "object", "properties": {"tool": {"type": "string", "enum": tools + ["none"]}}, "required": ["tool"]}
        ok = bad = n = 0
        times = []
        for c in cases:
            n += 1
            english = c["text"]  # the agent normally gets normalized English; raw text is the harder test
            msg = [{"role": "system", "content": "Pick the single best tool for the request. Tools: " + ", ".join(tools) +
                    ". Use 'none' if no tool fits. Output JSON {\"tool\": ...}."},
                   {"role": "user", "content": english}]
            try:
                data, secs = ai.chat_json(msg, schema, role=Role.AGENT, model=model)
            except ValueError:
                bad += 1
                continue
            times.append(secs)
            expected = CATALOG[c["intent"]][1] or "none"
            ok += data.get("tool") == expected
            self.stdout.write(f"  {c['set']:6} {'ok ' if data.get('tool') == expected else 'BAD'} {c['text'][:60]}")
        return [f"## {model}", "", "| Metric | Result |", "|---|---|", f"| Tool-selection accuracy | {pct(ok, n)} |",
                f"| Invalid JSON rate | {pct(bad, n)} |",
                f"| Latency avg / p95 | {statistics.mean(times) if times else 0:.1f}s / {p95(times):.1f}s |", ""]
