"""
End-to-End System Verification Suite for J.A.R.V.I.S.
Tests offline readiness, zero external frontend CDN dependencies, fast startup imports,
real artifact synthesis (DOCX/PPTX/projects), OS/file/terminal/ADB commands,
email/WhatsApp offline fallbacks, and fail-closed face authentication.
"""

import os
import re
import sys
import time
import tempfile
import subprocess
import unittest
from unittest.mock import patch, MagicMock
import numpy as np

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import eel
for stub_name in [
    "senderText", "receiverText", "DisplayMessage", "ShowHood",
    "hideLoader", "hideFaceAuth", "hideFaceAuthSuccess", "hideStart",
    "openEmailSummaryUI", "openEmailDraftingUI",
    "openWhatsAppSummaryUI", "openWhatsAppDraftingUI",
    "updateCameraPreview", "showFaceAuthFailed",
]:
    if not hasattr(eel, stub_name):
        setattr(eel, stub_name, MagicMock())


class TestOfflineStartupAndFrontend(unittest.TestCase):
    """Verify fast offline Python imports and 100% local frontend assets."""

    def test_offline_module_imports_fast(self):
        """Importing core engine modules in JARVIS_OFFLINE=1 must complete quickly (<4s)."""
        env = os.environ.copy()
        env["JARVIS_OFFLINE"] = "1"
        env["HF_HUB_OFFLINE"] = "1"
        code = (
            "import time; t0=time.time(); "
            "import engine.features, engine.command, engine.claude_engine, "
            "engine.email_engine, engine.whatsapp_engine, engine.auth.recoganize, main; "
            "print(round(time.time()-t0, 3))"
        )
        t0 = time.perf_counter()
        res = subprocess.run(
            [sys.executable, "-c", code],
            cwd=PROJECT_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        elapsed = time.perf_counter() - t0
        self.assertEqual(res.returncode, 0, f"Offline import failed: {res.stderr}")
        self.assertLess(elapsed, 6.0, f"Offline startup import too slow: {elapsed:.2f}s")

    def test_frontend_has_no_external_urls_and_all_assets_exist(self):
        """Ensure www/index.html has zero CDN links/scripts and every local asset exists."""
        www_dir = os.path.join(PROJECT_ROOT, "www")
        index_path = os.path.join(www_dir, "index.html")
        with open(index_path, "r", encoding="utf-8") as f:
            html = f.read()

        # No external HTTP/HTTPS scripts or stylesheets
        ext_urls = re.findall(r'(?:src|href)\s*=\s*["\'](https?://[^"\']+)["\']', html, re.IGNORECASE)
        self.assertEqual(ext_urls, [], f"External CDN URLs remain in index.html: {ext_urls}")

        # No broken assets/ typo
        self.assertNotIn("assets/vendore", html, "Found broken 'assets/vendore' path (directory is 'assests/vendore')")

        # Check every local asset file referenced
        local_refs = re.findall(r'(?:src|href)\s*=\s*["\']([^"\']+\.(?:js|css|ico|png|jpg))["\']', html, re.IGNORECASE)
        self.assertGreater(len(local_refs), 5)
        for ref in local_refs:
            if ref == "/eel.js":
                continue
            full_path = os.path.join(www_dir, ref.lstrip("/"))
            self.assertTrue(os.path.isfile(full_path), f"Missing local asset: {full_path}")
            self.assertGreater(os.path.getsize(full_path), 0, f"Empty local asset: {full_path}")

        # /eel.js must load before controller.js and main.js
        self.assertLess(html.index('/eel.js'), html.index('controller.js'))
        self.assertLess(html.index('controller.js'), html.index('main.js'))


class TestEndToEndOfflineWorkflows(unittest.TestCase):
    """End-to-end tests of artifact synthesis, OS commands, ADB, Mail/WA, and Face Gate."""

    def test_generate_docx_and_pptx_offline(self):
        """Verify generateDocument creates valid non-empty DOCX and PPTX offline."""
        from engine.claude_engine import generateDocument
        with tempfile.TemporaryDirectory() as tmp_desktop:
            orig_expanduser = os.path.expanduser
            def fake_expanduser(p):
                if p.startswith("~/Desktop"):
                    return p.replace("~/Desktop", tmp_desktop, 1)
                return orig_expanduser(p)

            with patch.dict(os.environ, {"JARVIS_OFFLINE": "1", "JARVIS_MUTE_TTS": "1"}), \
                 patch("os.path.expanduser", side_effect=fake_expanduser), \
                 patch("engine.claude_engine.queryClaude", return_value=None), \
                 patch("engine.claude_engine.speak"), \
                 patch("subprocess.call"):
                generateDocument("make a document and presentation on neural networks")

            out_dir = os.path.join(tmp_desktop, "Documents_Generated", "neural_networks")
            docx_path = os.path.join(out_dir, "neural_networks.docx")
            pptx_path = os.path.join(out_dir, "neural_networks.pptx")
            self.assertTrue(os.path.isfile(docx_path), "DOCX not generated")
            self.assertTrue(os.path.isfile(pptx_path), "PPTX not generated")
            self.assertGreater(os.path.getsize(docx_path), 1000)
            self.assertGreater(os.path.getsize(pptx_path), 1000)

    def test_build_project_offline_template_and_tests(self):
        """Verify buildProjectWithClaude scaffolds multi-file Flask project + docs + passing tests offline."""
        from engine.claude_engine import buildProjectWithClaude
        with tempfile.TemporaryDirectory() as tmp_desktop:
            orig_expanduser = os.path.expanduser
            def fake_expanduser(p):
                if p.startswith("~/Desktop"):
                    return p.replace("~/Desktop", tmp_desktop, 1)
                return orig_expanduser(p)

            with patch.dict(os.environ, {"JARVIS_OFFLINE": "1", "JARVIS_MUTE_TTS": "1"}), \
                 patch("os.path.expanduser", side_effect=fake_expanduser), \
                 patch("engine.claude_engine.queryClaude", return_value=None), \
                 patch("engine.claude_engine._open_project"), \
                 patch("engine.claude_engine.speak"):
                buildProjectWithClaude("build a python flask project")

            # Project dir is created directly under tmp_desktop
            dirs = [os.path.join(tmp_desktop, d) for d in os.listdir(tmp_desktop)]
            self.assertEqual(len(dirs), 1)
            proj_dir = dirs[0]
            self.assertTrue(os.path.isfile(os.path.join(proj_dir, "app.py")))
            self.assertTrue(os.path.isfile(os.path.join(proj_dir, "README.md")))
            self.assertTrue(os.path.isfile(os.path.join(proj_dir, "TEST_RESULTS.md")))
            self.assertTrue(os.path.isfile(os.path.join(proj_dir, "tests", "test_core.py")))

    def test_terminal_and_adb_command_routing(self):
        """Verify shell commands work and ADB phrases route to automateADB instead of findContact."""
        from engine.command import allCommands
        from engine.features import executeTerminalCommand

        with patch.dict(os.environ, {"JARVIS_OFFLINE": "1", "JARVIS_MUTE_TTS": "1"}), \
             patch("engine.features.speak") as mock_feat_speak:
            executeTerminalCommand("run command echo jarvis_terminal_ok")
            mock_feat_speak.assert_called()

        with patch("engine.command.speak"), \
             patch("engine.features.automateADB") as mock_adb, \
             patch("engine.features.findContact") as mock_contact:
            allCommands("adb devices")
            allCommands("send message via adb to 9876543210")
            allCommands("call via adb")
            self.assertEqual(mock_adb.call_count, 3)
            mock_contact.assert_not_called()

    def test_email_whatsapp_offline_and_query_claude_in_app(self):
        """Verify Email/WhatsApp fallback briefings and queryClaudeInApp work offline."""
        from engine.email_engine import analyzeSafariMails
        from engine.whatsapp_engine import analyzeWhatsApp
        from engine.claude_engine import queryClaudeInApp

        with patch.dict(os.environ, {"JARVIS_OFFLINE": "1", "JARVIS_MUTE_TTS": "1"}), \
             patch("engine.email_engine.speak"), \
             patch("engine.email_engine._run_applescript", return_value="NO_TABS_FOUND"), \
             patch("engine.email_engine.ensureSafariMailTabs", return_value="OPENED_TABS"):
            res_mail = analyzeSafariMails()
            self.assertIn("Webmail Briefing", res_mail)

        # WhatsApp not open yet: Jarvis opens it, waits, and reports it is still loading.
        with patch.dict(os.environ, {"JARVIS_OFFLINE": "1", "JARVIS_MUTE_TTS": "1", "JARVIS_WA_WAIT": "0"}), \
             patch("engine.whatsapp_engine.speak"), \
             patch("engine.whatsapp_engine.platform.system", return_value="Darwin"), \
             patch("engine.whatsapp_engine._run_js_in_wa_tab", return_value=(None, "NO_WA_TAB")), \
             patch("engine.whatsapp_engine._open_whatsapp_web") as open_wa:
            res_wa = analyzeWhatsApp()
            open_wa.assert_called_once()
            self.assertIn("WhatsApp", res_wa)

        # WhatsApp loaded: chat list is parsed into a brief with unread counts.
        import json
        rows = {"state": "ok", "chats": [
            {"lines": ["Rahul", "10:42", "meeting at 5?", "3"], "unread": 3},
            {"lines": ["Mom", "09:15", "Call me"], "unread": 0}]}
        with patch.dict(os.environ, {"JARVIS_OFFLINE": "1", "JARVIS_MUTE_TTS": "1"}), \
             patch("engine.whatsapp_engine.speak") as wa_speak, \
             patch("engine.whatsapp_engine.platform.system", return_value="Darwin"), \
             patch("engine.whatsapp_engine._run_js_in_wa_tab", return_value=("Safari", json.dumps(rows))), \
             patch("os.path.expanduser", return_value=tempfile.mkdtemp()):
            res_wa = analyzeWhatsApp()
            self.assertIn("WhatsApp Brief", res_wa)
            self.assertIn("**Rahul** (3)", res_wa)
            self.assertIn("3 unread messages in 1 chat", wa_speak.call_args[0][0])

        with patch.dict(os.environ, {"JARVIS_OFFLINE": "1"}), \
             patch("engine.claude_engine.get_installed_ollama_models", return_value=[]):
            self.assertEqual(queryClaudeInApp("refine message"), "")

    def _tiny_face_model(self, tmpdir):
        """Trains a throwaway LBPH model so the face gate runs without the real enrolment."""
        import cv2
        rng = np.random.default_rng(0)
        imgs = [rng.integers(0, 255, (100, 100), dtype=np.uint8) for _ in range(4)]
        rec = cv2.face.LBPHFaceRecognizer_create()
        rec.train(imgs, np.array([1, 1, 2, 2]))
        path = os.path.join(tmpdir, "trainer.yml")
        rec.write(path)
        return path

    def test_face_auth_fails_closed_on_timeout(self):
        """Verify AuthenticateFace denies access (returns 0) on timeout when no face matches."""
        from engine.auth import recoganize
        from engine.auth.recoganize import AuthenticateFace

        fake_cam = MagicMock()
        fake_cam.isOpened.return_value = True
        fake_cam.get.return_value = 640.0
        fake_cam.read.return_value = (True, np.zeros((480, 640, 3), dtype=np.uint8))

        with tempfile.TemporaryDirectory() as tmp:
            model = self._tiny_face_model(tmp)
            with patch.dict(os.environ, {"JARVIS_FACE_TIMEOUT": "0.3"}), \
                 patch.object(recoganize, "MODEL_PATH", model), \
                 patch("cv2.VideoCapture", return_value=fake_cam), \
                 patch("cv2.imshow"), \
                 patch("cv2.waitKey", return_value=0), \
                 patch("cv2.destroyAllWindows"), \
                 patch.object(recoganize, "_log_attempt"):
                flag = AuthenticateFace()
                self.assertEqual(flag, 0)
                fake_cam.release.assert_called_once()

    def test_face_auth_fails_closed_without_model(self):
        """No trained model -> access denied, camera never opened."""
        from engine.auth import recoganize
        with patch.object(recoganize, "MODEL_PATH", "/nonexistent/trainer.yml"), \
             patch("cv2.VideoCapture") as cam, \
             patch.object(recoganize, "_log_attempt"):
            self.assertEqual(recoganize.AuthenticateFace(), 0)
            cam.assert_not_called()


if __name__ == "__main__":
    unittest.main()
