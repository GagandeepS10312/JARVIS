"""
Live screen OCR for J.A.R.V.I.S.

"read my screen" / "what's on my screen" / "summarize my screen"

1. Captures the main display (macOS `screencapture -x`, else Pillow ImageGrab).
2. Extracts text on-device:
     - macOS Vision framework (VNRecognizeTextRequest) via PyObjC — offline, no install
     - fallback: pytesseract (needs `brew install tesseract`)
3. Shows the text in the dashboard; "summarize" sends it to the LLM
   (local Ollama when offline or JARVIS_PRIVATE_SCREEN=1).
The screenshot is deleted after reading.
"""

import os
import re
import platform
import subprocess
import tempfile

from engine.command import speak, ui_call


def capture_screen(path=None):
    """Saves a screenshot and returns its path (or None)."""
    path = path or os.path.join(tempfile.gettempdir(), "jarvis_screen.png")
    try:
        if platform.system() == "Darwin":
            res = subprocess.run(["screencapture", "-x", "-m", path], capture_output=True, timeout=10)
            if res.returncode == 0 and os.path.exists(path) and os.path.getsize(path) > 0:
                return path
        from PIL import ImageGrab
        ImageGrab.grab().save(path)
        return path
    except Exception as e:
        print(f"Screen capture failed: {e}")
        return None


def _ocr_vision(path):
    """On-device OCR with Apple's Vision framework. Returns text or None if unavailable."""
    if platform.system() != "Darwin":
        return None
    try:
        import Vision
        from Foundation import NSURL
    except Exception:
        return None
    try:
        url = NSURL.fileURLWithPath_(path)
        handler = Vision.VNImageRequestHandler.alloc().initWithURL_options_(url, None)
        request = Vision.VNRecognizeTextRequest.alloc().init()
        request.setRecognitionLevel_(Vision.VNRequestTextRecognitionLevelAccurate)
        request.setUsesLanguageCorrection_(True)
        ok, err = handler.performRequests_error_([request], None)
        if not ok:
            print(f"Vision OCR error: {err}")
            return None
        lines = []
        for obs in request.results() or []:
            cands = obs.topCandidates_(1)
            if cands and len(cands):
                lines.append(str(cands[0].string()))
        return "\n".join(lines)
    except Exception as e:
        print(f"Vision OCR failed: {e}")
        return None


def _ocr_tesseract(path):
    try:
        import pytesseract
        from PIL import Image
        return pytesseract.image_to_string(Image.open(path))
    except Exception as e:
        print(f"Tesseract OCR unavailable: {e}")
        return None


def ocr_image(path):
    """Returns (text, engine_name)."""
    text = _ocr_vision(path)
    if text is not None:
        return text, "vision"
    text = _ocr_tesseract(path)
    if text is not None:
        return text, "tesseract"
    return None, None


def clean_ocr_text(text, max_lines=200):
    lines = [re.sub(r"\s+", " ", l).strip() for l in (text or "").splitlines()]
    lines = [l for l in lines if len(l) > 1]
    return "\n".join(lines[:max_lines])


def readScreen(query="read my screen"):
    """Voice/text entry point."""
    q = str(query).lower()
    speak("Reading your screen.")
    path = capture_screen()
    if not path:
        speak("I could not capture the screen. On macOS, allow Screen Recording for Jarvis in "
              "System Settings, Privacy and Security.")
        return None
    try:
        text, engine = ocr_image(path)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass

    if text is None:
        speak("No OCR engine is available. Install pyobjc-framework-Vision, or brew install tesseract.")
        return None
    text = clean_ocr_text(text)
    if not text:
        speak("I could not find any readable text on the screen. If the capture is blank, "
              "allow Screen Recording for Jarvis in System Settings.")
        return ""

    print(f"[SCREEN OCR via {engine}] {len(text)} chars")
    if re.search(r"\b(summari[sz]e|explain|what'?s on|what is on|tldr)\b", q):
        from engine.claude_engine import queryClaude
        private = os.environ.get("JARVIS_PRIVATE_SCREEN") in ("1", "true", "True")
        prompt = ("Here is text read from the user's screen via OCR. In 3-4 sentences, say what the user "
                  "is looking at and anything that needs their attention.\n\n" + text[:6000])
        summary = None
        if private:
            from engine.claude_engine import queryOllama, get_installed_ollama_models
            models = get_installed_ollama_models()
            summary = queryOllama(prompt, model=models[0]) if models else None
        else:
            summary = queryClaude(prompt, max_tokens=400)
        if summary:
            ui_call("DisplayMessage", summary)
            speak(summary[:400])
            return summary
    ui_call("DisplayMessage", "🖥️ Screen text:\n" + text[:3000])
    first = " ".join(text.splitlines()[:4])
    speak(f"I found {len(text.splitlines())} lines of text. It starts with: {first[:200]}")
    return text
