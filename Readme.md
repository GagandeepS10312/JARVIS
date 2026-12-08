# J.A.R.V.I.S. — Personal Desktop & Operating System Assistant

Major Project (UPES) · Mentor: Dr. Amar Jindal
GaganDeep Singh · Parul Padhee · Rashi Raj · Sulabh Gupta

A voice/text desktop assistant for macOS that unlocks with your face, understands commands
with a semantic router, controls the OS (apps, files, shell, WhatsApp, Android via ADB),
reads your Safari mail, builds code projects and Word/PowerPoint documents, and keeps
working offline.

```
Mic / Webcam → Haar + LBPH face gate (+ blink check) → Eel UI → Semantic router → Executor → Output
                                                          S-BERT → Llama 3 → Regex
```

---

## Install & deploy (macOS)

```bash
cd ~/Desktop/Advanced-Jarvis--main
bash scripts/install_macos.sh
```

The script sets up `.venv`, installs `requirements.txt`, saves the S-BERT model to
`models/sbert-minilm` for offline routing, checks Vosk / Ollama / ADB / the face model,
runs the test suite (log in `docs/pytest_results.txt`), and builds **`~/Applications/JARVIS.app`**.

Open JARVIS from Spotlight or Launchpad. On first launch, allow **Camera** and **Microphone**.
For "read my screen", add JARVIS under *System Settings → Privacy & Security → Screen Recording*.
Log of the last run: `docs/jarvis_app.log`.

Run from a terminal instead: `.venv/bin/python run.py` (add `JARVIS_OFFLINE=1` for offline mode).

**Before first use**

| Need | Command |
|---|---|
| Enrol your face | `.venv/bin/python -m engine.auth.samples` then `.venv/bin/python -m engine.auth.trainer` |
| Local LLM (router tier 2, offline generation) | install [Ollama](https://ollama.com), `ollama pull llama3`, optionally `ollama pull qwen2.5-coder:1.5b` |
| Cloud quality (optional) | put `ANTHROPIC_API_KEY` in `.env` (see `.env.example`) |
| Phone control | `brew install android-platform-tools`, enable USB debugging |
| Manual unlock PIN | `JARVIS_UNLOCK_PIN=1234` in `.env` |

---

## Modules

### 1. Face gate — `engine/auth/recoganize.py`
* Haar cascade finds the face, LBPH recognises it; unlock needs **3 consecutive matching frames** (distance < 60).
* **Blink liveness (anti-spoofing):** the user must blink while their face is tracked
  (eyes open → closed 1–8 frames → open). A printed photo or still image never blinks.
  Disable with `JARVIS_FACE_LIVENESS=0`.
* **Fails closed:** no camera, no trained model, timeout (15 s) or no blink → access denied.
* Manual fallback "Unlock with PIN" (PIN from `JARVIS_UNLOCK_PIN`, 5 tries then 60 s lockout).
* Each attempt is logged to `docs/face_auth_log.jsonl` (result, seconds to unlock, best LBPH distance, blink seen).
* Frames are processed locally; nothing biometric leaves the Mac.

### 2. Semantic router — `engine/semantic_router.py`
Ten intent classes: `ASSIGNMENT, PRESENTATION, SCAFFOLD_PROJECT, CODE_ASSIST, WEB_RESEARCH,
FILE_ACCESS, SYSTEM_COMMAND, SAFARI_EMAIL, WHATSAPP, ADB_AUTOMATION` (with finer sub-intents
such as `REVIEW_CODE` that pick the exact executor).

Cascade for every command:
1. **S-BERT** (all-MiniLM-L6-v2, 384-D) nearest-sample cosine similarity. Accepted when the score is
   ≥ 0.70, leads the runner-up class by ≥ 0.04, and no high-precision rule contradicts it.
2. **Local Llama 3** (Ollama) classifies only the ambiguous commands.
3. **Regex** verb/object rules as the fallback.

General questions ("what is a transformer?") and chit-chat go to the chatbot.
App launching, YouTube, phone calls and screen reading are direct shortcuts.
The chat panel shows a badge per command: `intent · tier · latency`. Every decision is
appended to `docs/route_log.jsonl`.

### 3. OS automation — `engine/features.py`, `engine/command.py`
* Apps & websites (`open calculator`), Chrome search, YouTube (`play lo-fi beats`).
* Files: search, read, create, list, open folder, delete.
* Terminal commands (`run command git status`).
* **Safety:** deleting files and risky shell commands (`rm`, `sudo`, `mv`, `kill`, redirects, `git push/reset`…)
  wait for you to say or type **confirm** (or **cancel**). `JARVIS_CONFIRM_ALL_SHELL=1` confirms every command.
* WhatsApp: summary of WhatsApp Web, drafting panel, desktop deep links.
* **ADB:** device status, home/back/power/volume, tap X Y, type text, phone screenshot, battery,
  call or SMS a number or saved contact. Every action checks a phone is really attached and says so if not.

### 4. Email assistant — `engine/email_engine.py`
Reads open Gmail / Outlook tabs in Safari (AppleScript), summarises them, speaks a briefing,
and drafts replies that open pre-filled in Safari. Needs Safari → Develop → *Allow JavaScript from Apple Events*.

### 5. Artifact builder — `engine/claude_engine.py`
Multi-file code projects (Flask, Django, FastAPI, React, Node, C++, ML/DL/LLM templates) with tests run
automatically, the 6-stage engineering lifecycle, code explain/review/refactor/test/document,
assignments (MD + HTML + DOCX + PPTX), and standalone Word/PowerPoint documents.
Uses Claude when online, local Ollama models offline, built-in templates as a last resort.

### 6. Live screen OCR — `engine/screen_ocr.py`
"read my screen" / "summarize my screen": captures the display and reads it with Apple's on-device
Vision OCR (Tesseract fallback). The screenshot is deleted right after. `JARVIS_PRIVATE_SCREEN=1`
keeps summaries on the local model.

---

## Offline mode
`JARVIS_OFFLINE=1 .venv/bin/python run.py` — speech via Vosk (16 kHz PCM), TTS via macOS `say`,
routing via S-BERT + local Llama 3 + regex, generation via Ollama. Mail/WhatsApp scanning and web
research still need the internet by nature.

---

## Results

Reproduce with:

```bash
.venv/bin/python scripts/benchmark_router.py --llm     # router accuracy + latency → docs/router_results.md
.venv/bin/python scripts/eval_face_auth.py             # FAR / FRR by threshold
JARVIS_OFFLINE=1 .venv/bin/python -m pytest tests engine/tests
```

The benchmark reports two datasets: the 200-query set (10 classes × 20) and a 100-query
**held-out** set of unseen phrasings (`tests/heldout_queries.py`). 61 of the 200 queries are identical
to router training samples, so the held-out figure is the fairer one. Baseline measured
without Llama 3 (see `docs/router_results.md`):

| Configuration | 200-query | Held-out | Chit-chat left to chatbot | Mean latency |
|---|---|---|---|---|
| Regex only | 99.0% | 81.0% | 34/35 | 0.1 ms |
| S-BERT only | 89.5% | 88.0% | 0/35 | ~10 ms |
| S-BERT → Regex cascade | 99.0% | 88.0% | 35/35 | ~9 ms |

---

## Project structure

```
run.py / main.py            start-up, face gate flow, Eel + PyWebView window
engine/command.py           input (mic/text), TTS, dispatcher, confirmations, shortcuts
engine/semantic_router.py   10-class S-BERT → Llama 3 → Regex router + executors
engine/features.py          apps, files, shell, Chrome, YouTube, contacts, ADB
engine/claude_engine.py     Claude / Ollama layer, projects, code tools, DOCX/PPTX
engine/email_engine.py      Safari Gmail/Outlook briefing + drafting
engine/whatsapp_engine.py   WhatsApp Web briefing + messaging
engine/screen_ocr.py        live screen OCR
engine/auth/                face enrolment (samples.py), training (trainer.py), gate (recoganize.py)
www/                        UI (HTML/CSS/JS, all assets local)
packaging/                  macOS app bundle builder
scripts/                    installer, benchmarks
tests/                      unit, end-to-end and evaluation tests
```

Based on the open-source "Jarvis" assistant by Ayush Kumar Rai, extended for this project.

## 📎 File uploads (any format)

Click the **paperclip** next to the chat box, drag a file onto the window, or paste an image into the chat box.
Then type a question (or just press send for a summary). Follow-up questions use the same file until you remove the chip.

| Type | How Jarvis reads it |
|---|---|
| Images (png, jpg, webp, gif, heic, tiff, bmp...) | Claude vision (HEIC etc. converted via `sips`) |
| PDF | Sent to Claude as a document (reads scanned pages too); `pypdf` text fallback |
| Word / PowerPoint / Excel / CSV | Parsed locally (text, tables, slide notes, embedded images) |
| .doc / .rtf / .pages / .odt | macOS `textutil` |
| Video (mp4, mov, mkv, webm...) | 8 evenly spaced frames to Claude vision + speech transcript |
| Audio (mp3, m4a, wav...) | Speech transcript (ffmpeg + local Vosk model in `./model`) |
| ZIP / code / text / anything else | File listing and text; binaries reported by type |

Uploads are saved to `~/Jarvis_Uploads`. Video/audio transcripts need `brew install ffmpeg`.
Voice/typed shortcut: `read file ~/Desktop/report.pdf`.

## 📬 Startup mail brief

After unlock, Jarvis collects every email from the last 12 hours from Gmail and Outlook, writes a brief,
and shows it in a small pop-up (bottom-right). **View full brief** opens the detailed view; a copy is saved to
`~/Desktop/Email_Reports`. Say **"mail brief"** or **"emails from the last 6 hours"** any time.

Setup (in `.env`):
- **Gmail:** `GMAIL_ADDRESS` + `GMAIL_APP_PASSWORD` (read-only IMAP, messages stay unread).
- **Outlook:** `OUTLOOK_CLIENT_ID` from an Azure app registration (Microsoft Graph, `Mail.Read`,
  "Allow public client flows" on). The first run shows a sign-in code in the pop-up; after that it's automatic.
- **No setup:** if Gmail/Outlook accounts are added to macOS **Mail.app**, Jarvis reads them from there.
