import os
import sys
import time
import urllib.parse
import subprocess
import datetime
import eel
from engine.command import speak, ui_call

def _run_applescript(script):
    """Executes AppleScript on macOS and returns output string."""
    try:
        res = subprocess.run(
            ['osascript', '-e', script],
            capture_output=True,
            text=True,
            timeout=15
        )
        if res.returncode == 0:
            return res.stdout.strip()
        else:
            print(f"AppleScript error: {res.stderr.strip()}")
            return ""
    except Exception as e:
        print(f"Failed to run AppleScript: {e}")
        return ""


def ensureWhatsAppTab():
    """
    Ensures that WhatsApp Web is opened in Safari.
    """
    script = '''
    tell application "Safari"
        activate
        if not (exists window 1) then
            make new document with properties {URL:"https://web.whatsapp.com"}
            return "OPENED_NEW_WINDOW"
        else
            set hasWA to false
            repeat with w in (every window)
                repeat with t in (every tab of w)
                    try
                        if (URL of t) contains "web.whatsapp.com" then
                            set hasWA to true
                        end if
                    end try
                end repeat
            end repeat
            
            if not hasWA then
                tell window 1
                    make new tab with properties {URL:"https://web.whatsapp.com"}
                end tell
                return "OPENED_TAB"
            else
                return "ALREADY_OPEN"
            end if
        end if
    end tell
    '''
    res = _run_applescript(script)
    if not res:
        subprocess.call(['open', '-a', 'Safari', 'https://web.whatsapp.com'])
        return "OPENED_TAB"
    return res


def getWhatsAppScrapedText():
    """
    Scrapes the visible conversation and contact list text from Safari's WhatsApp Web tab.
    """
    script = '''
    tell application "Safari"
        if not (exists window 1) then
            return "SAFARI_NOT_RUNNING"
        end if
        
        repeat with w in (every window)
            repeat with t in (every tab of w)
                try
                    set tabURL to URL of t
                    if tabURL contains "web.whatsapp.com" then
                        try
                            set waText to do JavaScript "document.body.innerText" in t
                            return "TAB_TITLE: " & (name of t) & "\\nCONTENT: " & waText
                        on error err
                            return "ERROR_JS_DISABLED"
                        end try
                    end if
                end try
            end repeat
        end repeat
        
        return "NO_WA_TAB"
    end tell
    '''
    return _run_applescript(script)


def _open_url(url):
    """Opens a URL on macOS, Windows or Linux."""
    import platform as _pf
    if _pf.system() == "Darwin":
        subprocess.run(["open", url])
    else:
        import webbrowser
        webbrowser.open(url)


@eel.expose
def openWhatsAppDesktopApp():
    """Opens the native WhatsApp macOS desktop application if installed."""
    import platform as _pf
    if _pf.system() == "Darwin" and os.path.exists("/Applications/WhatsApp.app"):
        subprocess.run(['open', '-a', 'WhatsApp'])
        return True
    if _pf.system() == "Windows":
        try:
            os.startfile("whatsapp:")  # WhatsApp desktop from the Microsoft Store
            return True
        except OSError:
            pass
    _open_url('https://web.whatsapp.com')
    return False


@eel.expose
def sendWhatsAppDirectMessage(recipient, message):
    """
    Resolves recipient from contact database if needed and opens direct WhatsApp chat.
    """
    import urllib.parse
    from engine.features import findContact

    clean_phone = ""
    contact_name = recipient.strip()

    # If recipient has digits, extract phone number
    if any(ch.isdigit() for ch in recipient):
        clean_phone = "".join(ch for ch in recipient if ch.isdigit() or ch == '+')
    else:
        # Search in SQLite database
        try:
            phone_result, name_result = findContact(recipient)
            if phone_result and phone_result != 0:
                clean_phone = str(phone_result).replace(" ", "").replace("-", "")
                contact_name = name_result
        except Exception as e:
            print(f"Error querying contact: {e}")

    encoded_msg = urllib.parse.quote(message.strip())

    if clean_phone:
        # Clean international prefix
        if not clean_phone.startswith("+"):
            if len(clean_phone) == 10:
                clean_phone = "+91" + clean_phone
        num_only = clean_phone.replace("+", "")
        wa_url = f"https://web.whatsapp.com/send?phone={num_only}&text={encoded_msg}"
        speak(f"Opening WhatsApp chat with {contact_name}...")
        _open_url(wa_url)
    else:
        # Fallback to general compose or search in WhatsApp
        wa_url = f"https://web.whatsapp.com/send?text={encoded_msg}"
        speak(f"Opening WhatsApp draft...")
        _open_url(wa_url)

    return True


# ---------------------------------------------------------------------------
#  WhatsApp brief: open WhatsApp Web, read the chat list, summarise it
# ---------------------------------------------------------------------------
import re
import json
import platform
import tempfile

WA_URL = "https://web.whatsapp.com"

# Reads the chat list (sidebar) only: name, time, last message preview, unread count.
_CHAT_LIST_JS = r"""
(function () {
  try {
    var pane = document.querySelector('#pane-side');
    if (!pane) {
      var qr = document.querySelector('canvas[aria-label], [data-ref], [data-testid="qrcode"]');
      return JSON.stringify({state: qr ? 'qr' : 'loading'});
    }
    var rows = pane.querySelectorAll('[role="listitem"], [role="row"]');
    var out = [];
    for (var i = 0; i < rows.length && out.length < 40; i++) {
      var r = rows[i];
      var lines = (r.innerText || '').split('\n').map(function (x) { return x.trim(); })
                                       .filter(function (x) { return x.length; });
      if (lines.length < 2) continue;
      var unread = 0;
      var b = r.querySelector('[aria-label*="unread"], [aria-label*="Unread"]');
      if (b) { var m = (b.getAttribute('aria-label') || '').match(/\d+/); unread = m ? parseInt(m[0], 10) : 1; }
      out.push({lines: lines.slice(0, 6), unread: unread});
    }
    return JSON.stringify({state: 'ok', chats: out});
  } catch (e) { return JSON.stringify({state: 'error', error: String(e)}); }
})()
"""

_TIME_RE = re.compile(r"^(\d{1,2}[:.]\d{2}(\s?[ap]\.?m\.?)?|yesterday|today|monday|tuesday|wednesday|thursday|friday|"
                      r"saturday|sunday|\d{1,2}/\d{1,2}/\d{2,4}|\d{1,2}-\d{1,2}-\d{2,4})$", re.I)
_NOISE = {"typing…", "typing...", "pinned", "muted", "archived", "draft"}


def parse_chat_rows(rows):
    """Turns raw chat-list rows into [{name, time, message, unread}]."""
    chats = []
    for row in rows or []:
        lines = [l for l in row.get("lines", []) if l.lower() not in _NOISE]
        if not lines:
            continue
        name, rest = lines[0], lines[1:]
        when = next((l for l in rest if _TIME_RE.match(l)), "")
        msg_parts = [l for l in rest if l != when and not re.fullmatch(r"\d{1,4}", l)]
        message = " ".join(msg_parts).strip()
        unread = int(row.get("unread") or 0)
        if not unread:  # badge without aria-label: a bare number in the row
            nums = [l for l in rest if re.fullmatch(r"\d{1,4}", l)]
            unread = int(nums[-1]) if nums else 0
        chats.append({"name": name[:60], "time": when, "message": message[:200], "unread": unread})
    return chats


def build_brief(chats, max_items=5):
    """Offline summary (no AI needed). Returns (spoken_text, markdown)."""
    unread = sorted([c for c in chats if c["unread"]], key=lambda c: -c["unread"])
    total = sum(c["unread"] for c in unread)
    if unread:
        who = ", ".join(c["name"] for c in unread[:3])
        spoken = (f"You have {total} unread message{'s' if total != 1 else ''} in {len(unread)} "
                  f"chat{'s' if len(unread) != 1 else ''}. Most from {who}. ")
        top = unread[0]
        if top["message"]:
            spoken += f"{top['name']} says: {top['message'][:90]}"
    elif chats:
        spoken = f"No unread WhatsApp messages. Your latest chat is with {chats[0]['name']}."
    else:
        spoken = "I couldn't see any chats in WhatsApp yet."

    md = ["## 💬 WhatsApp Brief", ""]
    md.append(f"**{total} unread** in **{len(unread)}** chat(s) · {len(chats)} recent chats scanned")
    md.append("")
    if unread:
        md.append("### 🔴 Unread")
        for c in unread[:max_items]:
            md.append(f"- **{c['name']}** ({c['unread']}) {('· ' + c['time']) if c['time'] else ''} — {c['message'] or '…'}")
        md.append("")
    recent = [c for c in chats if not c["unread"]][:max_items]
    if recent:
        md.append("### 🟡 Recent")
        for c in recent:
            md.append(f"- **{c['name']}** {('· ' + c['time']) if c['time'] else ''} — {c['message'] or '…'}")
    return spoken.strip(), "\n".join(md)


def _osascript(script, timeout=15):
    try:
        res = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=timeout)
        if res.returncode != 0:
            err = res.stderr.strip()
            if "JavaScript" in err or "Apple Events" in err or "-1743" in err or "(-2700)" in err:
                return "ERROR_JS_DISABLED"
            print(f"AppleScript error: {err[:200]}")
            return ""
        return res.stdout.strip()
    except Exception as e:
        print(f"osascript failed: {e}")
        return ""


def _run_js_in_wa_tab(js):
    """Runs JS in an open WhatsApp Web tab in Safari or Chrome (macOS).
    Returns (browser, result) or (None, 'NO_WA_TAB')."""
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(js)
        js_path = f.name
    try:
        for app, cmd in (("Safari", 'do JavaScript js in t'), ("Google Chrome", 'execute t javascript js')):
            if not _app_running(app):
                continue
            script = f"""
            set js to (read POSIX file "{js_path}" as «class utf8»)
            tell application "{app}"
                repeat with w in (every window)
                    repeat with t in (every tab of w)
                        if (URL of t) contains "web.whatsapp.com" then
                            try
                                return {cmd}
                            on error
                                return "ERROR_JS_DISABLED"
                            end try
                        end if
                    end repeat
                end repeat
            end tell
            return "NO_WA_TAB"
            """
            out = _osascript(script)
            if out and out != "NO_WA_TAB":
                return app, out
        return None, "NO_WA_TAB"
    finally:
        try:
            os.unlink(js_path)
        except OSError:
            pass


def _app_running(app):
    out = _osascript(f'application "{app}" is running', timeout=5)
    return out.strip().lower() == "true"


def _open_whatsapp_web():
    """Opens WhatsApp Web in the browser that can be read (Safari by default, Chrome if chosen)."""
    browser = os.environ.get("JARVIS_WA_BROWSER", "Safari")
    if platform.system() == "Darwin":
        if browser.lower().startswith("chrome") and os.path.exists("/Applications/Google Chrome.app"):
            subprocess.run(["open", "-a", "Google Chrome", WA_URL])
        else:
            ensureWhatsAppTab()
    else:
        import webbrowser
        webbrowser.open(WA_URL)


def _ai_brief(chats, timeout=12):
    """Optional 2-3 sentence AI summary via Claude; returns None if not available quickly."""
    try:
        from engine import claude_engine as ce
        import time as _t
        if ce.is_offline() or not os.environ.get("ANTHROPIC_API_KEY") or _t.time() < ce._claude_paused_until[0]:
            return None
        lines = "\n".join(f"{c['name']} ({c['unread']} unread, {c['time']}): {c['message']}" for c in chats[:15])
        prompt = ("These are the latest WhatsApp chats (name, unread count, time, last message preview).\n"
                  f"{lines}\n\nWrite a 2-3 sentence spoken briefing: who needs a reply first and what about. "
                  "Plain sentences, no lists, no markdown.")
        import concurrent.futures as cf
        pool = cf.ThreadPoolExecutor(max_workers=1)
        fut = pool.submit(ce.queryClaude, prompt, "You are a concise personal assistant.", 250)
        pool.shutdown(wait=False)
        text = fut.result(timeout=timeout)
        if text and len(text.strip()) > 20 and "as an ai" not in text.lower():
            return text.strip()
    except Exception as e:
        print(f"WhatsApp AI brief skipped: {e}")
    return None


def _show(title, markdown):
    ui_call("DisplayMessage", markdown)
    ui_call("openWhatsAppSummaryUI", title, markdown)


def analyzeWhatsApp():
    """Opens WhatsApp (if needed), reads the chat list and speaks a short brief."""
    ui_call("DisplayMessage", "Checking WhatsApp messages...")

    if platform.system() != "Darwin":
        _open_whatsapp_web()
        msg = ("I opened WhatsApp Web in your browser. Reading and summarising messages needs macOS "
               "with Safari or Chrome, so on this computer please check the chats there.")
        speak(msg)
        _show("WhatsApp", f"## 💬 WhatsApp\n- Opened {WA_URL} in your default browser.\n- {msg}")
        return msg

    wait_s = float(os.environ.get("JARVIS_WA_WAIT", "30"))
    browser, out = _run_js_in_wa_tab(_CHAT_LIST_JS)
    if out == "NO_WA_TAB":
        speak("Opening WhatsApp. Give me a few seconds to read your chats.")
        _open_whatsapp_web()
        out = ""

    deadline = time.time() + wait_s
    announced_qr = False
    data = {}
    while True:
        if out and out != "NO_WA_TAB":
            if out == "ERROR_JS_DISABLED":
                break
            try:
                data = json.loads(out)
            except ValueError:
                data = {"state": "loading"}
            if data.get("state") == "ok" and data.get("chats"):
                break
            if data.get("state") == "qr" and not announced_qr:
                announced_qr = True
                speak("WhatsApp is asking you to link your phone. Scan the QR code and I'll read your chats.")
                _show("Link WhatsApp", "## 💬 Link WhatsApp\n- Open WhatsApp on your phone → **Linked devices** → "
                                       "**Link a device**, and scan the QR code in the browser.")
                deadline = max(deadline, time.time() + 45)
        if time.time() > deadline:
            break
        time.sleep(1.5)
        browser, out = _run_js_in_wa_tab(_CHAT_LIST_JS)

    if out == "ERROR_JS_DISABLED":
        speak("WhatsApp is open, but the browser blocks Jarvis from reading it. I've shown the one-time setup.")
        report = ("## 💬 Allow Jarvis to read WhatsApp (one time)\n"
                  "**Safari:** Settings → Advanced → tick *Show features for web developers*, then menu bar "
                  "**Develop → Allow JavaScript from Apple Events**.\n\n"
                  "**Chrome:** menu bar **View → Developer → Allow JavaScript from Apple Events**.\n\n"
                  "Then say **\"check WhatsApp\"** again.")
        _show("WhatsApp setup", report)
        return report

    chats = parse_chat_rows(data.get("chats")) if data.get("state") == "ok" else []
    if not chats:
        msg = ("WhatsApp is open but still loading, or not linked yet. Say check WhatsApp again in a moment."
               if not announced_qr else "WhatsApp isn't linked yet. Scan the QR code, then say check WhatsApp again.")
        speak(msg)
        _show("WhatsApp", f"## 💬 WhatsApp\n- {msg}")
        return msg

    spoken, markdown = build_brief(chats)
    ai = _ai_brief(chats)
    if ai:
        spoken = ai
        markdown = markdown.replace("## 💬 WhatsApp Brief\n", f"## 💬 WhatsApp Brief\n\n> {ai}\n", 1)

    try:
        report_dir = os.path.expanduser("~/Desktop/WhatsApp_Reports")
        os.makedirs(report_dir, exist_ok=True)
        path = os.path.join(report_dir, f"whatsapp_brief_{datetime.datetime.now():%Y-%m-%d_%H%M}.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(markdown)
        print(f"WhatsApp brief saved to: {path} (read via {browser})")
    except OSError as e:
        print(f"Could not save WhatsApp brief: {e}")

    speak(spoken)
    _show("WhatsApp Brief", markdown)
    return markdown
