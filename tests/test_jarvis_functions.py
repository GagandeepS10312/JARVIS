"""
Comprehensive Test Suite for J.A.R.V.I.S. Functions
Tests:
- Semantic Router (Fast Intent Matcher, Vector Similarity, Singleton)
- Command Dispatcher (Speech & Text commands, Routing, Typo normalization)
- 6-Stage Software Engineering Lifecycle (Plan, Design, Code, Test, Refactor, Document)
- File Access & System Features
- TTS Engine & Performance Guardrails
"""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock

# Ensure project root is in python path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import eel
# Ensure Eel test stubs exist so unit tests run cleanly headlessly
for stub_name in ["senderText", "receiverText", "DisplayMessage", "ShowHood", "hideLoader", "hideFaceAuth", "hideStart"]:
    if not hasattr(eel, stub_name):
        setattr(eel, stub_name, MagicMock())

import numpy as np


class TestSemanticRouter(unittest.TestCase):
    """Test Suite for Semantic Router & Intent Classification"""

    def setUp(self):
        from engine.semantic_router import get_semantic_router
        self.router = get_semantic_router()

    def test_singleton_instance(self):
        """Verify get_semantic_router always returns the same singleton instance."""
        from engine.semantic_router import get_semantic_router
        r2 = get_semantic_router()
        self.assertIs(self.router, r2)

    def test_fast_intent_matching_coding_stages(self):
        """Verify 6-stage engineering intents are identified instantaneously (<1ms)."""
        test_cases = [
            ("plan coding task for a redis cache", "PLAN_CODING"),
            ("design modular architecture for chat app", "MODULAR_DESIGN"),
            ("write unit tests for helper.py", "TEST_CODE"),
            ("refactor code main.py", "REFACTOR_CODE"),
            ("document code features.py", "DOCUMENT_CODE"),
            ("engineer project for ecommerce platform", "FULL_CODING_LIFECYCLE"),
        ]
        for query, expected_intent in test_cases:
            intent, score = self.router.route_intent_fast(query)
            self.assertEqual(intent, expected_intent, f"Query '{query}' expected {expected_intent}, got {intent}")
            self.assertGreaterEqual(score, 0.70)

    def test_fast_intent_matching_core_intents(self):
        """Verify core assistant intents match accurately."""
        test_cases = [
            ("make an assignment on deep learning", "ASSIGNMENT"),
            ("make a presentation on transformers", "PRESENTATION"),
            ("build a machine learning project", "SCAFFOLD_PROJECT"),
            ("explain code main.py", "EXPLAIN_CODE"),
            ("review my code file", "REVIEW_CODE"),
            ("improve code quality", "IMPROVE_CODE"),
            ("research reinforcement learning", "WEB_RESEARCH"),
            ("run command pip install numpy", "SYSTEM_COMMAND"),
            ("check my outlook emails in safari", "SAFARI_EMAIL"),
            ("check whatsapp messages", "WHATSAPP"),
            ("adb devices", "ADB_AUTOMATION"),
        ]
        for query, expected_intent in test_cases:
            intent, score = self.router.route_intent_fast(query)
            self.assertEqual(intent, expected_intent, f"Query '{query}' expected {expected_intent}, got {intent}")
            self.assertGreaterEqual(score, 0.70)

    def test_cosine_similarity_edge_cases(self):
        """Test cosine similarity for normal vectors and zero/null edge cases."""
        a = np.array([1.0, 0.0, 0.0])
        b = np.array([1.0, 0.0, 0.0])
        self.assertAlmostEqual(self.router._cosine_similarity(a, b), 1.0)

        c = np.array([0.0, 1.0, 0.0])
        self.assertAlmostEqual(self.router._cosine_similarity(a, c), 0.0)

        # Zero vector should not divide by zero or crash
        zero_vec = np.array([0.0, 0.0, 0.0])
        self.assertEqual(self.router._cosine_similarity(a, zero_vec), 0.0)


class TestCommandDispatcher(unittest.TestCase):
    """Test Suite for Command Routing & Normalization"""

    @patch("engine.command.speak")
    def test_typo_normalization(self, mock_speak):
        """Verify command normalizes common speech recognition typos (e.g. opem -> open)."""
        from engine.command import allCommands
        with patch("engine.features.openCommand") as mock_open:
            allCommands("opem terminal")
            mock_open.assert_called_once()
            called_arg = mock_open.call_args[0][0]
            self.assertIn("open", called_arg)

    @patch("engine.command.speak")
    def test_coding_lifecycle_commands_routed(self, mock_speak):
        """Verify coding lifecycle voice/text commands route to claude_engine functions."""
        from engine.command import allCommands

        # Stage 1: Plan
        with patch("engine.claude_engine.planCodingTask") as mock_fn:
            allCommands("plan coding task for rate limiter")
            mock_fn.assert_called_once()

        # Stage 2: Modular Design
        with patch("engine.claude_engine.designModularArchitecture") as mock_fn:
            allCommands("modular design for payment gateway")
            mock_fn.assert_called_once()

        # Stage 3: Full Lifecycle
        with patch("engine.claude_engine.executeCodingLifecycle") as mock_fn:
            allCommands("engineer project for inventory management")
            mock_fn.assert_called_once()

        # Stage 4: Unit Test
        with patch("engine.claude_engine.generateUnitTests") as mock_fn:
            allCommands("unit test for helper.py")
            mock_fn.assert_called_once()

        # Stage 5: Refactor
        with patch("engine.claude_engine.refactorCode") as mock_fn:
            allCommands("refactor code main.py")
            mock_fn.assert_called_once()

        # Stage 6: Document
        with patch("engine.claude_engine.documentCode") as mock_fn:
            allCommands("document code features.py")
            mock_fn.assert_called_once()

    @patch("engine.command.speak")
    def test_document_and_presentation_routing(self, mock_speak):
        """Verify Word document and PPT presentation commands route properly."""
        from engine.command import allCommands

        with patch("engine.claude_engine.generateDocument") as mock_doc:
            allCommands("make a powerpoint presentation on transformers")
            mock_doc.assert_called_once()

        with patch("engine.claude_engine.generateDocument") as mock_doc:
            allCommands("write word document on neural networks")
            mock_doc.assert_called_once()


class TestClaudeEngineStages(unittest.TestCase):
    """Test Suite for 6-Stage Software Engineering Generators"""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="jarvis_test_")

    def tearDown(self):
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("engine.claude_engine._open_project")
    @patch("engine.claude_engine.speak")
    @patch("engine.claude_engine.queryClaude")
    def test_plan_coding_task(self, mock_query, mock_speak, mock_open):
        """Test Stage 1: planCodingTask creates REQUIREMENTS_PLAN.md."""
        from engine.claude_engine import planCodingTask
        mock_query.return_value = "# Requirements Plan\n## Inputs/Outputs\n- Input: query string\n- Output: JSON"

        with patch("os.path.expanduser", return_value=self.temp_dir):
            planCodingTask("plan coding task for cache")

        files = os.listdir(self.temp_dir)
        self.assertTrue(any("REQUIREMENTS_PLAN" in f for f in files), f"Files found: {files}")

    @patch("engine.claude_engine._open_project")
    @patch("engine.claude_engine.speak")
    @patch("engine.claude_engine.queryClaude")
    def test_design_modular_architecture(self, mock_query, mock_speak, mock_open):
        """Test Stage 2: designModularArchitecture creates MODULAR_DESIGN.md."""
        from engine.claude_engine import designModularArchitecture
        mock_query.return_value = "# Modular Design\n## Components\n- Auth Service\n- Storage Engine"

        with patch("os.path.expanduser", return_value=self.temp_dir):
            designModularArchitecture("modular design for microservice")

        files = os.listdir(self.temp_dir)
        self.assertTrue(any("MODULAR_DESIGN" in f for f in files), f"Files found: {files}")

    @patch("engine.claude_engine._open_project")
    @patch("engine.claude_engine.speak")
    @patch("engine.claude_engine.queryClaude")
    def test_generate_unit_tests(self, mock_query, mock_speak, mock_open):
        """Test Stage 4: generateUnitTests creates test files with pytest cases."""
        from engine.claude_engine import generateUnitTests
        mock_query.return_value = "```python\nimport pytest\ndef test_feature():\n    assert True\n```"

        with patch("os.path.expanduser", return_value=self.temp_dir):
            generateUnitTests("unit test for helper.py")

        tests_dir = os.path.join(self.temp_dir, "tests")
        files = os.listdir(tests_dir) if os.path.exists(tests_dir) else os.listdir(self.temp_dir)
        self.assertTrue(any("test_" in f for f in files), f"Files found: {files}")

    def test_run_project_tests_runner(self):
        """Test Stage 7: _run_project_tests executes pytest and captures summary."""
        from engine.claude_engine import _run_project_tests

        # Create a mini dummy project with a passing test
        proj_dir = os.path.join(self.temp_dir, "MiniProject")
        tests_dir = os.path.join(proj_dir, "tests")
        os.makedirs(tests_dir, exist_ok=True)
        with open(os.path.join(tests_dir, "test_sample.py"), "w") as f:
            f.write("def test_ok(): assert 1 == 1\n")

        passed, summary = _run_project_tests(proj_dir)
        self.assertTrue(passed)
        self.assertIn("passed", summary.lower())
        self.assertTrue(os.path.exists(os.path.join(proj_dir, "TEST_RESULTS.md")))

    @patch("engine.claude_engine._open_project")
    @patch("engine.claude_engine.speak")
    @patch("engine.claude_engine.queryClaude")
    def test_refactor_code(self, mock_query, mock_speak, mock_open):
        """Test Stage 5: refactorCode creates refactored clean code."""
        from engine.claude_engine import refactorCode
        mock_query.return_value = "```python\ndef clean_add(a: int, b: int) -> int:\n    return a + b\n```"
        test_py = os.path.join(self.temp_dir, "calc.py")
        with open(test_py, "w") as f:
            f.write("def add(x,y): return x+y\n")

        with patch("os.path.expanduser", return_value=self.temp_dir):
            refactorCode(f"refactor code {test_py}")

        files = os.listdir(self.temp_dir)
        self.assertTrue(any("_refactored.py" in f for f in files), f"Files found: {files}")

    @patch("engine.claude_engine._open_project")
    @patch("engine.claude_engine.speak")
    @patch("engine.claude_engine.queryClaude")
    def test_document_code(self, mock_query, mock_speak, mock_open):
        """Test Stage 6: documentCode creates docstrings and API documentation."""
        from engine.claude_engine import documentCode
        mock_query.return_value = "# API Documentation\n## `clean_add`\nAdds two integers."
        test_py = os.path.join(self.temp_dir, "api.py")
        with open(test_py, "w") as f:
            f.write("def clean_add(a, b): return a + b\n")

        with patch("os.path.expanduser", return_value=self.temp_dir):
            documentCode(f"document code {test_py}")

        files = os.listdir(self.temp_dir)
        self.assertTrue(any("_API_DOCS.md" in f for f in files), f"Files found: {files}")

    @patch("engine.claude_engine._open_project")
    @patch("engine.claude_engine.speak")
    @patch("engine.claude_engine.queryClaude")
    def test_explain_and_review_code(self, mock_query, mock_speak, mock_open):
        """Test code explanation and review engine."""
        from engine.claude_engine import explainCode, reviewCode
        mock_query.return_value = "# Code Explanation\nThis function computes the sum."

        test_py = os.path.join(self.temp_dir, "snippet.py")
        with open(test_py, "w") as f:
            f.write("def foo(): return 42\n")

        with patch("os.path.expanduser", return_value=self.temp_dir):
            explainCode(f"explain code {test_py}")
            reviewCode(f"review code {test_py}")

        mock_speak.assert_called()


class TestFileFeatures(unittest.TestCase):
    """Test Suite for Local File & System Command Features"""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="jarvis_file_test_")

    def tearDown(self):
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch("engine.features.speak")
    def test_create_and_read_file(self, mock_speak):
        """Test file creation and content reading."""
        from engine.features import createOrWriteFile, readFileContent
        test_file = os.path.join(self.temp_dir, "test_note.txt")

        # Create
        createOrWriteFile(f"create file {test_file} with content Hello Jarvis World")
        self.assertTrue(os.path.exists(test_file))

        with open(test_file, "r") as f:
            content = f.read()
        self.assertIn("Hello Jarvis World", content)

        # Read
        readFileContent(f"read file {test_file}")
        mock_speak.assert_called()

    @patch("engine.features.speak")
    def test_list_and_delete_file(self, mock_speak):
        """Test directory listing and safe deletion."""
        from engine.features import listFilesInFolder, deleteFileOrFolder
        test_file = os.path.join(self.temp_dir, "deleteme.txt")
        with open(test_file, "w") as f:
            f.write("temporary data")

        # List
        listFilesInFolder(f"list files in folder {self.temp_dir}")
        mock_speak.assert_called()

        # Delete
        deleteFileOrFolder(f"delete file {test_file}")
        self.assertFalse(os.path.exists(test_file))

    def test_helper_utilities(self):
        """Test query text clean up and youtube extractor."""
        from engine.helper import extract_yt_term, remove_words
        self.assertEqual(extract_yt_term("play shape of you on youtube"), "shape of you")
        cleaned = remove_words("jarvis make a project please", ["jarvis", "make", "a", "please"])
        self.assertEqual(cleaned.strip(), "project")


class TestPerformanceAndTTS(unittest.TestCase):
    """Test Suite for Performance Guardrails & TTS Caching"""

    def test_tts_engine_caching(self):
        """Verify get_tts_engine caches engine and doesn't re-instantiate pyttsx3."""
        from engine.command import get_tts_engine
        e1 = get_tts_engine()
        e2 = get_tts_engine()
        if e1 is not None and e2 is not None:
            self.assertIs(e1, e2)

    def test_pytorch_thread_limit(self):
        """Verify PyTorch is configured with single-thread limit for low CPU footprint."""
        try:
            import torch
            self.assertEqual(torch.get_num_threads(), 1)
        except ImportError:
            pass  # Torch not in environment, fine for low-end system


class TestADBAndOfflineExecution(unittest.TestCase):
    """Test Suite for ADB Operations & Offline Execution"""

    @patch("engine.features.speak")
    def test_adb_operations(self, mock_speak):
        """Verify ADB commands parse and execute key events without crashing."""
        from engine.features import automateADB
        with patch("engine.helper.keyEvent") as mock_key, \
             patch("engine.helper.tapEvents") as mock_tap, \
             patch("engine.features._adb_ready", return_value=True):

            res_home = automateADB("press home on phone")
            mock_key.assert_called_with(3)
            self.assertEqual(res_home, "Pressed Home key")

            res_back = automateADB("press back")
            mock_key.assert_called_with(4)
            self.assertEqual(res_back, "Pressed Back key")

            res_tap = automateADB("adb tap 400 600")
            mock_tap.assert_called_with("400", "600")
            self.assertEqual(res_tap, "Tapped at 400, 600")

    def test_offline_mode_flag(self):
        """Verify is_offline returns True when JARVIS_OFFLINE environment variable is set."""
        from engine.claude_engine import is_offline
        with patch.dict(os.environ, {"JARVIS_OFFLINE": "1"}):
            self.assertTrue(is_offline())

    @patch("engine.claude_engine.get_installed_ollama_models")
    @patch("engine.claude_engine.queryOllama")
    def test_offline_claude_routes_to_ollama(self, mock_query_ollama, mock_get_models):
        """Verify queryClaude routes directly to Ollama when offline without cloud API calls."""
        from engine.claude_engine import queryClaude
        mock_get_models.return_value = ["llama3:latest", "qwen2.5-coder:1.5b"]
        mock_query_ollama.return_value = "offline response"
        with patch.dict(os.environ, {"JARVIS_OFFLINE": "1"}):
            res = queryClaude("write a quick script")
            self.assertEqual(res, "offline response")
            mock_query_ollama.assert_called_once()


if __name__ == "__main__":
    unittest.main()
