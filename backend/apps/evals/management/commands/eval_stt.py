"""python manage.py eval_stt --models auto,sauti-asr,whisper-turbo

Reads apps/evals/audio/<lang>_<name>.wav + <lang>_<name>.txt (lang = en | sw | mixed) and reports WER and latency per model
and language, saved to apps/evals/results/<date>-stt.md. Record a few real sentences (see apps/evals/audio/README.md)."""
import datetime
import statistics
from pathlib import Path

from django.core.management.base import BaseCommand

from apps.evals.wer import wer
from apps.speech.client import STTUnavailable, transcribe

AUDIO = Path(__file__).resolve().parents[2] / "audio"
RESULTS = Path(__file__).resolve().parents[2] / "results"


class Command(BaseCommand):
    help = "Word error rate and latency of the speech models on evals/audio."

    def add_arguments(self, p):
        p.add_argument("--models", default="auto,sauti-asr,whisper-turbo")
        p.add_argument("--dir", default=str(AUDIO))

    def handle(self, *a, **o):
        clips = sorted(Path(o["dir"]).glob("*.wav"))
        clips = [c for c in clips if c.with_suffix(".txt").exists()]
        if not clips:
            self.stderr.write(f"No clips with transcripts in {o['dir']}. See apps/evals/audio/README.md.")
            return
        lines = [f"# STT evaluation - {datetime.date.today()}", "", f"{len(clips)} clips. WER = word error rate (lower is better).", "",
                 "| Model | Language | Clips | WER | Latency avg (s) | Audio length avg (s) |", "|---|---|---|---|---|---|"]
        try:
            for model in o["models"].split(","):
                by_lang = {}
                for c in clips:
                    lang = c.stem.split("_")[0]
                    res = transcribe(c.read_bytes(), "audio/wav", model=model)
                    err = wer(c.with_suffix(".txt").read_text(encoding="utf-8"), res["text"])
                    by_lang.setdefault(lang, []).append((err, res["seconds"], res["audio_seconds"]))
                    self.stdout.write(f"  {model:14} {c.name:30} WER {err:.2f}  heard: {res['text'][:60]}")
                for lang, rows in sorted(by_lang.items()):
                    lines.append(f"| {model} | {lang} | {len(rows)} | {100 * statistics.mean(r[0] for r in rows):.1f}% | "
                                 f"{statistics.mean(r[1] for r in rows):.1f} | {statistics.mean(r[2] for r in rows):.1f} |")
        except STTUnavailable as exc:
            self.stderr.write(str(exc))
            return
        RESULTS.mkdir(exist_ok=True)
        path = RESULTS / f"{datetime.date.today()}-stt.md"
        path.write_text("\n".join(lines), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Saved {path}"))
