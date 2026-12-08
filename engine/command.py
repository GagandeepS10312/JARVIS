import os
import re
import json
import queue
import platform
import subprocess
import threading
import time
import pyttsx3
import speech_recognition as sr
import eel

_tts_engine = None
_tts_lock = threading.Lock()
_active_say_proc = None

_vosk_model = None
_vosk_lock = threading.Lock()

_command_lock = threading.Lock()

_gevent_hub = None
_ui_queue = queue.Queue()
_ui_watcher = None


def register_gevent_hub(hub):
    """Registers Gevent hub so worker threads can safely dispatch Eel JS calls."""
    global _gevent_hub, _ui_watcher
    import gevent
    _gevent_hub = hub

    def _drain_ui_queue():
        while not _ui_queue.empty():
            try:
                fn_name, args = _ui_queue.get_nowait()
            except queue.Empty:
                break
            def _invoke(name=fn_name, a=args):
                try:
                    fn = getattr(eel, name, None)
                    if callable(fn):
                        fn(*a)
                except Exception:
                    pass
            gevent.spawn(_invoke)

    _ui_watcher = hub.loop.async_()
    _ui_watcher.start(_drain_ui_queue)


# ---------------------------------------------------------------------------
#  Session history: everything you said and everything Jarvis said or showed
# ---------------------------------------------------------------------------

_session_history = []
_history_lock = threading.Lock()
_HISTORY_NOISE = re.compile(r"^(listening|recognizing|recognising)\.*$|^ask me anything|^$", re.I)


def _record_history(who, text, spoken=False):
    text = str(text or "").strip()
    if not text or _HISTORY_NOISE.match(text):
        return
    import datetime
    with _history_lock:
        # speak() shows the same text as a caption and a chat bubble: keep one entry.
        for e in _session_history[-4:]:
            if e["who"] == who and e["text"] == text:
                e["spoken"] = e["spoken"] or spoken
                return
        _session_history.append({
            "id": len(_session_history),
            "time": datetime.datetime.now().strftime("%H:%M:%S"),
            "who": who,
            "text": text,
            "spoken": spoken,
        })


@eel.expose
def getSessionHistory(since=0):
    """Entries with id >= since (the UI polls this while the history panel is open)."""
    with _history_lock:
        return [dict(e) for e in _session_history[int(since or 0):]]


@eel.expose
def saveSessionHistory():
    """Writes the session to ~/Desktop/Jarvis_History/<date-time>.txt and returns the path."""
    import datetime
    folder = os.path.expanduser("~/Desktop/Jarvis_History")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, datetime.datetime.now().strftime("session_%Y-%m-%d_%H-%M.txt"))
    with _history_lock:
        lines = [f"[{e['time']}] {'You' if e['who'] == 'user' else 'Jarvis'}: {e['text']}\n"
                 for e in _session_history]
    with open(path, "w", encoding="utf-8") as f:
        f.write("J.A.R.V.I.S. session history\n\n" + "\n".join(lines))
    return path


def ui_call(fn_name, *args):
    """Thread-safe Eel frontend call: dispatches onto Gevent hub when live, direct in tests."""
    if args and fn_name in ("senderText", "receiverText", "DisplayMessage"):
        _record_history("user" if fn_name == "senderText" else "jarvis", args[0])
    if _gevent_hub is not None and _ui_watcher is not None:
        _ui_queue.put((fn_name, args))
        try:
            _ui_watcher.send()
            return
        except Exception:
            pass
    try:
        fn = getattr(eel, fn_name, None)
        if callable(fn):
            fn(*args)
    except Exception:
        pass


class _MacSayEngine:
    """Lightweight macOS TTS wrapper using /usr/bin/say (avoids pyttsx3 NSSpeech loop/CPU spike)."""

    def say(self, text):
        pass

    def runAndWait(self):
        pass


def get_tts_engine():
    global _tts_engine
    if _tts_engine is None:
        try:
            if platform.system() == 'Darwin':
                _tts_engine = _MacSayEngine()
            elif platform.system() == 'Windows':
                _tts_engine = pyttsx3.init('sapi5')
                voices = _tts_engine.getProperty('voices')
                if voices:
                    _tts_engine.setProperty('voice', voices[0].id)
                _tts_engine.setProperty('rate', 174)
            else:
                _tts_engine = pyttsx3.init()
                voices = _tts_engine.getProperty('voices')
                if voices:
                    _tts_engine.setProperty('voice', voices[0].id)
                _tts_engine.setProperty('rate', 174)
        except Exception as e:
            print(f"Error initializing TTS engine: {e}")
    return _tts_engine


def speak(text, chat=True):
    """Speaks text aloud and shows it as the caption. chat=False skips adding it to the chat panel."""
    global _active_say_proc
    text = str(text)
    print(f"SPEAK: {text}")
    _record_history("jarvis", text, spoken=True)
    ui_call("DisplayMessage", text)
    if chat:
        ui_call("receiverText", text)

    if os.environ.get("JARVIS_MUTE_TTS") in ("1", "true", "True"):
        print(f"SPEAK DONE (muted): {text}")
        return

    if platform.system() == 'Darwin':
        clean = re.sub(r'[#*`>\-_]+', ' ', text)
        clean = re.sub(r'\s+', ' ', clean).strip()[:400]
        if clean:
            proc = None
            with _tts_lock:
                if _active_say_proc is not None and _active_say_proc.poll() is None:
                    try:
                        _active_say_proc.terminate()
                        _active_say_proc.wait(timeout=1)
                    except Exception:
                        pass
                try:
                    proc = subprocess.Popen(
                        ["/usr/bin/say", "-r", "180", clean],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    _active_say_proc = proc
                except Exception as e:
                    print(f"macOS say error: {e}")
            if proc is not None:
                try:
                    proc.wait(timeout=25)
                except subprocess.TimeoutExpired:
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                except Exception:
                    pass
    else:
        engine = get_tts_engine()
        if engine:
            try:
                engine.say(text)
                engine.runAndWait()
            except Exception as e:
                print(f"TTS error: {e}")
    print(f"SPEAK DONE: {text}")


def _get_vosk_model():
    global _vosk_model
    if _vosk_model is None:
        with _vosk_lock:
            if _vosk_model is None:
                model_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "model"))
                if not os.path.exists(model_dir):
                    model_dir = "model"
                if os.path.exists(model_dir):
                    from vosk import Model, SetLogLevel
                    try:
                        SetLogLevel(-1)
                    except Exception:
                        pass
                    _vosk_model = Model(model_dir)
    return _vosk_model


def _recognize_vosk_cached(audio):
    model = _get_vosk_model()
    if model is None:
        return ""
    from vosk import KaldiRecognizer
    rec = KaldiRecognizer(model, 16000)
    rec.AcceptWaveform(audio.get_raw_data(convert_rate=16000, convert_width=2))
    res = rec.FinalResult()
    try:
        return json.loads(res).get("text", "").strip()
    except Exception:
        return str(res).strip()


def _record_with_sounddevice(max_seconds=5.5, sample_rate=16000):
    import numpy as np
    import sounddevice as sd

    block_size = int(sample_rate * 0.1)  # 100 ms blocks
    max_blocks = int(max_seconds / 0.1)
    chunks = []
    ambient_rms = []
    heard_speech = False
    silence_blocks = 0

    with sd.InputStream(samplerate=sample_rate, channels=1, dtype='int16', blocksize=block_size) as stream:
        for i in range(max_blocks):
            data, _ = stream.read(block_size)
            raw = data.tobytes()
            chunks.append(raw)
            rms = float(np.sqrt(np.mean(data.astype(np.float32) ** 2)))
            if i < 3:
                ambient_rms.append(rms)
                continue
            noise_floor = max(sum(ambient_rms) / max(len(ambient_rms), 1), 100.0)
            threshold = max(noise_floor * 2.0, 280.0)
            if rms > threshold:
                heard_speech = True
                silence_blocks = 0
            elif heard_speech:
                silence_blocks += 1
                if silence_blocks >= 9:  # ~0.9s trailing silence
                    break

    return sr.AudioData(b"".join(chunks), sample_rate, 2)


def takecommand():
    r = sr.Recognizer()
    audio = None

    has_pyaudio = False
    try:
        import pyaudio  # noqa: F401
        has_pyaudio = True
    except ImportError:
        has_pyaudio = False

    try:
        ui_call("DisplayMessage", "listening....")
        print('listening....')
        if has_pyaudio:
            with sr.Microphone() as source:
                r.pause_threshold = 0.8
                r.adjust_for_ambient_noise(source, duration=0.3)
                audio = r.listen(source, 8, 5)
        else:
            audio = _record_with_sounddevice(max_seconds=5.5, sample_rate=16000)
    except Exception as e:
        print(f"Microphone error: {e}")
        ui_call("DisplayMessage", "Microphone unavailable")
        time.sleep(1)
        return ""

    query = ""
    try:
        print('recognizing')
        ui_call("DisplayMessage", "recognizing....")
        if os.environ.get("JARVIS_OFFLINE") in ("1", "true", "True"):
            raise ConnectionError("JARVIS_OFFLINE mode enabled")
        query = r.recognize_google(audio, language='en-in')
        print(f"user said (Google ASR): {query}")
    except Exception as e:
        print(f"Online ASR unavailable or offline ({e}). Using offline Vosk ASR (16kHz PCM)...")
        try:
            query = _recognize_vosk_cached(audio)
            print(f"user said (Offline Vosk): {query}")
        except Exception as ve:
            print(f"Offline speech recognition failed: {ve}")
            query = ""

    if query:
        ui_call("DisplayMessage", query)
        time.sleep(0.5)
        return query.lower()

    return ""


# ---------------------------------------------------------------------------
#  Confirmation for destructive actions (works for both voice and typed input)
# ---------------------------------------------------------------------------

_pending_action = None
_pending_lock = threading.Lock()
_CONFIRM_WORDS = {"yes", "confirm", "yes confirm", "do it", "go ahead", "proceed", "yes please", "sure"}
_CANCEL_WORDS = {"no", "cancel", "stop", "abort", "don't", "dont", "no thanks"}
CONFIRM_TIMEOUT_S = 60


def request_confirmation(description, fn, *args, **kwargs):
    """Holds a destructive action until the user says/types 'confirm'."""
    global _pending_action
    with _pending_lock:
        _pending_action = {"description": description, "fn": fn, "args": args,
                           "kwargs": kwargs, "at": time.time()}
    speak(f"Please confirm: {description}. Say or type confirm to proceed, or cancel.")


def _handle_pending_confirmation(query):
    """Returns True when the query answered a pending confirmation."""
    global _pending_action
    with _pending_lock:
        action = _pending_action
        if action is None:
            return False
        if time.time() - action["at"] > CONFIRM_TIMEOUT_S:
            _pending_action = None
            return False
        q = query.strip().lower().rstrip(".!")
        if q in _CONFIRM_WORDS:
            _pending_action = None
        elif q in _CANCEL_WORDS:
            _pending_action = None
            action = None
        else:
            # Any other command cancels the pending action and is processed normally.
            _pending_action = None
            speak("Previous action cancelled.")
            return False
    if action is None:
        speak("Cancelled.")
        return True
    try:
        action["fn"](*action["args"], **action["kwargs"])
    except Exception as e:
        speak(f"Action failed: {e}")
    return True


def has_pending_confirmation():
    return _pending_action is not None


# ---------------------------------------------------------------------------
#  Direct OS shortcuts (outside the 10 routed intent classes)
# ---------------------------------------------------------------------------

_ROUTED_TARGETS = re.compile(r"\b(whatsapp|mail|email|gmail|outlook|inbox|file|files|folder|directory|document|adb)\b")


def _direct_shortcut(query):
    """Fast handlers for app launching, media, calls and screen reading. Returns True if handled."""
    q = query
    if re.search(r"\b(mail|email|inbox)\s+(brief|briefing)\b", q) or re.search(r"\bbrief me\b.*\b(mail|mails|email|emails|inbox)\b", q) \
            or re.search(r"\b(mails?|emails?)\b.*\b(last|past)\s+\d+\s+hours?\b", q):
        from engine.mail_brief import run_mail_brief
        m = re.search(r"\b(\d+)\s+hours?\b", q)
        if m:
            os.environ["MAIL_BRIEF_HOURS"] = m.group(1)
        speak("Checking your Gmail and Outlook now.")
        run_mail_brief(speak_it=True)
        return True
    m = re.match(r"^(read|open and read|summari[sz]e|analy[sz]e)\s+(the\s+)?file\s+(.+)$", query)
    if m and ("/" in m.group(3) or "~" in m.group(3)):
        from engine.file_reader import readLocalFile
        readLocalFile(m.group(3))
        return True
    if re.search(r"\b(read|scan|ocr|what'?s on|what is on|summari[sz]e)\b.*\bscreen\b", q):
        from engine.screen_ocr import readScreen
        readScreen(q)
        return True
    from engine.weather import WEATHER_RE, LOCATION_RE, weatherCommand, locationCommand
    if LOCATION_RE.search(q):
        return locationCommand(q)
    if WEATHER_RE.search(q) and not re.search(r"\b(code|program|app|project|website|presentation|assignment)\b", q):
        return weatherCommand(q)
    from engine.code_writer import is_write_code_request, writeCodeInEditor
    if is_write_code_request(q):
        writeCodeInEditor(q)
        return True
    if re.match(r"^(open|launch|start)\s+vscode$", q):
        from engine.code_writer import open_in_vscode
        speak("Opening VS Code" if open_in_vscode(os.path.expanduser("~")) else
              "I couldn't find VS Code. Move Visual Studio Code into your Applications folder and try again.")
        return True
    m = re.search(r"\byoutube\b.*\bplay\s+(.+)$", q)
    if m:
        from engine.features import PlayYoutube
        PlayYoutube("play " + m.group(1) + " on youtube")
        return True
    if re.search(r"\bplay\b.+\bon youtube\b", q) or re.match(r"^play\s+(?!.*\b(adb|whatsapp)\b)\S", q):
        from engine.features import PlayYoutube
        PlayYoutube(q if "on youtube" in q else q + " on youtube")
        return True
    if re.match(r"^(open|launch|start)\s+(google\s+)?chrome\b", q) or re.match(r"^(search|google)\s+.+\s+(on|in)\s+chrome$", q):
        from engine.features import openChromeBrowser, chromeSearch
        if q.startswith(("search", "google")) or " search " in f" {q} ":
            chromeSearch(q)
        else:
            openChromeBrowser(q)
        return True
    if re.match(r"^(open|launch|start)\s+\S", q) and not _ROUTED_TARGETS.search(q) and len(q.split()) <= 6:
        from engine.features import openCommand
        openCommand(q)
        return True
    if re.search(r"\b(phone call|video call)\b", q) or (re.match(r"^(send message|call)\s+(to\s+)?[a-z]", q) and not re.search(r"\b(adb|whatsapp|android)\b", q)):
        _contact_flow(q)
        return True
    return False


def _contact_flow(query):
    from engine.features import findContact, whatsApp, makeCall, sendMessage
    contact_no, name = findContact(query)
    if contact_no == 0:
        return
    speak("Which mode do you want to use, WhatsApp or mobile?")
    preference = takecommand()
    if "mobile" in preference:
        if "send message" in query or "sms" in query:
            speak("What message should I send?")
            msg = takecommand()
            if msg:
                sendMessage(msg, contact_no, name)
        elif "call" in query:
            makeCall(name, contact_no)
        else:
            speak("Please try again.")
    elif "whatsapp" in preference:
        if "send message" in query:
            speak("What message should I send?")
            whatsApp(contact_no, takecommand(), "message", name)
        elif "video call" in query:
            whatsApp(contact_no, "", "video call", name)
        else:
            whatsApp(contact_no, "", "call", name)
    else:
        speak("I did not catch WhatsApp or mobile. Please try again.")


@eel.expose
def allCommands(message=1):
    # Live GUI sessions have open WebSockets: offload execution so Gevent stays responsive.
    if getattr(eel, "_websockets", None):
        threading.Thread(target=_execute_command, args=(message,), daemon=True).start()
        return
    _execute_command(message)


def _normalize(query):
    query = str(query).lower().strip()
    query = re.sub(r"^(hey\s+)?jarvis[,\s]+", "", query)
    for typo in ['opem', 'opn', 'opne', 'oppen', 'opeen', 'opan']:
        query = re.sub(rf"\b{typo}\b", "open", query)
    for typo, fix in [('wite', 'write'), ('wwrite', 'write'), ('wrte', 'write'), ('pyhton', 'python'),
                      ('pythn', 'python'), ('chrom', 'chrome'), ('youtub', 'youtube')]:
        query = re.sub(rf"\b{typo}\b", fix, query)
    # "vs code", "vs coede", "visual studio code" -> "vscode"
    query = re.sub(r"\b(visual\s+studio\s+code|vs\s*-?\s*co+e?d+e?|v\.?s\.?\s+code)\b", "vscode", query)
    # polite wrappers: "can you open X for me" -> "open X"
    query = re.sub(r"^(can|could|would|will)\s+you\s+(please\s+)?", "", query)
    query = re.sub(r"^please\s+", "", query)
    query = re.sub(r"\s+(for me|please)\s*[?.!]*$", "", query)
    return query.strip()


def _execute_command(message=1):
    with _command_lock:
        if message == 1:
            query = takecommand()
            if query == "":
                speak("Microphone did not catch a command. Please try again or type in the chat box.")
                ui_call("ShowHood")
                return
            ui_call("senderText", query)
        else:
            query = str(message)
            ui_call("senderText", query)

        query = _normalize(query)
        try:
            if not query:
                pass
            elif _handle_pending_confirmation(query):
                pass
            elif _direct_shortcut(query):
                pass
            else:
                # Semantic intent router: S-BERT -> local Llama 3 -> Regex
                from engine.semantic_router import get_semantic_router
                if not get_semantic_router().process_and_execute(query):
                    from engine.features import chatBot
                    chatBot(query)
        except Exception as e:
            import traceback
            print(f"Error executing command: {e}")
            traceback.print_exc()
            speak("Sorry, something went wrong while running that command.")

        ui_call("ShowHood")
