# Demo Checklist

## Setup (once)
- [ ] `bash scripts/install_macos.sh` → builds `~/Applications/JARVIS.app`, runs tests
- [ ] `ollama pull llama3` (router tier 2) · optional `ollama pull qwen2.5-coder:1.5b`
- [ ] Set `JARVIS_UNLOCK_PIN` in `.env` so the manual unlock isn't open
- [ ] Allow Camera + Microphone on first launch; add JARVIS to Screen Recording for screen OCR
- [ ] Safari → Develop → Allow JavaScript from Apple Events (mail / WhatsApp scanning)

## Face gate
- Look at the camera and **blink once** — unlock needs 3 matching frames + a blink.
- Anti-spoof demo: hold up a photo → stays locked (no blink).
- Tunables: `JARVIS_FACE_THRESHOLD` (60), `JARVIS_FACE_CONSECUTIVE` (3), `JARVIS_FACE_TIMEOUT` (15 s),
  `JARVIS_FACE_LIVENESS` (1). If the blink check is unreliable under stage lighting, set `JARVIS_FACE_LIVENESS=0`.
- Login times: `docs/face_auth_log.jsonl` · FAR/FRR: `python scripts/eval_face_auth.py`

## Commands to rehearse (watch the `intent · tier · ms` badge in the chat panel)
- [ ] "open calculator" · "play lo-fi beats"
- [ ] "what is a transformer?" (→ chatbot)
- [ ] "make a presentation on neural networks" · "write a word document on solar energy"
- [ ] "build a python flask project"
- [ ] "explain code main.py" · "write unit tests for helper.py"
- [ ] "check my emails" · "summarize my whatsapp"
- [ ] "search file resume" · "list files in Downloads folder"
- [ ] "run command git status"
- [ ] "delete file test.txt" → Jarvis asks → "confirm"
- [ ] "read my screen" / "summarize my screen"
- [ ] "adb devices" · "adb press home" · "adb take a screenshot of the phone"

## Performance (lite mode)
- `JARVIS_LITE=auto` (in `.env`): laptops with ≤ 16 GB RAM run the **lite profile** — torch-free TF-IDF router
  (~2 ms/command, ~70 MB), one small Ollama model for everything, no model warm-up at startup, lighter UI effects.
- Terminal shows `Performance profile: LITE|FULL` at start; the chat badge shows `Lite` instead of `S-BERT`.
- To show the S-BERT tier on a bigger machine: `JARVIS_LITE=0` (S-BERT now runs on CPU, no MPS memory crash).

## WhatsApp brief
- Say **"check WhatsApp"** / **"open WhatsApp"** → Jarvis opens WhatsApp Web (Safari; `JARVIS_WA_BROWSER=chrome` for Chrome),
  waits up to 30 s for it to load, reads the chat list and speaks: unread count, who wrote, top message.
- One-time: Safari → Develop → *Allow JavaScript from Apple Events* (Chrome: View → Developer → same).
- First time on a new Mac: scan the QR code; Jarvis tells you and keeps waiting.
- Brief saved to `~/Desktop/WhatsApp_Reports/`.

## Offline
`JARVIS_OFFLINE=1 HF_HUB_OFFLINE=1 .venv/bin/python run.py` — Vosk STT, `say` TTS, S-BERT + Llama 3 + regex,
Ollama generation. Mail/WhatsApp/web research need internet.

## Results reproduction
- `python scripts/benchmark_router.py --llm` → `docs/router_results.md`
- `JARVIS_OFFLINE=1 pytest tests engine/tests` → `docs/pytest_results.txt`

## Don't
- Don't demo delete / risky terminal commands without the confirm step.
- Backup video: `docs/7.mp4`
