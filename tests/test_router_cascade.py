"""
Tests for the S-BERT -> Llama 3 -> Regex routing cascade, the confirmation gate for
destructive actions, blink liveness, screen OCR and honest ADB reporting.
S-BERT and Ollama are mocked so these run anywhere, offline.
"""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
os.environ.setdefault("JARVIS_ROUTE_LOG", "0")

import eel  # noqa: E402
for stub_name in ["senderText", "receiverText", "DisplayMessage", "ShowHood", "openEmailDraftingUI",
                  "openWhatsAppDraftingUI", "openEmailSummaryUI", "openWhatsAppSummaryUI"]:
    if not hasattr(eel, stub_name):
        setattr(eel, stub_name, MagicMock())

from engine.semantic_router import SemanticRouter, class_of, INTENT_CLASSES, CLASS_OF  # noqa: E402


def make_router(sbert=None, llm=None):
    """Router with S-BERT / Llama 3 replaced by fakes."""
    r = SemanticRouter(load_model=False)
    if sbert is not None:
        r.initialized = True
        r.sbert_scores = lambda q: sbert(q)
    if llm is not None:
        r.llm_available = lambda: True
        r.route_intent_via_llama = lambda q: llm(q)
    else:
        r.llm_available = lambda: False
    return r


class TestTaxonomy(unittest.TestCase):
    def test_ten_intent_classes(self):
        self.assertEqual(len(INTENT_CLASSES), 10)
        self.assertEqual(set(CLASS_OF.values()), set(INTENT_CLASSES))

    def test_sub_intents_map_to_classes(self):
        self.assertEqual(class_of("REVIEW_CODE"), "CODE_ASSIST")
        self.assertEqual(class_of("FULL_CODING_LIFECYCLE"), "SCAFFOLD_PROJECT")
        self.assertEqual(class_of("DOCUMENT"), "PRESENTATION")


class TestCascadeOrder(unittest.TestCase):
    def test_confident_sbert_wins_first(self):
        llm = MagicMock(return_value=("WHATSAPP", ""))
        r = make_router(sbert=lambda q: [("WEB_RESEARCH", 0.81), ("ASSIGNMENT", 0.40)], llm=llm)
        res = r.route("tell me the newest findings in fusion energy")
        self.assertEqual(res["intent"], "WEB_RESEARCH")
        self.assertEqual(res["tier"], "sbert")
        llm.assert_not_called()

    def test_ambiguous_sbert_goes_to_llama(self):
        r = make_router(sbert=lambda q: [("ASSIGNMENT", 0.55), ("PRESENTATION", 0.53)],
                        llm=lambda q: ("PRESENTATION", "solar power"))
        res = r.route("something about solar power for class tomorrow")
        self.assertEqual(res["intent"], "PRESENTATION")
        self.assertEqual(res["tier"], "llama3")

    def test_small_margin_is_ambiguous(self):
        r = make_router(sbert=lambda q: [("SAFARI_EMAIL", 0.70), ("WHATSAPP", 0.69)],
                        llm=lambda q: ("WHATSAPP", ""))
        self.assertEqual(r.route("any new messages from riya")["tier"], "llama3")

    def test_regex_fallback_when_llm_unavailable(self):
        r = make_router(sbert=lambda q: [("ASSIGNMENT", 0.50), ("WEB_RESEARCH", 0.48)])
        res = r.route("research graph neural networks")
        self.assertEqual(res["intent"], "WEB_RESEARCH")
        self.assertEqual(res["tier"], "regex")

    def test_regex_fallback_when_llm_unsure(self):
        r = make_router(sbert=lambda q: [("ASSIGNMENT", 0.50)], llm=lambda q: (None, None))
        self.assertEqual(r.route("adb press home")["tier"], "regex")

    def test_regex_rule_vetoes_conflicting_sbert(self):
        # S-BERT thinks "pytest" means TEST_CODE, but this is clearly a shell command.
        r = make_router(sbert=lambda q: [("TEST_CODE", 0.80), ("SYSTEM_COMMAND", 0.60)])
        res = r.route("run command pip install pytest")
        self.assertEqual(res["intent_class"], "SYSTEM_COMMAND")
        self.assertEqual(res["tier"], "regex")

    def test_sbert_last_resort_before_chatbot(self):
        r = make_router(sbert=lambda q: [("SCAFFOLD_PROJECT", 0.50), ("ASSIGNMENT", 0.30)])
        res = r.route("i need a little inventory tracker thing")
        self.assertEqual(res["intent"], "SCAFFOLD_PROJECT")
        self.assertEqual(res["tier"], "sbert-low")

    def test_unrouted_query_returns_none(self):
        r = make_router(sbert=lambda q: [("ASSIGNMENT", 0.20)])
        self.assertIsNone(r.route("good morning")["intent"])

    def test_plain_question_goes_to_chat(self):
        llm = MagicMock()
        r = make_router(sbert=lambda q: [("SCAFFOLD_PROJECT", 0.70)], llm=llm)
        res = r.route("what is a transformer?")
        self.assertIsNone(res["intent"])
        self.assertEqual(res["tier"], "chat")
        llm.assert_not_called()

    def test_question_with_hard_rule_still_routes(self):
        r = make_router()
        self.assertEqual(r.route("can you check my gmail inbox")["intent_class"], "SAFARI_EMAIL")

    def test_works_without_sbert_or_llm(self):
        r = make_router()
        self.assertEqual(r.route("make a presentation on transformers")["intent_class"], "PRESENTATION")
        self.assertEqual(r.route("adb devices")["intent_class"], "ADB_AUTOMATION")

    def test_route_reports_latency(self):
        res = make_router().route("adb devices")
        self.assertIn("latency_ms", res)
        self.assertGreaterEqual(res["latency_ms"], 0)

    def test_llama_response_parsing(self):
        r = SemanticRouter(load_model=False)
        with patch("engine.claude_engine.get_installed_ollama_models", return_value=["llama3:latest"]), \
             patch("engine.claude_engine.queryOllama", return_value=" REVIEW_CODE: main.py\n"):
            self.assertEqual(r.route_intent_via_llama("look over main.py"), ("REVIEW_CODE", "main.py"))
        with patch("engine.claude_engine.get_installed_ollama_models", return_value=["llama3:latest"]), \
             patch("engine.claude_engine.queryOllama", return_value="NONE:"):
            self.assertEqual(r.route_intent_via_llama("hello"), (None, None))


class TestDispatcherAndConfirmation(unittest.TestCase):
    def setUp(self):
        import engine.command as cmd
        cmd._pending_action = None
        self.tmp = tempfile.mkdtemp(prefix="jarvis_confirm_")

    def _route_regex_only(self):
        r = make_router()
        return patch("engine.semantic_router.get_semantic_router", return_value=r)

    @patch("engine.command.speak")
    def test_delete_waits_for_confirm(self, _speak):
        from engine.command import allCommands
        target = os.path.join(self.tmp, "victim.txt")
        open(target, "w").write("x")
        with self._route_regex_only(), patch("engine.features.speak"):
            allCommands(f"delete file {target}")
            self.assertTrue(os.path.exists(target), "deleted without confirmation")
            allCommands("confirm")
        self.assertFalse(os.path.exists(target))

    @patch("engine.command.speak")
    def test_delete_cancel_keeps_file(self, _speak):
        from engine.command import allCommands
        target = os.path.join(self.tmp, "keep.txt")
        open(target, "w").write("x")
        with self._route_regex_only(), patch("engine.features.speak"):
            allCommands(f"delete file {target}")
            allCommands("cancel")
            allCommands("confirm")  # nothing pending any more
        self.assertTrue(os.path.exists(target))

    @patch("engine.command.speak")
    def test_risky_shell_needs_confirm_safe_runs(self, _speak):
        from engine.command import allCommands
        with self._route_regex_only(), patch("engine.features.executeTerminalCommand") as run:
            allCommands("run command rm -rf build")
            run.assert_not_called()
            allCommands("confirm")
            run.assert_called_once()
            run.reset_mock()
            allCommands("run command echo hi")
            run.assert_called_once()

    @patch("engine.command.speak")
    def test_open_app_shortcut(self, _speak):
        from engine.command import allCommands
        with patch("engine.features.openCommand") as op:
            allCommands("open calculator")
            op.assert_called_once()

    @patch("engine.command.speak")
    def test_open_whatsapp_is_routed_not_launched(self, _speak):
        from engine.command import allCommands
        with self._route_regex_only(), patch("engine.features.openCommand") as op, \
             patch("engine.whatsapp_engine.analyzeWhatsApp") as wa:
            allCommands("open whatsapp web in safari")
            op.assert_not_called()
            wa.assert_called_once()

    @patch("engine.command.speak")
    def test_screen_ocr_shortcut(self, _speak):
        from engine.command import allCommands
        with patch("engine.screen_ocr.readScreen") as rs:
            allCommands("read my screen")
            rs.assert_called_once()

    @patch("engine.command.speak")
    def test_wake_word_prefix_is_stripped(self, _speak):
        from engine.command import allCommands
        with patch("engine.features.openCommand") as op:
            allCommands("Jarvis, open calculator")
            op.assert_called_once_with("open calculator")


class TestShellExtraction(unittest.TestCase):
    def test_extract_shell_command(self):
        from engine.features import extract_shell_command
        self.assertEqual(extract_shell_command("run command pip install numpy"), "pip install numpy")
        self.assertEqual(extract_shell_command("run terminal command git status"), "git status")
        self.assertEqual(extract_shell_command("execute command echo hello"), "echo hello")
        self.assertEqual(extract_shell_command("run shell command ls -la in the terminal"), "ls -la")


class TestTopicExtraction(unittest.TestCase):
    def test_topics(self):
        from engine.claude_engine import _extract_topic
        cases = {
            "make a document and presentation on neural networks": "neural networks",
            "create a ppt for machine learning": "machine learning",
            "create ppt slides explaining transformers": "transformers",
            "prepare an assignment for database management": "database management",
            "generate powerpoint deck on generative ai": "generative ai",
        }
        for q, want in cases.items():
            self.assertEqual(_extract_topic(q), want, q)


class TestBlinkLiveness(unittest.TestCase):
    def test_blink_sequence_detected(self):
        from engine.auth.recoganize import BlinkDetector
        b = BlinkDetector()
        seq = [True, True, True, False, False, True]
        hits = [b.update(v) for v in seq]
        self.assertEqual(hits, [False, False, False, False, False, True])

    def test_photo_never_blinks(self):
        from engine.auth.recoganize import BlinkDetector
        b = BlinkDetector()
        self.assertFalse(any(b.update(True) for _ in range(100)))

    def test_long_eye_occlusion_is_not_a_blink(self):
        from engine.auth.recoganize import BlinkDetector
        b = BlinkDetector(max_closed=8)
        for v in [True] * 3 + [False] * 20:
            b.update(v)
        self.assertFalse(b.update(True))

    def test_closed_without_open_first_is_not_a_blink(self):
        from engine.auth.recoganize import BlinkDetector
        b = BlinkDetector()
        for v in [False, False]:
            b.update(v)
        self.assertFalse(b.update(True))

    def test_enrolled_names_override(self):
        from engine.auth.recoganize import _enrolled_names
        with patch.dict(os.environ, {"JARVIS_FACE_NAMES": "3:parul, 4:rashi"}):
            names = _enrolled_names()
        self.assertEqual(names[3], "parul")
        self.assertEqual(names[4], "rashi")


class TestScreenOCR(unittest.TestCase):
    def test_clean_text(self):
        from engine.screen_ocr import clean_ocr_text
        self.assertEqual(clean_ocr_text("  Inbox   (3)\n\nx\n Meeting at  5pm "), "Inbox (3)\nMeeting at 5pm")

    @patch("engine.screen_ocr.speak")
    @patch("engine.screen_ocr.ui_call")
    def test_read_screen_reports_text_and_deletes_capture(self, _ui, _speak):
        from engine import screen_ocr
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        tmp.close()
        with patch.object(screen_ocr, "capture_screen", return_value=tmp.name), \
             patch.object(screen_ocr, "ocr_image", return_value=("Quarterly report\nRevenue up 12%", "vision")):
            out = screen_ocr.readScreen("read my screen")
        self.assertIn("Revenue up 12%", out)
        self.assertFalse(os.path.exists(tmp.name))

    @patch("engine.screen_ocr.speak")
    def test_capture_failure_is_reported(self, speak):
        from engine import screen_ocr
        with patch.object(screen_ocr, "capture_screen", return_value=None):
            self.assertIsNone(screen_ocr.readScreen())
        self.assertIn("Screen Recording", speak.call_args[0][0])


class TestADBHonesty(unittest.TestCase):
    @patch("engine.features.speak")
    def test_no_adb_binary_is_reported(self, speak):
        from engine.features import automateADB
        with patch("engine.features._adb_path", return_value=None):
            res = automateADB("adb devices")
        self.assertIn("not installed", res)

    @patch("engine.features.speak")
    def test_call_without_number_does_not_dial(self, speak):
        from engine.features import automateADB
        with patch("engine.features.makeCall") as call, \
             patch("engine.features._adb_ready", return_value=True), \
             patch("engine.features._lookup_contact_number", return_value=None):
            self.assertEqual(automateADB("call via adb"), "No number")
            call.assert_not_called()

    @patch("engine.features.speak")
    def test_call_uses_given_number(self, speak):
        from engine.features import automateADB
        with patch("engine.features.makeCall") as call, patch("engine.features._adb_ready", return_value=True):
            automateADB("call 98765 43210 via adb")
            call.assert_called_once()
            self.assertEqual(call.call_args[0][1], "9876543210")

    @patch("engine.features.speak")
    def test_key_press_blocked_when_no_phone(self, speak):
        from engine.features import automateADB
        with patch("engine.features._adb_path", return_value="/usr/bin/adb"), \
             patch("engine.features._adb_devices", return_value=[]), \
             patch("engine.helper.keyEvent") as key:
            self.assertEqual(automateADB("adb press home"), "ADB unavailable")
            key.assert_not_called()

    def test_safe_text_strips_shell_metacharacters(self):
        from engine.features import _adb_safe_text
        self.assertEqual(_adb_safe_text('hi"; rm -rf / `x` $HOME'), "hi rm -rf / x HOME")


if __name__ == "__main__":
    unittest.main()


class TestManualUnlockPin(unittest.TestCase):
    def setUp(self):
        import main
        main._failed_pin_attempts.update(n=0, until=0.0)
        self.main = main

    def test_pin_required_when_configured(self):
        with patch.dict(os.environ, {"JARVIS_UNLOCK_PIN": "4321"}):
            self.assertFalse(self.main.check_unlock_pin(""))
            self.assertFalse(self.main.check_unlock_pin("1111"))
            self.assertTrue(self.main.check_unlock_pin("4321"))

    def test_lockout_after_five_wrong_pins(self):
        with patch.dict(os.environ, {"JARVIS_UNLOCK_PIN": "4321"}):
            for _ in range(5):
                self.main.check_unlock_pin("0000")
            self.assertFalse(self.main.check_unlock_pin("4321"))

    def test_no_pin_configured_can_disable_manual_unlock(self):
        with patch.dict(os.environ, {"JARVIS_UNLOCK_PIN": "", "JARVIS_ALLOW_MANUAL_UNLOCK": "0"}):
            self.assertFalse(self.main.check_unlock_pin(""))


class TestMacAppBundle(unittest.TestCase):
    def test_bundle_has_permissions_and_launcher(self):
        import plistlib
        sys.path.insert(0, os.path.join(PROJECT_ROOT, "packaging"))
        import build_macos_app
        with tempfile.TemporaryDirectory() as tmp:
            app = build_macos_app.build(tmp)
            info = plistlib.load(open(os.path.join(app, "Contents", "Info.plist"), "rb"))
            for key in ("NSCameraUsageDescription", "NSMicrophoneUsageDescription", "NSAppleEventsUsageDescription"):
                self.assertIn(key, info)
            launcher = os.path.join(app, "Contents", "MacOS", info["CFBundleExecutable"])
            self.assertTrue(os.access(launcher, os.X_OK))
            self.assertIn(PROJECT_ROOT, open(launcher).read())
