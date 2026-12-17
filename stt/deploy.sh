#!/usr/bin/env bash
# Runs ON the VM (via scripts/deploy_stt.ps1). Installs the STT service, converts sauti-asr to CTranslate2, starts a systemd unit.
set -euo pipefail
sudo mkdir -p /opt/sauti-stt/models && sudo chown -R "$USER" /opt/sauti-stt
cd /opt/sauti-stt
cp -f ~/stt-upload/app.py ~/stt-upload/requirements.txt .
sudo apt-get install -y python3-venv ffmpeg >/dev/null
python3 -m venv venv
./venv/bin/pip install -q --upgrade pip
./venv/bin/pip install -q -r requirements.txt
# One-off: convert msingiai/sauti-asr (Transformers) to CTranslate2. torch/transformers are only needed for this step.
if [ ! -d models/sauti-asr-ct2 ]; then
  ./venv/bin/pip install -q torch --index-url https://download.pytorch.org/whl/cpu
  ./venv/bin/pip install -q transformers ctranslate2 sentencepiece
  # sauti-asr is a Whisper-large-v3-turbo fine-tune but its repo lacks tokenizer.json/preprocessor_config.json:
  # download it, borrow those two files from the base model (same tokenizer), then convert the local copy.
  ./venv/bin/python - <<'PY'
from huggingface_hub import hf_hub_download, snapshot_download
import os, shutil
src = snapshot_download("msingiai/sauti-asr", local_dir="/opt/sauti-stt/src/sauti-asr")
for f in ("tokenizer.json", "preprocessor_config.json"):
    if not os.path.exists(os.path.join(src, f)):
        shutil.copy(hf_hub_download("openai/whisper-large-v3-turbo", f), os.path.join(src, f))
PY
  ./venv/bin/ct2-transformers-converter --model /opt/sauti-stt/src/sauti-asr --output_dir models/sauti-asr-ct2 \
      --copy_files tokenizer.json preprocessor_config.json --quantization int8 --force
fi
# Pre-download Whisper large-v3-turbo (faster-whisper format)
./venv/bin/python -c "from faster_whisper import WhisperModel; WhisperModel('large-v3-turbo', device='cpu', compute_type='int8')"
sudo tee /etc/systemd/system/sauti-stt.service >/dev/null <<UNIT
[Unit]
Description=Sauti speech-to-text
After=network.target
[Service]
User=$USER
WorkingDirectory=/opt/sauti-stt
Environment=STT_THREADS=4
ExecStart=/opt/sauti-stt/venv/bin/uvicorn app:app --host 0.0.0.0 --port 8001
Restart=always
[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload && sudo systemctl enable --now sauti-stt
echo "STT service running on port 8001 (Tailscale only)."
