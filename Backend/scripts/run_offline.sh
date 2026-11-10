#!/usr/bin/env bash
# fichier: scripts/run_offline.sh   —   NOUVEAU V3 (chmod +x scripts/run_offline.sh)
# Lance le backend V3 en mode 100 % hors-ligne.
set -euo pipefail
cd "$(dirname "$0")/.."

# huggingface_hub lit ces variables À L'IMPORT : elles ne peuvent pas venir de .env.
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1

# 127.0.0.1 : API exposée uniquement à la machine locale (HTTP en clair).
exec uvicorn app.main:app --host 127.0.0.1 --port 8000
