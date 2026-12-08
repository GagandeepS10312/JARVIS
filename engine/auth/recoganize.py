"""
Face gate: Haar cascade detection + LBPH recognition + eye-blink liveness.

Unlock rule (fails closed):
  * the same enrolled identity matches on JARVIS_FACE_CONSECUTIVE consecutive frames
    (LBPH distance < JARVIS_FACE_THRESHOLD), and
  * when JARVIS_FACE_LIVENESS is on (default), the user blinks at least once while
    their face is tracked: eyes open -> eyes closed (1-8 frames) -> eyes open.
    A printed photo or a still image on a phone never blinks.
  * otherwise access is denied after JARVIS_FACE_TIMEOUT seconds.

Each attempt is appended to docs/face_auth_log.jsonl (result, seconds to unlock,
best LBPH distance, whether a blink was seen) so login time can be reported.
"""

import os
import json
import time
import base64
import platform
import threading

import cv2

skip_auth_event = threading.Event()
cancel_scan_event = threading.Event()   # stop scanning WITHOUT unlocking (frees the camera for registration)
scan_active = threading.Event()
last_result = {"value": None}

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AUTH_DIR = os.path.join(ROOT, "engine", "auth")
MODEL_PATH = os.path.join(AUTH_DIR, "trainer", "trainer.yml")
FACE_CASCADE = os.path.join(AUTH_DIR, "haarcascade_frontalface_default.xml")


def cancel_scan(wait_s=4.0):
    """Stops a running face scan without unlocking and waits until the camera is released."""
    if not scan_active.is_set():
        return True
    cancel_scan_event.set()
    deadline = time.time() + wait_s
    while scan_active.is_set() and time.time() < deadline:
        time.sleep(0.05)
    return not scan_active.is_set()


def AuthenticateFace():
    scan_active.set()
    try:
        return _authenticate_face()
    finally:
        scan_active.clear()
        cancel_scan_event.clear()


def request_skip_auth():
    """Signals an active AuthenticateFace scan to unlock immediately (manual unlock)."""
    skip_auth_event.set()


def _env_flag(name, default="1"):
    return os.environ.get(name, default) not in ("0", "false", "False", "off", "")


def _eye_cascade():
    names = ["haarcascade_eye_tree_eyeglasses.xml", "haarcascade_eye.xml"]
    dirs = [AUTH_DIR, getattr(getattr(cv2, "data", None), "haarcascades", "")]
    for d in dirs:
        for n in names:
            p = os.path.join(d, n) if d else ""
            if p and os.path.exists(p):
                c = cv2.CascadeClassifier(p)
                if not c.empty():
                    return c
    return None


def _enrolled_names():
    """Label -> name, from engine/auth/users.json (written by the Register button).
    Override with JARVIS_FACE_NAMES="1:ayush,2:apple"."""
    names = {1: "ayush", 2: "apple"}
    try:
        with open(os.path.join(AUTH_DIR, "users.json"), encoding="utf-8") as f:
            names.update({int(k): str(v) for k, v in json.load(f).items()})
    except Exception:
        pass
    raw = os.environ.get("JARVIS_FACE_NAMES", "")
    for part in raw.split(","):
        if ":" in part:
            k, v = part.split(":", 1)
            if k.strip().isdigit():
                names[int(k.strip())] = v.strip()
    return names


class BlinkDetector:
    """
    Tiny state machine over per-frame "are the eyes visible?" readings.
    A blink = >= min_open open frames, then 1..max_closed closed frames, then open again.
    """

    def __init__(self, min_open=2, max_closed=8):
        self.min_open = min_open
        self.max_closed = max_closed
        self.reset()

    def reset(self):
        self.open_run = 0
        self.closed_run = 0
        self.armed = False   # saw enough open frames
        self.blinks = 0

    def update(self, eyes_visible):
        """Feed one frame. Returns True on the frame a blink completes."""
        if eyes_visible:
            completed = self.armed and 1 <= self.closed_run <= self.max_closed
            if self.closed_run > self.max_closed:
                self.armed = False  # eyes were hidden too long (looked away / covered)
                self.open_run = 0
            self.closed_run = 0
            self.open_run += 1
            if self.open_run >= self.min_open:
                self.armed = True
            if completed:
                self.blinks += 1
                self.open_run = 1
                return True
            return False
        if self.armed:
            self.closed_run += 1
        self.open_run = 0
        return False


def _log_attempt(entry):
    try:
        path = os.path.join(ROOT, "docs", "face_auth_log.jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass


def _authenticate_face():
    skip_auth_event.clear()
    cancel_scan_event.clear()
    t_start = time.time()
    try:
        from engine.command import ui_call
    except Exception:
        ui_call = None

    def ui(fn, *args):
        if ui_call is not None:
            try:
                ui_call(fn, *args)
            except Exception:
                pass

    if not os.path.exists(MODEL_PATH):
        print(f"Face model not found at {MODEL_PATH}. Run: python -m engine.auth.samples, then python -m engine.auth.trainer")
        ui("DisplayMessage", "Face model not trained yet. Enroll your face first (see README).")
        _log_attempt({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "result": "no_model"})
        return 0

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(MODEL_PATH)
    faceCascade = cv2.CascadeClassifier(FACE_CASCADE)
    if faceCascade.empty():
        faceCascade = cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"))

    match_threshold = float(os.environ.get("JARVIS_FACE_THRESHOLD", "60"))
    required_hits = int(os.environ.get("JARVIS_FACE_CONSECUTIVE", "3"))
    timeout_s = float(os.environ.get("JARVIS_FACE_TIMEOUT", "15"))
    liveness_on = _env_flag("JARVIS_FACE_LIVENESS", "1")
    eyeCascade = _eye_cascade() if liveness_on else None
    if liveness_on and eyeCascade is None:
        print("Eye cascade not found; blink liveness cannot run. Access denied (set JARVIS_FACE_LIVENESS=0 to skip).")
        _log_attempt({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "result": "no_eye_cascade"})
        return 0

    names = _enrolled_names()
    font = cv2.FONT_HERSHEY_SIMPLEX

    if platform.system() == 'Windows':
        cam = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    else:
        cam = cv2.VideoCapture(0)
    cam.set(3, 640)
    cam.set(4, 480)

    if not cam.isOpened():
        print("Face authentication camera unavailable. Access denied.")
        cam.release()
        _log_attempt({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "result": "no_camera"})
        return 0

    minW, minH = 64, 48
    consecutive_hits = 0
    identity_ok = False
    blink = BlinkDetector()
    blink_seen = not liveness_on
    prompted_blink = False
    best_distance = None
    matched_name = None
    flag = 0
    result = "timeout"
    is_macos_bg = (platform.system() == 'Darwin' and threading.current_thread() is not threading.main_thread())
    frame_idx = 0

    while True:
        if skip_auth_event.is_set():
            print("Face authentication bypassed via UI unlock.")
            flag, result = 1, "manual_unlock"
            break

        if cancel_scan_event.is_set():
            print("Face scan paused for new user registration.")
            flag, result = 0, "cancelled"
            break

        if time.time() - t_start > timeout_s:
            print("Face authentication timeout reached. Access denied.")
            result = "liveness_failed" if identity_ok and not blink_seen else "timeout"
            flag = 0
            break

        ret, img = cam.read()
        if not ret or img is None:
            time.sleep(0.05)
            continue

        frame_idx += 1
        h_raw, w_raw = img.shape[:2]
        if w_raw > 640:
            scale = 640.0 / w_raw
            img = cv2.resize(img, (640, max(1, int(h_raw * scale))), interpolation=cv2.INTER_AREA)

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = faceCascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=5, minSize=(minW, minH))

        if len(faces) == 0:
            consecutive_hits = 0
            if liveness_on and not blink_seen:
                blink.reset()

        # Track the largest face only, so a second face in frame can't contribute a blink.
        for (x, y, w, h) in sorted(faces, key=lambda f: f[2] * f[3], reverse=True)[:1]:
            cv2.rectangle(img, (x, y), (x + w, y + h), (0, 255, 0), 2)
            label, distance = recognizer.predict(gray[y:y + h, x:x + w])
            best_distance = distance if best_distance is None else min(best_distance, distance)

            if distance < match_threshold and label in names:
                name = names[label]
                consecutive_hits += 1
                matched_name = name
            else:
                name = "unknown"
                consecutive_hits = 0
                if liveness_on and not blink_seen:
                    blink.reset()
            if consecutive_hits >= required_hits:
                identity_ok = True

            if liveness_on and not blink_seen and consecutive_hits > 0:
                roi = gray[y:y + int(h * 0.55), x:x + w]
                eyes = eyeCascade.detectMultiScale(roi, scaleFactor=1.1, minNeighbors=6,
                                                   minSize=(max(12, w // 10), max(12, w // 10)))
                if blink.update(len(eyes) > 0):
                    blink_seen = True
                    print("Liveness: blink detected.")
                if identity_ok and not prompted_blink and not blink_seen:
                    prompted_blink = True
                    ui("DisplayMessage", "Face recognised. Please blink to confirm you're live.")

            status = "live" if blink_seen else "blink"
            cv2.putText(img, f"{name} {round(max(0, 100 - distance))}%", (x + 5, y - 5), font, 0.8, (255, 255, 255), 2)
            if liveness_on:
                cv2.putText(img, status, (x + 5, y + h - 5), font, 0.7, (255, 255, 0), 1)

        if identity_ok and blink_seen:
            flag, result = 1, "unlocked"

        if not is_macos_bg:
            try:
                cv2.imshow('camera', img)
                cv2.waitKey(10)
            except Exception:
                time.sleep(0.03)
        else:
            # Never call cv2.imshow off the macOS main thread; stream a small preview to the UI.
            if frame_idx % 5 == 1:
                try:
                    preview = cv2.resize(img, (320, max(1, int(img.shape[0] * (320.0 / img.shape[1])))),
                                         interpolation=cv2.INTER_AREA)
                    ok, buf = cv2.imencode('.jpg', preview, [cv2.IMWRITE_JPEG_QUALITY, 60])
                    if ok:
                        ui("updateCameraPreview", "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode('ascii'))
                except Exception:
                    pass
            time.sleep(0.03)

        if flag == 1:
            break

    cam.release()
    if not is_macos_bg:
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass

    elapsed = round(time.time() - t_start, 3)
    _log_attempt({
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "result": result, "seconds": elapsed,
        "user": matched_name if flag and result == "unlocked" else None,
        "best_lbph_distance": round(float(best_distance), 2) if best_distance is not None else None,
        "liveness": liveness_on, "blink_seen": bool(blink_seen and liveness_on),
        "threshold": match_threshold,
    })
    if result == "liveness_failed":
        ui("DisplayMessage", "Face matched but no blink was detected. Please retry and blink naturally.")
    print(f"Face auth result={result} in {elapsed}s")
    last_result["value"] = result
    return flag
