import os
import socket
import subprocess
import threading
import time
import platform
import eel

from engine.features import *  # noqa: F401, F403
from engine.command import *   # noqa: F401, F403
from engine.command import register_gevent_hub, ui_call
from engine import email_engine as _email_engine  # noqa: F401 - register @eel.expose
from engine import whatsapp_engine as _whatsapp_engine  # noqa: F401 - register @eel.expose
from engine import file_reader as _file_reader  # noqa: F401 - register @eel.expose (file uploads)
from engine import mail_brief as _mail_brief  # noqa: F401 - register @eel.expose (startup mail brief)
from engine.claude_engine import queryClaudeInApp as _queryClaudeInApp, is_offline  # noqa: F401 - register @eel.expose
from engine.auth import recoganize
from engine.auth import enroll as _enroll  # noqa: F401 - register @eel.expose (new user registration)

def _lite_mode():
    from engine.config import LITE_MODE
    return LITE_MODE


_startup_lock = threading.Lock()
_startup_started = False
_auth_lock = threading.Lock()
_auth_running = False
_face_auth_state = "pending"


def _wait_for_server(host="127.0.0.1", port=8000, timeout=3.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.2):
                return True
        except OSError:
            time.sleep(0.05)
    return False


_failed_pin_attempts = {"n": 0, "until": 0.0}


def check_unlock_pin(pin):
    """
    Manual unlock fallback. If JARVIS_UNLOCK_PIN is set, the PIN must match
    (5 wrong tries -> 60 s lockout). If no PIN is configured, manual unlock is
    allowed unless JARVIS_ALLOW_MANUAL_UNLOCK=0.
    """
    import hmac
    expected = os.environ.get("JARVIS_UNLOCK_PIN", "").strip()
    if not expected:
        return os.environ.get("JARVIS_ALLOW_MANUAL_UNLOCK", "1") not in ("0", "false", "False")
    if time.time() < _failed_pin_attempts["until"]:
        return False
    if hmac.compare_digest(str(pin).strip(), expected):
        _failed_pin_attempts["n"] = 0
        return True
    _failed_pin_attempts["n"] += 1
    if _failed_pin_attempts["n"] >= 5:
        _failed_pin_attempts.update(n=0, until=time.time() + 60)
    return False


def _complete_unlock(greeting=True):
    global _face_auth_state
    _face_auth_state = "unlocked"
    _enroll.mark_unlocked()
    ui_call("hideLoader")
    ui_call("hideFaceAuth")
    if greeting:
        speak("Face Authentication Successful")
    ui_call("hideFaceAuthSuccess")
    if greeting:
        speak("Hello, Welcome Sir, How can i Help You")
    ui_call("hideStart")
    playAssistantSound()
    print("Dashboard load completed.")
    # Gmail + Outlook brief of the last 12 hours, shown in a small pop-up
    _mail_brief.start_startup_brief()


def _run_face_scan(announce=True):
    global _auth_running, _face_auth_state
    with _auth_lock:
        if _auth_running:
            return
        _auth_running = True
    try:
        _face_auth_state = "scanning"
        ui_call("hideLoader")
        if announce:
            speak("Ready for Face Authentication")
        print("Starting face authentication...")
        flag = recoganize.AuthenticateFace()
        print(f"Face authentication completed. flag={flag}")
        if flag == 1:
            _complete_unlock(greeting=True)
        elif recoganize.last_result.get("value") == "cancelled":
            _face_auth_state = "registering"
            print("Face scan paused for registration.")
        else:
            _face_auth_state = "failed"
            print("Authentication failed!")
            ui_call("showFaceAuthFailed")
            speak("Face Authentication Failed. You can retry or unlock manually.")
    finally:
        with _auth_lock:
            _auth_running = False


def _after_lock_screen_registration():
    """New user registered from the lock screen: start a fresh face scan so they can unlock."""
    if _face_auth_state != "unlocked" and not _auth_running:
        threading.Thread(target=_run_face_scan, args=(False,), daemon=True).start()


_enroll.configure(pin_checker=lambda pin: check_unlock_pin(pin),
                  is_unlocked=lambda: _face_auth_state == "unlocked",
                  after_register=_after_lock_screen_registration)


def run_startup_sequence():
    global _startup_started
    with _startup_lock:
        if _startup_started:
            return
        _startup_started = True

    time.sleep(0.15)
    if platform.system() == 'Windows' and os.path.exists('device.bat'):
        subprocess.call([r'device.bat'])
    else:
        print("Skipping device.bat (Windows-only batch script) on macOS.")

    if os.environ.get("JARVIS_SKIP_FACE_AUTH") in ("1", "true", "True"):
        print("JARVIS_SKIP_FACE_AUTH=1 set; unlocking dashboard directly.")
        _complete_unlock(greeting=False)
        return

    _run_face_scan(announce=True)


def start():
    eel.init("www")

    @eel.expose
    def init():
        threading.Thread(target=run_startup_sequence, daemon=True).start()

    @eel.expose
    def retryFaceAuth():
        if not _auth_running:
            threading.Thread(target=_run_face_scan, args=(False,), daemon=True).start()

    @eel.expose
    def unlockDashboard(pin=""):
        if not check_unlock_pin(pin):
            print("Manual unlock refused: wrong PIN.")
            return False
        recoganize.request_skip_auth()
        if not _auth_running:
            threading.Thread(target=_complete_unlock, args=(False,), daemon=True).start()
        return True

    @eel.expose
    def getAppStatus():
        return {
            "status": "ok",
            "offline": is_offline(),
            "face_auth_state": _face_auth_state,
            "lite": _lite_mode(),
            "websockets": len(getattr(eel, "_websockets", [])),
            "exposed_functions": sorted(list(getattr(eel, "_exposed_functions", {}).keys())),
        }

    playAssistantSound()

    def _run_eel_server():
        import gevent
        register_gevent_hub(gevent.get_hub())
        eel.start('index.html', mode=None, host='localhost', port=8000, block=True)

    # Load the S-BERT router model in the background so the first command is fast.
    from engine.semantic_router import warm_up_router_async
    warm_up_router_async()

    from engine.config import LITE_MODE, total_ram_gb
    print(f"Performance profile: {'LITE' if LITE_MODE else 'FULL'} "
          f"({total_ram_gb():.0f} GB RAM; set JARVIS_LITE=0 or 1 in .env to override)")
    print("Starting Eel web server in a background thread...")
    server_thread = threading.Thread(target=_run_eel_server, daemon=True)
    server_thread.start()

    if not _wait_for_server("127.0.0.1", 8000, timeout=3.0):
        print("Warning: Eel server did not bind port 8000 within 3s.")

    # Fallback timer in case JS eel.init() handshake hasn't fired within 3s
    def _fallback_trigger():
        time.sleep(3.0)
        if not _startup_started:
            run_startup_sequence()

    threading.Thread(target=_fallback_trigger, daemon=True).start()

    if os.environ.get("JARVIS_HEADLESS") in ("1", "true", "True"):
        print("Running in headless server mode on http://localhost:8000/index.html")
        while True:
            time.sleep(1.0)

    import webview
    print("Launching native Desktop App Window via PyWebView...")
    try:
        webview.create_window(
            'J.A.R.V.I.S. Desktop OS Assistant',
            'http://localhost:8000/index.html',
            width=1280,
            height=800,
            resizable=True,
        )
        webview.start()
    except Exception as e:
        print(f"PyWebView error ({e}); opening http://localhost:8000/index.html in browser fallback...")
        if platform.system() == 'Darwin':
            subprocess.Popen(['open', 'http://localhost:8000/index.html'])
        else:
            import webbrowser
            webbrowser.open('http://localhost:8000/index.html')
        while True:
            time.sleep(1.0)