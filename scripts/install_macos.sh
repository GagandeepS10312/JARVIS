#!/bin/bash
# J.A.R.V.I.S. — one-shot macOS install / deploy
#   bash scripts/install_macos.sh            # set up + build + install JARVIS.app
#   bash scripts/install_macos.sh --no-app   # set up only
# Safe to re-run.
set -e
cd "$(dirname "$0")/.."
PROJECT_DIR="$(pwd)"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

ok()   { printf "  \033[32m✓\033[0m %s\n" "$1"; }
warn() { printf "  \033[33m!\033[0m %s\n" "$1"; }
step() { printf "\n\033[1m%s\033[0m\n" "$1"; }

step "1/6 Python environment"
if [ ! -x .venv/bin/python ]; then
  PYBIN=""
  for v in python3.12 python3.11 python3.10 python3; do
    if command -v "$v" >/dev/null 2>&1; then PYBIN="$v"; break; fi
  done
  [ -z "$PYBIN" ] && { echo "Python 3.10+ not found. Install it with: brew install python@3.12"; exit 1; }
  "$PYBIN" -m venv .venv
  ok "created .venv with $PYBIN"
else
  ok ".venv exists ($(.venv/bin/python --version))"
fi
.venv/bin/python -m pip install --upgrade pip -q
.venv/bin/python -m pip install -r requirements.txt -q && ok "requirements installed"
# The plain opencv wheels shadow cv2.face; keep only the contrib build.
if .venv/bin/python -m pip show opencv-python >/dev/null 2>&1; then
  .venv/bin/python -m pip uninstall -y opencv-python -q || true
  .venv/bin/python -m pip install --force-reinstall --no-deps "opencv-contrib-python>=4.8,<5" -q
fi
.venv/bin/python -c "import cv2; cv2.face.LBPHFaceRecognizer_create()" && ok "OpenCV LBPH available"

step "2/6 Offline models"
if [ -d model/am ] && [ -d model/conf ]; then ok "Vosk speech model present (./model)"; else warn "Vosk model missing: download vosk-model-small-en-in-0.4 and unzip its contents into ./model"; fi
.venv/bin/python - <<'PY'
import os
dest = os.path.join("models", "sbert-minilm")
if os.path.isdir(dest):
    print("  \033[32m✓\033[0m S-BERT router model present (models/sbert-minilm)")
else:
    try:
        from sentence_transformers import SentenceTransformer
        SentenceTransformer("all-MiniLM-L6-v2").save(dest)
        print("  \033[32m✓\033[0m S-BERT saved to models/sbert-minilm (router now fully offline)")
    except Exception as e:
        print(f"  \033[33m!\033[0m Could not fetch S-BERT ({e}); router falls back to Llama 3 / regex until online once.")
PY
if command -v ollama >/dev/null 2>&1; then
  ok "Ollama installed"
  MODELS="$(ollama list 2>/dev/null || true)"
  echo "$MODELS" | grep -q "^llama3" && ok "llama3 pulled (router tier 2)" || warn "run: ollama pull llama3"
  echo "$MODELS" | grep -q "qwen2.5-coder" && ok "qwen2.5-coder pulled (offline code/docs)" || warn "optional: ollama pull qwen2.5-coder:1.5b"
else
  warn "Ollama not installed (offline LLM tier). Get it from https://ollama.com, then: ollama pull llama3"
fi

step "3/6 Face gate"
if [ -f engine/auth/trainer/trainer.yml ]; then
  ok "face model trained (engine/auth/trainer/trainer.yml)"
else
  warn "no face model yet. Enrol: .venv/bin/python -m engine.auth.samples  then  .venv/bin/python -m engine.auth.trainer"
fi

step "4/6 Optional tools"
command -v adb >/dev/null 2>&1 && ok "adb found" || warn "ADB not found (phone control): brew install android-platform-tools"
[ -f .env ] && ok ".env present" || { cp .env.example .env; warn "created .env from .env.example (add ANTHROPIC_API_KEY for cloud quality)"; }

step "5/6 Self-test"
if JARVIS_OFFLINE=1 JARVIS_MUTE_TTS=1 JARVIS_ROUTE_LOG=0 .venv/bin/python -m pytest tests engine/tests -q -p no:warnings > docs/pytest_results.txt 2>&1; then
  ok "$(tail -1 docs/pytest_results.txt)"
else
  warn "some tests failed: $(tail -1 docs/pytest_results.txt) (details in docs/pytest_results.txt)"
fi

if [ "$1" != "--no-app" ]; then
  step "6/6 Build & install JARVIS.app"
  chmod +x scripts/run_jarvis.command
  .venv/bin/python packaging/build_macos_app.py --install
  ok "JARVIS is in ~/Applications. Open it from Launchpad/Spotlight, or: open ~/Applications/JARVIS.app"
  echo "     First launch: allow Camera and Microphone. For screen reading, add JARVIS under"
  echo "     System Settings > Privacy & Security > Screen Recording. Logs: docs/jarvis_app.log"
fi
echo
