"""
Tests for document/presentation generation (engine/artifacts.py, generateDocument)
and the code project pipeline (engine/project_builder.py). The LLM is faked.
"""

import os
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
os.environ.setdefault("JARVIS_ROUTE_LOG", "0")
os.environ["JARVIS_NO_OPEN"] = "1"

import eel  # noqa: E402
for n in ["senderText", "receiverText", "DisplayMessage", "ShowHood"]:
    if not hasattr(eel, n):
        setattr(eel, n, MagicMock())

DECK_MD = """Here is your presentation:

# Neural Networks Explained
## What is a Neural Network?
- Layers of **weighted** connections
- Learns patterns from data
  - inspired by neurons
Notes: Introduce the idea simply.
## Training
- Forward pass computes predictions
- Loss measures error
- Backpropagation updates weights
## Applications
- Vision, speech and language
- Recommendation systems
- Medical imaging
## Conclusion
- Powerful, data-hungry function approximators
"""

DOC_MD = """```markdown
# Neural Networks

## Overview
Neural networks are **function approximators**. They use `layers`.

## History
1. Perceptron
2. Backpropagation

## Architectures
| Type | Use |
|---|---|
| CNN | Images |

## References
1. Goodfellow et al., Deep Learning, 2016.
2. LeCun et al., Nature, 2015.
```"""


def _docx_text(path):
    with zipfile.ZipFile(path) as z:
        return z.read("word/document.xml").decode("utf-8")


def _desktop_patch(tmp):
    orig = os.path.expanduser
    return patch("os.path.expanduser",
                 side_effect=lambda p: p.replace("~/Desktop", tmp, 1) if str(p).startswith("~/Desktop") else orig(p))


class TestMarkdownParsing(unittest.TestCase):
    def test_parse_blocks(self):
        from engine.artifacts import parse_markdown
        kinds = [b["type"] for b in parse_markdown(DOC_MD)]
        self.assertEqual(kinds[0], "h")
        for k in ("p", "ol", "table"):
            self.assertIn(k, kinds)

    def test_inline_runs(self):
        from engine.artifacts import inline_runs
        runs = inline_runs("a **bold** and *it* and `code`")
        self.assertIn(("bold", True, False, False), runs)
        self.assertIn(("it", False, True, False), runs)
        self.assertIn(("code", False, False, True), runs)

    def test_parse_slides_format(self):
        from engine.artifacts import parse_slides
        title, slides = parse_slides(DECK_MD)
        self.assertEqual(title, "Neural Networks Explained")
        self.assertEqual(len(slides), 4)
        self.assertEqual(slides[0]["bullets"][0][0], "Layers of weighted connections")
        self.assertEqual(slides[0]["bullets"][2], ("inspired by neurons", 1))
        self.assertIn("Introduce", slides[0]["notes"])

    def test_parse_slides_with_slide_labels(self):
        from engine.artifacts import parse_slides
        md = "**Slide 1: Intro**\n- a\n- b\n**Slide 2: Body**\n- c\n"
        _, slides = parse_slides(md)
        self.assertEqual([s["title"] for s in slides], ["Intro", "Body"])

    def test_markdown_to_slides_fallback(self):
        from engine.artifacts import markdown_to_slides
        slides = markdown_to_slides(DOC_MD)
        self.assertGreaterEqual(len(slides), 3)


class TestRenderers(unittest.TestCase):
    def test_docx_numbering_restarts_and_no_markdown_left(self):
        from engine.artifacts import build_docx
        with tempfile.TemporaryDirectory() as tmp:
            p = build_docx("Neural Networks", DOC_MD, os.path.join(tmp, "x.docx"))
            xml = _docx_text(p)
        self.assertNotIn("**", xml)
        self.assertNotIn("```", xml)
        self.assertEqual(xml.count(">1.<"), 2, "both numbered lists should start at 1")

    def test_pptx_slide_count_and_notes(self):
        from pptx import Presentation
        from engine.artifacts import build_pptx, parse_slides
        title, slides = parse_slides(DECK_MD)
        with tempfile.TemporaryDirectory() as tmp:
            p = build_pptx(title, slides, os.path.join(tmp, "d.pptx"))
            prs = Presentation(p)
            texts = [" ".join(sh.text_frame.text for sh in s.shapes if sh.has_text_frame) for s in prs.slides]
            notes = [s.notes_slide.notes_text_frame.text for s in prs.slides if s.has_notes_slide]
        self.assertEqual(len(prs.slides), 1 + 1 + 4 + 1)  # title + agenda + 4 + thank you
        self.assertIn("Agenda", texts[1])
        self.assertTrue(any("Introduce" in n for n in notes))
        self.assertFalse(any("**" in t for t in texts))

    def test_long_slides_are_split(self):
        from engine.artifacts import _split_overflow
        out = _split_overflow([{"title": "T", "bullets": [(str(i), 0) for i in range(13)], "notes": ""}])
        self.assertEqual([s["title"] for s in out], ["T", "T (cont.)", "T (cont.)"])

    def test_project_context_only_for_project_topics(self):
        from engine.artifacts import project_context
        self.assertIn("J.A.R.V.I.S", project_context("my major project jarvis"))
        self.assertEqual(project_context("neural networks"), "")


class TestGenerateDocument(unittest.TestCase):
    def _run(self, query, deck=DECK_MD, doc=DOC_MD):
        from engine.claude_engine import generateDocument

        def fake(prompt, max_tokens=0, system_prompt=""):
            return deck if "presentation on" in prompt else doc

        tmp = tempfile.mkdtemp()
        with _desktop_patch(tmp), patch("engine.claude_engine.queryClaude", side_effect=fake), \
             patch("engine.claude_engine.speak") as sp:
            out = generateDocument(query)
        return tmp, out, sp

    def test_presentation_only(self):
        _, out, _ = self._run("make a presentation on neural networks")
        self.assertEqual([os.path.splitext(o)[1] for o in out], [".pptx"])

    def test_word_only(self):
        _, out, _ = self._run("write a word document on neural networks")
        self.assertEqual([os.path.splitext(o)[1] for o in out], [".docx"])

    def test_both_and_folder_name(self):
        tmp, out, _ = self._run("make a document and presentation on neural networks")
        self.assertEqual(sorted(os.path.basename(o) for o in out), ["neural_networks.docx", "neural_networks.pptx"])

    def test_unparseable_deck_falls_back_to_document_sections(self):
        from pptx import Presentation
        _, out, _ = self._run("make a presentation on neural networks", deck="just one paragraph, no structure")
        prs = Presentation(out[0])
        self.assertGreaterEqual(len(prs.slides), 5)

    def test_no_llm_makes_outline_and_says_so(self):
        _, out, sp = self._run("make a presentation on neural networks", deck=None, doc=None)
        self.assertTrue(out)
        self.assertTrue(any("outline" in c.args[0].lower() for c in sp.call_args_list))

    def test_project_topic_gets_readme_context(self):
        from engine.claude_engine import generateDocument
        prompts = []

        def fake(prompt, max_tokens=0, system_prompt=""):
            prompts.append(prompt)
            return DECK_MD

        tmp = tempfile.mkdtemp()
        with _desktop_patch(tmp), patch("engine.claude_engine.queryClaude", side_effect=fake), \
             patch("engine.claude_engine.speak"):
            generateDocument("create a presentation for major project based on jarvis")
        self.assertIn("Semantic router", prompts[0])


APP = '''from flask import Flask, jsonify, request
from models import Library

def create_app():
    app = Flask(__name__)
    lib = Library()

    @app.get("/books")
    def list_books():
        return jsonify(lib.all())

    @app.post("/books")
    def add_book():
        data = request.get_json(silent=True) or {}
        try:
            book = lib.add(data.get("title"), data.get("author"))
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
        return jsonify(book), 201
    return app

app = create_app()
if __name__ == "__main__":
    app.run(debug=True)
'''
MODELS_BUGGY = '''class Library:
    def __init__(self):
        self._books = []

    def add(self, title, author):
        if not title:
            raise ValueError("title required")
        book = {"id": len(self._books) + 1, "title": title, "author": author}
        self._books.append(book)
        return book

    def all(self):
        return list(self._books)

    def find(self, title):
        return [b for b in self._books if b["title"] == title]   # bug: should be case-insensitive
'''
MODELS_FIXED = MODELS_BUGGY.replace('b["title"] == title]   # bug: should be case-insensitive', 'b["title"].lower() == title.lower()]')
TESTS = '''import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from app import create_app
from models import Library

def test_add_and_list():
    c = create_app().test_client()
    assert c.post("/books", json={"title": "Dune", "author": "Herbert"}).status_code == 201
    assert len(c.get("/books").get_json()) == 1

def test_missing_title():
    c = create_app().test_client()
    assert c.post("/books", json={}).status_code == 400

def test_find_case_insensitive():
    lib = Library(); lib.add("Dune", "Herbert")
    assert lib.find("dune")
'''


def fake_llm(calls):
    def fake(prompt, system_prompt="", max_tokens=0):
        calls.append(prompt)
        if "Return ONLY JSON" in prompt:
            return ('{"name": "LibrarySystem", "summary": "Flask REST API", "files": ['
                    '{"path": "app.py", "purpose": "routes"}, {"path": "models.py", "purpose": "storage"},'
                    '{"path": "../evil.py", "purpose": "path escape"}, {"path": "tests/test_x.py", "purpose": "drop"}],'
                    ' "dependencies": ["flask"], "run": "python app.py"}')
        if "COMPLETE content of `app.py`" in prompt:
            return "Here you go:\n```python\n" + APP + "```"
        if "COMPLETE content of `models.py`" in prompt:
            return "```python\n" + MODELS_BUGGY + "```"
        if "COMPLETE content of `evil.py`" in prompt:
            return "```python\nX = 1\n```"
        if "pytest test file" in prompt:
            return "```python\n" + TESTS + "```"
        if "fail" in prompt and "=== FILE:" in prompt:
            return "=== FILE: models.py ===\n" + MODELS_FIXED + "\n=== END FILE ==="
        return None
    return fake


class TestProjectBuilder(unittest.TestCase):
    def test_full_pipeline_with_auto_fix(self):
        try:
            import flask  # noqa: F401
        except ImportError:
            self.skipTest("flask not installed")
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            with _desktop_patch(tmp), patch("engine.claude_engine.queryClaude", side_effect=fake_llm(calls)), \
                 patch("engine.claude_engine._open_project"), patch("engine.project_builder.speak"), \
                 patch("engine.claude_engine._generate_word_doc"):
                from engine.claude_engine import buildProjectWithClaude
                res = buildProjectWithClaude("build a python flask project for a library system")
            self.assertTrue(res["passed"], res["summary"])
            self.assertFalse(res["template"])
            self.assertIn("lower()", open(os.path.join(res["dir"], "models.py")).read())
            self.assertTrue(os.path.exists(os.path.join(res["dir"], "evil.py")))  # sanitized into the project
            self.assertFalse(os.path.exists(os.path.join(tmp, "evil.py")))       # never outside it
            self.assertFalse(os.path.exists(os.path.join(res["dir"], "tests", "test_x.py")))
            self.assertIn("python app.py", open(os.path.join(res["dir"], "README.md")).read())

    def test_helpers(self):
        from engine.project_builder import describe_request, project_name, extract_code_block, parse_file_markers
        self.assertEqual(describe_request("build a python flask project for a library system"),
                         "a python flask project for a library system")
        self.assertEqual(project_name("a python flask project for a library system"), "LibrarySystem")
        self.assertEqual(extract_code_block("x\n```py\nprint(1)\n```\n"), "print(1)\n")
        self.assertEqual(parse_file_markers("=== FILE: a.py ===\nA=1\n=== END FILE ===")["a.py"], "A=1\n")


class TestRouterArtifactsVsProjects(unittest.TestCase):
    def test_presentation_beats_project(self):
        from engine.semantic_router import SemanticRouter
        r = SemanticRouter(load_model=False)
        r.llm_available = lambda: False
        cases = {
            "create a presentation for major project based on jarvis": "PRESENTATION",
            "make a deck on my major project": "PRESENTATION",
            "create a word document for my project report": "PRESENTATION",
            "create an assignment on project management": "ASSIGNMENT",
            "build a project for an assignment tracker": "SCAFFOLD_PROJECT",
        }
        for q, want in cases.items():
            self.assertEqual(r.route(q)["intent_class"], want, q)


if __name__ == "__main__":
    unittest.main()
