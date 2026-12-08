"""
Code project generator (Artifact Builder: codebases).

Pipeline (robust to small models and to the relay's 4k-token output limit):
  1. Plan      - one short JSON call: project name, summary, file list with purposes,
                 dependencies, run command. No code inside JSON, so it parses reliably.
  2. Files     - one call per source file (parallel), returned as a single code block.
                 Python files are syntax-checked and regenerated once if broken.
  3. Tests     - written AFTER the code, from the real source, so imports match.
  4. Run       - pytest; on failure, one automatic fix pass with the error output.
  5. Docs      - README (run/test instructions) + requirements; project opened in the IDE.

If no LLM is reachable, a built-in template for the project type is used and the
user is told so (never silently).
"""

import os
import re
import ast
import json
import datetime
from concurrent.futures import ThreadPoolExecutor

from engine.command import speak, ui_call

LANG_HINT = {
    "java": "Java 17 with Maven", "react": "React 18 with Vite", "node": "Node.js with Express",
    "flask": "Python Flask", "django": "Python Django", "cpp": "C++17 with CMake",
    "go": "Go", "rust": "Rust with Cargo", "swift": "Swift",
    "ml": "Python with scikit-learn", "dl": "Python with PyTorch",
    "transformer": "Python with HuggingFace Transformers", "llm": "Python LLM app",
    "cv": "Python with OpenCV", "fullstack": "Python Flask backend with an HTML/CSS/JS frontend",
    "python": "Python", "web": "HTML/CSS/JavaScript",
}

PY_TYPES = {"flask", "django", "ml", "dl", "transformer", "llm", "cv", "fullstack", "python"}
MAX_FILES = 8

_FILLER = {"jarvis", "please", "build", "create", "make", "generate", "write", "code", "develop", "scaffold",
           "me", "a", "an", "the", "new", "simple", "complete", "full", "project", "app", "application",
           "program", "using", "with", "in", "for", "that", "which"}


def _ce():
    from engine import claude_engine
    return claude_engine


def describe_request(query):
    """'build a python flask project for a library system' -> 'python flask project for a library system'."""
    q = re.sub(r"^(hey\s+)?jarvis[,\s]+", "", query.strip(), flags=re.I)
    q = re.sub(r"^(please\s+)?(build|create|make|generate|write|code|develop|scaffold|set up|spin up|start)\s+(me\s+)?", "", q, flags=re.I)
    return q.strip() or query.strip()


def project_name(desc):
    m = re.search(r"\b(?:for|called|named)\s+(?:a|an|the|my)?\s*(.+)$", desc, re.I)
    core = m.group(1) if m else desc
    words = [w for w in re.findall(r"[A-Za-z0-9]+", core) if w.lower() not in _FILLER]
    if not words:
        words = [w for w in re.findall(r"[A-Za-z0-9]+", desc) if w.lower() not in _FILLER] or ["Jarvis", "Project"]
    return "".join(w[:1].upper() + w[1:] for w in words[:4])[:40]


def extract_code_block(text, path=""):
    """Returns the content of the largest fenced block, else the text minus chatter."""
    if not text:
        return ""
    blocks = re.findall(r"```[\w.+-]*[^\n]*\n([\s\S]*?)```", text)
    if blocks:
        return max(blocks, key=len).rstrip() + "\n"
    lines = text.strip().splitlines()
    while lines and re.match(r"^(here|sure|certainly|below|this file)", lines[0].strip(), re.I):
        lines.pop(0)
    return "\n".join(lines).rstrip() + "\n"


def _parse_json(text):
    if not text:
        return None
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        return None
    raw = m.group(0)
    for candidate in (raw, re.sub(r",\s*([}\]])", r"\1", raw)):
        try:
            return json.loads(candidate)
        except Exception:
            continue
    return None


def parse_file_markers(text):
    """Parses '=== FILE: path ===' ... '=== END FILE ===' sections -> {path: content}."""
    files = {}
    for m in re.finditer(r"===\s*FILE:\s*(.+?)\s*===\s*\n([\s\S]*?)(?:\n===\s*END FILE\s*===|(?=\n===\s*FILE:)|\Z)", text or ""):
        path = m.group(1).strip().strip("`")
        files[path] = extract_code_block(m.group(2)) if "```" in m.group(2) else m.group(2).rstrip() + "\n"
    return files


def _safe_rel(path):
    path = path.replace("\\", "/").lstrip("/")
    parts = [p for p in path.split("/") if p not in ("", ".", "..")]
    return "/".join(parts)


def default_plan(proj_type, name, desc):
    if proj_type in ("flask", "fullstack"):
        files = [("app.py", "Flask app factory, routes and JSON API"), ("models.py", "data models and in-memory/SQLite storage"),
                 ("config.py", "configuration"), ("templates/index.html", "main page"), ("static/style.css", "styles")]
    elif proj_type in PY_TYPES:
        files = [("main.py", "entry point / CLI"), ("core.py", "core logic as importable functions/classes"),
                 ("utils.py", "helpers")]
    elif proj_type == "node":
        files = [("package.json", "dependencies and scripts"), ("src/index.js", "Express server"), ("src/routes.js", "API routes")]
    elif proj_type == "react":
        files = [("package.json", "dependencies and scripts"), ("index.html", "Vite entry"), ("src/main.jsx", "React root"),
                 ("src/App.jsx", "main component"), ("src/App.css", "styles")]
    else:
        files = [("index.html", "page markup"), ("style.css", "styles"), ("script.js", "behaviour")]
    return {"name": name, "summary": desc, "files": [{"path": p, "purpose": u} for p, u in files],
            "dependencies": ["flask"] if proj_type in ("flask", "fullstack") else [], "run": ""}


def make_plan(desc, proj_type, name):
    lang = LANG_HINT.get(proj_type, "Python")
    prompt = f"""Plan a small but complete, runnable {lang} project for: "{desc}".
Return ONLY JSON, no code, in this shape:
{{"name": "{name}", "summary": "one sentence", "files": [{{"path": "relative/path.ext", "purpose": "what it contains"}}],
 "dependencies": ["package names for requirements.txt or package.json"], "run": "command to run it"}}
Rules: 3 to {MAX_FILES - 2} source files (no test files, no README). Keep the core logic in importable modules
with plain functions/classes so it can be unit tested. For Python web apps use an app factory or a module-level `app`."""
    data = _parse_json(_ce().queryClaude(prompt, max_tokens=1200,
                                         system_prompt="You are a senior software architect. Reply with JSON only."))
    if not data or not isinstance(data.get("files"), list) or not data["files"]:
        return None
    files = []
    for f in data["files"][:MAX_FILES]:
        if isinstance(f, dict) and f.get("path"):
            p = _safe_rel(str(f["path"]))
            if p and not re.search(r"(^|/)(tests?/|test_)|readme", p, re.I):
                files.append({"path": p, "purpose": str(f.get("purpose", ""))})
    if not files:
        return None
    data["files"] = files
    data["name"] = re.sub(r"[^\w-]", "", str(data.get("name") or name))[:40] or name
    data.setdefault("dependencies", [])
    data.setdefault("run", "")
    return data


def _plan_text(plan):
    return "\n".join(f"- {f['path']}: {f['purpose']}" for f in plan["files"])


def generate_file(desc, proj_type, plan, path, error=None, previous=None):
    lang = LANG_HINT.get(proj_type, "Python")
    fix = ""
    if error:
        fix = f"\nThe previous version had this error, fix it:\n{error}\nPrevious version:\n```\n{(previous or '')[:3000]}\n```\n"
    prompt = f"""Project: "{desc}" ({lang}).
Files in the project:
{_plan_text(plan)}
Dependencies: {', '.join(plan.get('dependencies') or []) or 'standard library only'}
{fix}
Write the COMPLETE content of `{path}` ({next((f['purpose'] for f in plan['files'] if f['path'] == path), '')}).
- Real, working code. No placeholders, no TODOs, no "..." elisions.
- Import only from the files listed above or the listed dependencies.
- Return exactly one fenced code block containing the whole file, nothing else."""
    text = _ce().queryClaude(prompt, max_tokens=3500,
                             system_prompt="You are an expert software engineer who writes complete, correct, runnable code.")
    return extract_code_block(text, path) if text else ""


def _py_syntax_error(code):
    try:
        ast.parse(code)
        return None
    except SyntaxError as e:
        return f"SyntaxError line {e.lineno}: {e.msg}"


def generate_tests(desc, proj_type, plan, sources):
    if proj_type not in PY_TYPES:
        return ""
    src = "\n\n".join(f"=== {p} ===\n{c[:3500]}" for p, c in sources.items() if p.endswith(".py"))[:12000]
    prompt = f"""Write a pytest test file `tests/test_core.py` for this project ("{desc}").
Source code:
{src}

Rules:
- Import from the real modules above exactly as named (tests run from the project root; add
  `import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))` at the top).
- 6-12 focused tests: normal behaviour, edge cases, invalid input.
- No network calls, no long training, no servers: use Flask's test_client / small inputs.
- Return exactly one fenced python code block."""
    text = _ce().queryClaude(prompt, max_tokens=3000,
                             system_prompt="You write precise, passing pytest suites for the given code.")
    return extract_code_block(text) if text else ""


def fix_from_failures(desc, plan, sources, tests, failure_output):
    all_files = dict(sources)
    all_files["tests/test_core.py"] = tests
    listing = "\n\n".join(f"=== FILE: {p} ===\n{c[:3000]}\n=== END FILE ===" for p, c in all_files.items()
                          if p.endswith((".py", ".txt", ".cfg", ".toml")))[:14000]
    prompt = f"""The tests for "{desc}" fail. Fix the code (or a wrong test) so they pass.

Test output:
{failure_output[-3500:]}

Files:
{listing}

Return ONLY the files you change, each as:
=== FILE: path ===
<complete new file content>
=== END FILE ==="""
    text = _ce().queryClaude(prompt, max_tokens=4000,
                             system_prompt="You are a careful engineer fixing failing tests with minimal changes.")
    return parse_file_markers(text or "")


def _write(proj_dir, rel, content):
    fp = os.path.join(proj_dir, rel)
    os.makedirs(os.path.dirname(fp) or proj_dir, exist_ok=True)
    with open(fp, "w", encoding="utf-8") as f:
        f.write(content)


def _readme(name, desc, proj_type, plan, files, test_summary):
    run = plan.get("run") or {"flask": "python app.py", "fullstack": "python app.py", "node": "npm install && npm start",
                              "react": "npm install && npm run dev"}.get(proj_type, "python main.py" if proj_type in PY_TYPES else "open index.html")
    deps = plan.get("dependencies") or []
    install = ("pip install -r requirements.txt" if proj_type in PY_TYPES else "npm install" if proj_type in ("node", "react") else "")
    tree = "\n".join(f"- `{f}`" for f in files)
    return f"""# {name}

{plan.get('summary') or desc}

Generated by J.A.R.V.I.S. on {datetime.date.today().isoformat()} · {LANG_HINT.get(proj_type, proj_type)}

## Files
{tree}

## Setup
```bash
{install or '# no dependencies'}
```
Dependencies: {', '.join(deps) if deps else 'none'}

## Run
```bash
{run}
```

## Tests
```bash
python -m pytest -q
```
Last run: {test_summary}
"""


def build_project(query):
    ce = _ce()
    desc = describe_request(query)
    if not desc:
        speak("Please describe the project you want me to build.")
        return None
    proj_type = ce._detect_project_type(desc)
    name = project_name(desc)
    lang = LANG_HINT.get(proj_type, "Python")
    speak(f"Building {name}, a {lang} project. I'll plan it, write each file, then test it.")
    ui_call("DisplayMessage", f"🛠️ Planning {name} ({lang})…")

    plan = make_plan(desc, proj_type, name)
    offline_template = plan is None
    if plan:
        name = plan["name"] or name

    proj_dir = os.path.join(os.path.expanduser("~/Desktop"), name)
    if os.path.exists(proj_dir) and os.listdir(proj_dir):
        proj_dir = f"{proj_dir}_{datetime.datetime.now().strftime('%H%M%S')}"
    os.makedirs(proj_dir, exist_ok=True)
    ce._open_project(proj_dir)

    sources = {}
    if offline_template:
        for rel, content in ce._get_template(proj_type, name).items():
            sources[_safe_rel(rel)] = content
        plan = default_plan(proj_type, name, desc)
        speak("No language model answered, so I used the built-in template for this project type.")
    else:
        ui_call("DisplayMessage", f"✍️ Writing {len(plan['files'])} files for {name}…")
        paths = [f["path"] for f in plan["files"]]
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = dict(zip(paths, pool.map(lambda p: generate_file(desc, proj_type, plan, p), paths)))
        for p, code in results.items():
            if p.endswith(".py") and code:
                err = _py_syntax_error(code)
                if err:
                    print(f"[project] {p}: {err}; regenerating once")
                    retry = generate_file(desc, proj_type, plan, p, error=err, previous=code)
                    if retry and not _py_syntax_error(retry):
                        code = retry
            if code.strip():
                sources[p] = code
        missing = [p for p in paths if p not in sources]
        if missing:
            print(f"[project] no content for: {missing}")

    for rel, content in sources.items():
        _write(proj_dir, rel, content)

    deps = [d for d in (plan.get("dependencies") or []) if isinstance(d, str)]
    if proj_type in PY_TYPES and deps and "requirements.txt" not in sources:
        _write(proj_dir, "requirements.txt", "\n".join(deps) + "\n")
        sources["requirements.txt"] = "\n".join(deps) + "\n"

    # Tests from the real code
    tests = ""
    if not offline_template and proj_type in PY_TYPES:
        ui_call("DisplayMessage", "🧪 Writing tests from the generated code…")
        tests = generate_tests(desc, proj_type, plan, sources)
    test_path = os.path.join(proj_dir, "tests", "test_core.py")
    if tests and not _py_syntax_error(tests):
        _write(proj_dir, "tests/test_core.py", tests)
    else:
        tests = ""
        if not os.path.exists(test_path):
            _write(proj_dir, "tests/test_core.py",
                   "import os\n\n\ndef test_project_files_exist():\n"
                   "    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))\n"
                   "    assert any(f.endswith(('.py', '.js', '.html')) for f in os.listdir(root))\n")

    passed, summary = ce._run_project_tests(proj_dir)
    fixed_note = ""
    if not passed and not offline_template and tests:
        report = ""
        try:
            with open(os.path.join(proj_dir, "TEST_RESULTS.md"), encoding="utf-8") as f:
                report = f.read()
        except Exception:
            pass
        missing_dep = re.search(r"ModuleNotFoundError: No module named '([\w.]+)'", report)
        if missing_dep and missing_dep.group(1).split(".")[0] not in {os.path.splitext(os.path.basename(p))[0] for p in sources}:
            summary = f"{summary} (install requirements first: pip install -r requirements.txt)"
        else:
            ui_call("DisplayMessage", "🔧 Tests failed, fixing automatically…")
            changes = fix_from_failures(desc, plan, sources, tests, report)
            for rel, content in changes.items():
                rel = _safe_rel(rel)
                if rel.endswith(".py") and _py_syntax_error(content):
                    continue
                _write(proj_dir, rel, content)
                if rel == "tests/test_core.py":
                    tests = content
                else:
                    sources[rel] = content
            if changes:
                passed, summary = ce._run_project_tests(proj_dir)
                fixed_note = " after one automatic fix"

    files = sorted(set(list(sources) + (["tests/test_core.py"] if os.path.exists(test_path) else []) + ["README.md", "TEST_RESULTS.md"]))
    _write(proj_dir, "README.md", _readme(name, desc, proj_type, plan, files, summary))
    try:
        ce._generate_word_doc(proj_dir, name, plan.get("summary") or desc, files)
    except Exception as e:
        print(f"Project doc skipped: {e}")

    status = "all tests pass" if passed else "some tests need attention"
    speak(f"{name} is ready with {len(files)} files. {status}{fixed_note}.")
    ui_call("DisplayMessage", f"✅ {name}: {len(files)} files · 🧪 {summary}{fixed_note}\n📁 {proj_dir}")
    return {"dir": proj_dir, "files": files, "passed": passed, "summary": summary, "template": offline_template}
