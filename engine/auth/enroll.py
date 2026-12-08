"""
New user registration from the Jarvis window.

Captures face samples with live preview, saves them as
engine/auth/samples/face.<id>.<n>.jpg, stores the name in engine/auth/users.json,
and retrains trainer/trainer.yml on everyone's samples.

Only works after the dashboard is unlocked, so nobody can register
themselves from the lock screen.
"""
import os
import re
import json
import time
import base64
import threading

import cv2
import numpy as np
import eel

AUTH_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLES_DIR = os.path.join(AUTH_DIR, "samples")
MODEL_PATH = os.path.join(AUTH_DIR, "trainer", "trainer.yml")
USERS_PATH = os.path.join(AUTH_DIR, "users.json")
FACE_CASCADE = os.path.join(AUTH_DIR, "haarcascade_frontalface_default.xml")
DEFAULT_USERS = {1: "ayush", 2: "apple"}

SAMPLES_PER_USER = int(os.environ.get("JARVIS_ENROLL_SAMPLES", "60"))
ENROLL_TIMEOUT_S = 45

_state = {"unlocked": False, "running": False, "cancel": False}
_lock = threading.Lock()
_hooks = {"pin_checker": None, "is_unlocked": None, "after_register": None}


def mark_unlocked():
    _state["unlocked"] = True


def configure(pin_checker=None, is_unlocked=None, after_register=None):
    """Called by main.py: shares its PIN check and unlock state with registration."""
    _hooks.update(pin_checker=pin_checker, is_unlocked=is_unlocked, after_register=after_register)


def _dashboard_unlocked():
    if _hooks["is_unlocked"]:
        try:
            return bool(_hooks["is_unlocked"]())
        except Exception:
            pass
    return _state["unlocked"]


@eel.expose
def registrationNeedsPin():
    """True when the PIN box should be shown: on the lock screen with JARVIS_UNLOCK_PIN set."""
    return (not _dashboard_unlocked()) and bool(os.environ.get("JARVIS_UNLOCK_PIN", "").strip())


@eel.expose
def registrationMode():
    return "lock" if not _dashboard_unlocked() else "dashboard"


# ---------------------------------------------------------------- users file

def load_users():
    users = dict(DEFAULT_USERS)
    try:
        with open(USERS_PATH, encoding="utf-8") as f:
            users.update({int(k): str(v) for k, v in json.load(f).items()})
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"[ENROLL] users.json unreadable: {e}")
    return users


def _save_users(users):
    tmp = USERS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({str(k): v for k, v in sorted(users.items())}, f, indent=2)
    os.replace(tmp, USERS_PATH)


def _sample_ids():
    ids = set()
    if os.path.isdir(SAMPLES_DIR):
        for f in os.listdir(SAMPLES_DIR):
            m = re.match(r"face\.(\d+)\.\d+\.jpg$", f)
            if m:
                ids.add(int(m.group(1)))
    return ids


def _next_id(users):
    return max(set(users) | _sample_ids() | {0}) + 1


# ---------------------------------------------------------------- training

def train_model():
    """Retrains the LBPH model on every saved sample. Returns number of samples used."""
    detector = cv2.CascadeClassifier(FACE_CASCADE)
    faces, ids = [], []
    for f in sorted(os.listdir(SAMPLES_DIR)):
        m = re.match(r"face\.(\d+)\.\d+\.jpg$", f)
        if not m:
            continue
        img = cv2.imread(os.path.join(SAMPLES_DIR, f), cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        found = detector.detectMultiScale(img)
        if len(found):
            for (x, y, w, h) in found:
                faces.append(img[y:y + h, x:x + w])
                ids.append(int(m.group(1)))
        else:
            faces.append(img)  # the sample is already a face crop
            ids.append(int(m.group(1)))
    if not faces:
        raise RuntimeError("No face samples to train on.")
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.train(faces, np.array(ids))
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    tmp = MODEL_PATH + ".tmp.yml"
    recognizer.write(tmp)
    os.replace(tmp, MODEL_PATH)
    return len(faces)


# ---------------------------------------------------------------- capture

def _ui(fn, *args):
    try:
        from engine.command import ui_call
        ui_call(fn, *args)
    except Exception:
        pass


def _status(text, percent=0, state="running"):
    if not text.startswith("Capturing") or text.endswith(f"{SAMPLES_PER_USER}/{SAMPLES_PER_USER}"):
        print(f"[ENROLL] {text}")
    _ui("enrollStatus", text, int(percent), state)


def _already_registered_as(gray_face, users):
    """Name of an existing user this face already matches closely, if any."""
    if not os.path.exists(MODEL_PATH):
        return None
    try:
        rec = cv2.face.LBPHFaceRecognizer_create()
        rec.read(MODEL_PATH)
        label, dist = rec.predict(gray_face)
        if dist < 45 and label in users:
            return users[label]
    except Exception:
        pass
    return None


def _capture_and_train(name):
    users = load_users()
    new_id = _next_id(users)
    detector = cv2.CascadeClassifier(FACE_CASCADE)
    cam = cv2.VideoCapture(0)
    cam.set(3, 640)
    cam.set(4, 480)
    if not cam.isOpened():
        _status("Camera unavailable. Close other apps using the camera and allow Camera access for Jarvis.", 0, "error")
        return
    saved, frame_no, warned = [], 0, False
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    start = time.time()
    _status(f"Look at the camera, {name}. Slowly turn your head a little left and right.", 0)
    try:
        while len(saved) < SAMPLES_PER_USER:
            if _state["cancel"]:
                for p in saved:
                    try:
                        os.remove(p)
                    except OSError:
                        pass
                _status("Registration cancelled. Nothing was saved.", 0, "cancelled")
                return
            if time.time() - start > ENROLL_TIMEOUT_S:
                for p in saved:
                    try:
                        os.remove(p)
                    except OSError:
                        pass
                _status("Couldn't see a face clearly enough. Sit facing the camera in good light and try again.", 0, "error")
                return
            ok, img = cam.read()
            if not ok or img is None:
                time.sleep(0.05)
                continue
            frame_no += 1
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            faces = detector.detectMultiScale(gray, 1.3, 5, minSize=(90, 90))
            msg = None
            if len(faces) == 1:
                x, y, w, h = faces[0]
                crop = gray[y:y + h, x:x + w]
                if not warned:
                    other = _already_registered_as(crop, users)
                    warned = True
                    if other:
                        _ui("enrollNotice", f"Note: this face looks like '{other}', who is already registered.")
                if frame_no % 2 == 0:  # every other frame -> more variety between samples
                    path = os.path.join(SAMPLES_DIR, f"face.{new_id}.{len(saved) + 1}.jpg")
                    cv2.imwrite(path, crop)
                    saved.append(path)
                cv2.rectangle(img, (x, y), (x + w, y + h), (255, 200, 0), 2)
            elif len(faces) > 1:
                msg = "Only one person in front of the camera, please."
            preview = cv2.flip(img, 1)
            ok, buf = cv2.imencode(".jpg", cv2.resize(preview, (480, 360)), [cv2.IMWRITE_JPEG_QUALITY, 60])
            if ok:
                _ui("enrollPreview", "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii"))
            pct = len(saved) * 90 // SAMPLES_PER_USER
            _status(msg or f"Capturing face samples... {len(saved)}/{SAMPLES_PER_USER}", pct)
    finally:
        cam.release()

    _status("Training the face model...", 92, "training")
    try:
        n = train_model()
    except Exception as e:
        for p in saved:
            try:
                os.remove(p)
            except OSError:
                pass
        _status(f"Training failed: {e}", 0, "error")
        return
    users[new_id] = name
    _save_users(users)
    _status(f"{name} is registered (user {new_id}). Jarvis will recognise them at the next unlock.", 100, "done")
    try:
        from engine.command import speak
        speak(f"New user {name} registered successfully.", chat=False)
    except Exception:
        pass
    print(f"[ENROLL] trained on {n} samples")


# ---------------------------------------------------------------- UI entry points

@eel.expose
def listRegisteredUsers():
    users = load_users()
    present = _sample_ids()
    return [{"id": k, "name": v} for k, v in sorted(users.items()) if k in present]


@eel.expose
def registerNewUser(name, pin=""):
    name = re.sub(r"\s+", " ", str(name or "")).strip()
    from_lock_screen = not _dashboard_unlocked()
    if from_lock_screen:
        checker = _hooks["pin_checker"]
        if checker is None or not checker(pin):
            if not os.environ.get("JARVIS_UNLOCK_PIN", "").strip():
                return {"ok": False, "message": "Registering from the lock screen is turned off. Unlock Jarvis first, "
                                               "or set JARVIS_UNLOCK_PIN in the .env file."}
            return {"ok": False, "message": "Wrong PIN (or too many tries: wait a minute). Enter the unlock PIN to register from this screen."}
    if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{0,29}", name):
        return {"ok": False, "message": "Enter a name using letters only (up to 30 characters)."}
    if any(v.lower() == name.lower() for k, v in load_users().items() if k in _sample_ids()):
        return {"ok": False, "message": f"'{name}' is already registered. Use a different name."}
    with _lock:
        if _state["running"]:
            return {"ok": False, "message": "A registration is already running."}
        _state.update(running=True, cancel=False)

    def run():
        try:
            if from_lock_screen:
                from engine.auth import recoganize
                _status("Pausing the face scan...", 0)
                if not recoganize.cancel_scan():
                    _status("The camera is busy with the face scan. Wait a moment and try again.", 0, "error")
                    return
            _capture_and_train(name)
        except Exception as e:
            _status(f"Registration failed: {e}", 0, "error")
        finally:
            _state["running"] = False

    threading.Thread(target=run, daemon=True).start()
    return {"ok": True, "message": "Starting camera..."}


@eel.expose
def registrationClosed():
    """Modal closed: on the lock screen, resume face scanning."""
    if not _dashboard_unlocked() and not _state["running"] and _hooks["after_register"]:
        _hooks["after_register"]()
    return True


@eel.expose
def cancelRegistration():
    if _state["running"]:
        _state["cancel"] = True
    return True
