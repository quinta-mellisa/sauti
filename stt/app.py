"""Sauti speech-to-text service (runs ON THE VM, reachable only through Tailscale).

POST /transcribe   multipart file=<audio>  [form: model=auto|sauti-asr|whisper-turbo]
  -> {text, language, model, audio_seconds, seconds}
GET  /health
Language detection picks the model: Swahili -> msingiai/sauti-asr (Kenyan Swahili, CTranslate2 copy);
English / anything else -> Whisper large-v3-turbo.
"""
import os
import tempfile
import time

from fastapi import FastAPI, File, Form, UploadFile
from faster_whisper import WhisperModel
import subprocess

import numpy as np

MODELS_DIR = os.environ.get("STT_MODELS_DIR", "/opt/sauti-stt/models")
THREADS = int(os.environ.get("STT_THREADS", "4"))
SAUTI_ASR_DIR = os.path.join(MODELS_DIR, "sauti-asr-ct2")

# Words that help Whisper spell Business Central vocabulary and Kenyan names correctly.
PROMPT = ("Business Central, invoice, purchase order, LPO, requisition, stock, vendor, customers Twiga Distributors, "
          "Mama Mboga Supplies, Nairobi Office Mart, ankara, wateja, malipo, stoo, bidhaa, wasambazaji, likizo, salio, deni.")

def decode_audio(path: str, sampling_rate: int = 16000):
    """Any format (webm/opus from the browser, wav...) -> mono float32 at 16 kHz, using the ffmpeg binary."""
    out = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(sampling_rate), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.float32)


app = FastAPI(title="Sauti STT")
_models = {}


def load(name: str) -> WhisperModel:
    """Models are loaded on first use and kept in memory (int8 on CPU)."""
    if name not in _models:
        path = SAUTI_ASR_DIR if name == "sauti-asr" else "large-v3-turbo"
        _models[name] = WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=THREADS)
    return _models[name]


def pick_language(audio) -> str:
    """Detect with the turbo model; only English and Swahili are expected, pick the likelier of the two."""
    lang, _prob, probs = load("whisper-turbo").detect_language(audio)
    probs = dict(probs)
    return lang if lang in ("sw", "en") else ("sw" if probs.get("sw", 0) > probs.get("en", 0) else "en")


@app.get("/health")
def health():
    return {"ok": True, "sauti_asr_available": os.path.isdir(SAUTI_ASR_DIR), "loaded": list(_models)}


@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...), model: str = Form("auto"), language: str = Form("")):
    started = time.perf_counter()
    with tempfile.NamedTemporaryFile(suffix=".audio", delete=False) as f:
        f.write(await file.read())
        path = f.name
    try:
        audio = decode_audio(path, sampling_rate=16000)
        lang = language or (pick_language(audio) if model == "auto" else ("sw" if model == "sauti-asr" else "en"))
        chosen = model if model != "auto" else ("sauti-asr" if lang == "sw" and os.path.isdir(SAUTI_ASR_DIR) else "whisper-turbo")
        segments, _info = load(chosen).transcribe(audio, language=lang, initial_prompt=PROMPT, vad_filter=True,
                                                   beam_size=1, condition_on_previous_text=False)
        text = " ".join(s.text.strip() for s in segments).strip()
        return {"text": text, "language": lang, "model": chosen, "audio_seconds": round(len(audio) / 16000, 2),
                "seconds": round(time.perf_counter() - started, 2)}
    finally:
        os.unlink(path)
