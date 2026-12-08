"""
Write a small program on request, open it in VS Code, run it and show the output.

  "write a cpp code in vs code for fibonacci nth term"
  "open vs code and write a python program to swap two numbers"
  "write python code to swap two numbers in an online code editor"
"""
import os
import re
import shutil
import subprocess
import platform
import webbrowser

CODE_DIR = os.path.expanduser("~/Jarvis_Code")

# language -> (file extension, words that select it)
LANGS = {
    "cpp":        (".cpp",  r"c\+\+|cpp|c plus plus|cplusplus"),
    "c":          (".c",    r"\bc\b(?!\+)|\bc language\b"),
    "python":     (".py",   r"python|py\b"),
    "java":       (".java", r"\bjava\b(?!script)"),
    "javascript": (".js",   r"javascript|\bjs\b|node"),
    "html":       (".html", r"\bhtml\b"),
}

ONLINE_EDITORS = {
    "cpp": "https://www.programiz.com/cpp-programming/online-compiler/",
    "c": "https://www.programiz.com/c-programming/online-compiler/",
    "python": "https://www.programiz.com/python-programming/online-compiler/",
    "java": "https://www.programiz.com/java-programming/online-compiler/",
    "javascript": "https://www.programiz.com/javascript/online-compiler/",
    "html": "https://www.programiz.com/html/online-compiler/",
}

_WRITE = re.compile(r"\b(write|generate|create|make|give|code)\b")
_CODE = re.compile(r"\b(code|program|programme|script|function)\b")
_EDITOR = re.compile(r"\b(vscode|editor|ide|compiler)\b")
_NOT_MINE = re.compile(r"\b(project|website|web app|review|explain|refactor|unit tests?|document|docstrings?|assignment|presentation|ppt|report)\b")


def detect_language(q):
    for lang, (_, pat) in LANGS.items():
        if lang == "c":
            continue
        if re.search(pat, q):
            return lang
    if re.search(LANGS["c"][1], q):
        return "c"
    return None


def is_write_code_request(q):
    """True for 'write <lang> code for X [in vs code / editor]'."""
    if _NOT_MINE.search(q):
        return False
    if not (_WRITE.search(q) and _CODE.search(q)):
        return False
    return bool(detect_language(q) or _EDITOR.search(q))


_last_task = {"task": None, "lang": None}
_FOLLOW_UP = {"same", "it", "that", "this", "same thing", "the same", "again", "same code"}


def _task_text(q):
    q = re.sub(r"\b(i mean|i want( to)?|i need( to)?|can you|could you|please|for me|which|that|will|"
               r"finding|find|calculate|calculating|print|printing|of|with|using|language|lang)\b", " ", q)
    t = re.sub(r"\b(open|launch|vscode|in|on|an?|any|online|code editor|editor|ide|compiler|and|then|"
               r"write|generate|create|make|give|me|please|the|code|program|programme|script|for|to|"
               r"c\+\+|cpp|c|python|java|javascript|js|html)\b", " ", q)
    return re.sub(r"\s+", " ", t).strip() or "hello world"


def _slug(text):
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return (s[:40] or "program").strip("_")


def _extract_code(text):
    blocks = re.findall(r"```[\w+#-]*\n([\s\S]*?)```", text or "")
    if blocks:
        return max(blocks, key=len).strip() + "\n"
    return (text or "").strip() + "\n"


def open_in_vscode(path):
    """Open a file or folder in VS Code. Returns True if it opened."""
    if platform.system() == "Windows":
        return os.system(f'code "{path}"') == 0
    cmds = [
        ["open", "-a", "Visual Studio Code", path],
        ["open", "-b", "com.microsoft.VSCode", path],
        ["open", "-a", os.path.expanduser("~/Desktop/Visual Studio Code.app"), path],
        ["open", "-a", os.path.expanduser("~/Applications/Visual Studio Code.app"), path],
        ["open", "-a", os.path.expanduser("~/Downloads/Visual Studio Code.app"), path],
    ]
    cli = shutil.which("code")
    if cli:
        cmds.insert(0, [cli, path])
    for cmd in cmds:
        try:
            if subprocess.call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0:
                return True
        except Exception:
            pass
    return False


_READS_INPUT = re.compile(r"\bcin\s*>>|\bscanf\s*\(|\bgets\s*\(|\binput\s*\(|\bScanner\s*\(|readline|prompt\s*\(")


def _python_cmd():
    import sys
    return "python3" if getattr(sys, "frozen", False) else sys.executable


def _run_command(path, lang):
    """Shell command that compiles (if needed) and runs the file."""
    import shlex
    folder, name = os.path.split(path)
    base = os.path.splitext(name)[0]
    qp, qe = shlex.quote(path), shlex.quote(os.path.join(folder, base))
    return {
        "cpp": f"g++ -std=c++17 {qp} -o {qe} && {qe}",
        "c": f"gcc {qp} -o {qe} && {qe}",
        "python": f"{shlex.quote(_python_cmd())} {qp}",
        "java": f"cd {shlex.quote(folder)} && java {shlex.quote(name)}",
        "javascript": f"node {qp}",
    }.get(lang)


def _mac_compiler_missing(lang):
    """On macOS, g++/gcc are stubs until Apple's command line tools are installed."""
    if lang not in ("cpp", "c") or platform.system() != "Darwin":
        return False
    try:
        return subprocess.call(["xcode-select", "-p"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) != 0
    except Exception:
        return True


def _run_in_terminal(path, lang):
    """Open Terminal and run the program there so the user can type its input."""
    cmd = _run_command(path, lang)
    if not cmd or platform.system() != "Darwin":
        return False
    script = cmd.replace("\\", "\\\\").replace('"', '\\"')
    try:
        return subprocess.call(["osascript", "-e", f'tell application "Terminal" to do script "{script}"',
                                "-e", 'tell application "Terminal" to activate'],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0
    except Exception:
        return False


def _run(path, lang):
    """Compile/run the file. Returns (ok, output)."""
    folder, name = os.path.split(path)
    base = os.path.splitext(name)[0]
    try:
        if lang == "cpp":
            exe = os.path.join(folder, base)
            c = subprocess.run(["g++", "-std=c++17", "-O2", path, "-o", exe], capture_output=True, text=True, timeout=60)
            if c.returncode != 0:
                return False, "Compile error:\n" + c.stderr.strip()
            r = subprocess.run([exe], capture_output=True, text=True, timeout=15, input="")
        elif lang == "c":
            exe = os.path.join(folder, base)
            c = subprocess.run(["gcc", path, "-o", exe], capture_output=True, text=True, timeout=60)
            if c.returncode != 0:
                return False, "Compile error:\n" + c.stderr.strip()
            r = subprocess.run([exe], capture_output=True, text=True, timeout=15, input="")
        elif lang == "python":
            r = subprocess.run([_python_cmd(), path], capture_output=True, text=True, timeout=15, input="")
        elif lang == "java":
            r = subprocess.run(["java", path], capture_output=True, text=True, timeout=30, input="", cwd=folder)
        elif lang == "javascript":
            r = subprocess.run(["node", path], capture_output=True, text=True, timeout=15, input="")
        else:
            return True, ""
    except FileNotFoundError as e:
        return False, f"Can't run it: {e.filename} is not installed."
    except subprocess.TimeoutExpired:
        return False, "The program took too long and was stopped."
    out = (r.stdout + ("\n" + r.stderr if r.stderr else "")).strip()
    return r.returncode == 0, out or "(no output)"


def writeCodeInEditor(query):
    from engine.command import speak, ui_call
    from engine.claude_engine import queryClaude

    q = query.lower()
    task = _task_text(q)
    lang = detect_language(q)
    if task in _FOLLOW_UP or task == "hello world" and _last_task["task"] and not lang:
        task = _last_task["task"] or task
    lang = lang or _last_task["lang"] or "python"
    _last_task.update(task=task, lang=lang)
    ext = LANGS[lang][0]
    online = "online" in q

    speak(f"Writing {lang.replace('cpp', 'C plus plus')} code for {task}.")
    prompt = (
        f"Write a complete, runnable {lang} program for: {task}.\n"
        "Rules: return ONLY one code block. Do not read from standard input; "
        "use example values inside main and print the results clearly. "
        "Keep it short, with brief comments."
        + (" The public class must be named Main." if lang == "java" else "")
    )
    resp = queryClaude(prompt, system_prompt="You are an expert programmer. Reply with a single code block only.",
                       max_tokens=2000)
    if not resp:
        speak("I couldn't reach Claude or the local Ollama model to write the code. Check that Ollama is running.")
        return False
    code = _extract_code(resp)

    os.makedirs(CODE_DIR, exist_ok=True)
    fname = "Main.java" if lang == "java" else _slug(task) + ext
    path = os.path.join(CODE_DIR, fname)
    with open(path, "w") as f:
        f.write(code)

    if online:
        try:
            subprocess.run(["pbcopy"], input=code, text=True, timeout=5)
            copied = True
        except Exception:
            copied = False
        webbrowser.open(ONLINE_EDITORS.get(lang, ONLINE_EDITORS["python"]))
        ui_call("receiverText", f"Code ({fname}):\n\n{code}")
        speak("I opened an online editor" + (" and copied the code. Press Command V to paste it, then Run." if copied else "."),
              chat=True)
        return True

    opened = open_in_vscode(path)
    lead = "Opened it in VS Code. " if opened else f"Saved it to {path}, but I couldn't find VS Code. "

    if lang == "html":
        webbrowser.open("file://" + path)
        ui_call("receiverText", f"Saved to {path}\n\n{code}")
        speak(lead + "I also opened the page in your browser.", chat=False)
        return True

    if _mac_compiler_missing(lang):
        ui_call("receiverText", f"Saved to {path}\n\n{code}\n--- Not run ---\n"
                "Your Mac has no C/C++ compiler yet. Open Terminal and run:  xcode-select --install\n"
                "After it finishes, ask me again and I'll run it.")
        speak(lead + "I can't run it yet because Apple's command line tools are missing. "
              "Run xcode-select dash dash install in Terminal once.", chat=False)
        return True

    if _READS_INPUT.search(code):
        started = _run_in_terminal(path, lang)
        ui_call("receiverText", f"Saved to {path}\n\n{code}\n--- Run ---\n"
                + ("This program asks for input, so I started it in Terminal. Type your value there."
                   if started else "This program asks for input. Run it from VS Code's terminal."))
        speak(lead + ("It needs your input, so I started it in Terminal." if started
                      else "It needs input; run it from the VS Code terminal."), chat=False)
        return True

    ok, output = _run(path, lang)
    print(f"[CODE] {path} ran ok={ok}\n{output}")
    if not ok and "not installed" not in output and "too long" not in output:
        # One automatic repair attempt: show the model its own error.
        speak("The first version had an error. Fixing it now.", chat=False)
        fixed = queryClaude(
            f"This {lang} program fails.\n\nCode:\n```\n{code}```\n\nError:\n{output[:1500]}\n\n"
            "Return the corrected complete program as ONE code block. Do not read from standard input.",
            system_prompt="You are an expert programmer. Reply with a single code block only.", max_tokens=2000)
        if fixed:
            code = _extract_code(fixed)
            with open(path, "w") as f:
                f.write(code)
            ok, output = _run(path, lang)
            print(f"[CODE] after fix ok={ok}\n{output}")
    ui_call("receiverText", f"Saved to {path}\n\n{code}\n--- Output ---\n{output}")
    if ok:
        first = output.splitlines()[0] if output else ""
        speak(lead + "It ran successfully." + (f" Output: {first[:120]}" if first else ""), chat=False)
    else:
        speak(lead + "It didn't run cleanly. The error is in the chat.", chat=False)
    return True
