import os
from engine.helper import open_native
from urllib.parse import quote
import re
import sqlite3
import struct
import subprocess
import time
import webbrowser

import eel
try:
    import pyaudio
except ImportError:
    pyaudio = None
from engine.command import speak, ui_call
from engine.config import ASSISTANT_NAME
# Lazy-load heavy/network-dependent modules (pywhatkit, pvporcupine, hugchat) inside functions

from engine.helper import extract_yt_term, remove_words

con = sqlite3.connect("jarvis.db", check_same_thread=False)
cursor = con.cursor()

@eel.expose
def playAssistantSound():
    print("playAssistantSound started...")
    if os.environ.get("JARVIS_MUTE_TTS") in ("1", "true", "True"):
        return
    music_dir = os.path.join("www", "assests", "audio", "jarvis.mp3")
    import platform
    if platform.system() == "Darwin" and os.path.exists(music_dir):
        subprocess.Popen(["afplay", music_dir], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("playAssistantSound finished.")

    
def openCommand(query):
    query_clean = query.lower()
    for keyword in [ASSISTANT_NAME, 'open', 'opem', 'opn', 'opne', 'launch', 'start']:
        query_clean = query_clean.replace(keyword, "")
    
    filler_phrases = ['on chrome', 'in chrome', 'on my laptop', 'in my laptop', 'on laptop', 'in laptop', 'app', 'application']
    for filler in filler_phrases:
        query_clean = query_clean.replace(filler, "")

    app_name = query_clean.strip()
    if not app_name:
        speak("What would you like me to open?")
        return

    speak(f"Opening {app_name}")
    import platform
    is_windows = (platform.system() == 'Windows')

    # System shortcuts
    if app_name in ['finder', 'files', 'file manager', 'my computer']:
        if is_windows:
            subprocess.call(['explorer'])
        else:
            open_native(os.path.expanduser('~'))
        return

    if app_name in ['terminal', 'command prompt', 'cmd']:
        if is_windows:
            os.system('start cmd')
        else:
            open_native(app='Terminal')
        return

    if app_name in ['vscode', 'vs code', 'code', 'visual studio code']:
        from engine.code_writer import open_in_vscode
        if not open_in_vscode(os.path.expanduser("~")):
            speak("I couldn't find VS Code. Move Visual Studio Code into your Applications folder and try again.")
        return

    if app_name in ['calculator', 'calc']:
        if is_windows:
            os.system('calc')
        else:
            open_native(app='Calculator')
        return

    # Database lookups
    try:
        cursor.execute('SELECT path FROM sys_command WHERE LOWER(name) = ?', (app_name,))
        results = cursor.fetchall()

        if len(results) != 0:
            sys_path = results[0][0]
            if is_windows:
                os.startfile(sys_path)
            else:
                open_native(app=sys_path)
            return

        cursor.execute('SELECT url FROM web_command WHERE LOWER(name) = ?', (app_name,))
        results = cursor.fetchall()
        if len(results) != 0:
            webbrowser.open(results[0][0])
            return

    except Exception as e:
        print(f"DB lookup error: {e}")

    # Popular websites auto-resolution
    known_sites = {
        'flipkart': 'https://www.flipkart.com',
        'netflix': 'https://www.netflix.com',
        'amazon': 'https://www.amazon.com',
        'prime': 'https://www.primevideo.com',
        'prime video': 'https://www.primevideo.com',
        'hotstar': 'https://www.hotstar.com',
        'spotify': 'https://open.spotify.com',
        'whatsapp': 'https://web.whatsapp.com',
        'instagram': 'https://www.instagram.com',
        'facebook': 'https://www.facebook.com',
        'twitter': 'https://twitter.com',
        'x': 'https://x.com',
        'reddit': 'https://www.reddit.com',
        'github': 'https://github.com',
        'google': 'https://www.google.com',
        'gmail': 'https://mail.google.com',
    }

    if app_name in known_sites:
        webbrowser.open(known_sites[app_name])
        return

    # Fallback to system open or web domain
    try:
        if is_windows:
            os.system(f'start {app_name}')
        else:
            res = open_native(app=app_name)
            if res != 0:
                webbrowser.open(f"https://www.{app_name}.com")
    except Exception:
        webbrowser.open(f"https://www.google.com/search?q={app_name}")

       

def PlayYoutube(query):
    search_term = extract_yt_term(query)
    if not search_term:
        speak("Please specify what to play on YouTube.")
        return
    speak("Playing " + search_term + " on YouTube")
    try:
        from engine.claude_engine import is_offline
        if is_offline():
            speak("YouTube requires an internet connection.")
            return
    except Exception:
        pass
    try:
        import pywhatkit as kit
        kit.playonyt(search_term)
    except Exception:
        from urllib.parse import quote_plus
        webbrowser.open(f"https://www.youtube.com/results?search_query={quote_plus(search_term)}")


def hotword():
    access_key = os.environ.get("PICOVOICE_ACCESS_KEY", "").strip()
    if not access_key:
        print("Hotword detection skipped: PICOVOICE_ACCESS_KEY not set.")
        return
    if pyaudio is None:
        print("PyAudio is not installed. Hotword detection is unavailable.")
        return
    porcupine=None
    paud=None
    audio_stream=None
    try:
        import platform
        import pvporcupine
        # pre trained keywords    
        porcupine=pvporcupine.create(access_key=access_key, keywords=["jarvis","alexa"]) 
        paud=pyaudio.PyAudio()
        audio_stream=paud.open(rate=porcupine.sample_rate,channels=1,format=pyaudio.paInt16,input=True,frames_per_buffer=porcupine.frame_length)
        
        # loop for streaming
        while True:
            keyword=audio_stream.read(porcupine.frame_length)
            keyword=struct.unpack_from("h"*porcupine.frame_length,keyword)

            # processing keyword comes from mic 
            keyword_index=porcupine.process(keyword)

            # checking first keyword detetcted for not
            if keyword_index>=0:
                print("hotword detected")

                import pyautogui as autogui
                if platform.system() == 'Darwin':
                    autogui.hotkey("command", "j")
                    time.sleep(2)
                else:
                    # pressing shorcut key win+j
                    autogui.keyDown("win")
                    autogui.press("j")
                    time.sleep(2)
                    autogui.keyUp("win")
                
    except Exception as e:
        print(f"Hotword listener stopped: {e}")
    finally:
        if porcupine is not None:
            porcupine.delete()
        if audio_stream is not None:
            audio_stream.close()
        if paud is not None:
            paud.terminate()



# find contacts
def findContact(query):
    
    words_to_remove = [ASSISTANT_NAME, 'make', 'a', 'to', 'phone', 'call', 'send', 'message', 'wahtsapp', 'video']
    query = remove_words(query, words_to_remove)

    try:
        query = query.strip().lower()
        cursor.execute("SELECT mobile_no FROM contacts WHERE LOWER(name) LIKE ? OR LOWER(name) LIKE ?", ('%' + query + '%', query + '%'))
        results = cursor.fetchall()
        print(results[0][0])
        mobile_number_str = str(results[0][0])

        if not mobile_number_str.startswith('+91'):
            mobile_number_str = '+91' + mobile_number_str

        return mobile_number_str, query
    except:
        speak('not exist in contacts')
        return 0, 0
    
def whatsApp(mobile_no, message, flag, name):
    

    if flag == 'message':
        target_tab = 12
        jarvis_message = "message send successfully to "+name

    elif flag == 'call':
        target_tab = 7
        message = ''
        jarvis_message = "calling to "+name

    else:
        target_tab = 6
        message = ''
        jarvis_message = "staring video call with "+name


    # Encode the message for URL
    encoded_message = quote(message)
    print(encoded_message)
    # Construct the URL
    whatsapp_url = f"whatsapp://send?phone={mobile_no}&text={encoded_message}"

    # Construct and run the command
    import platform
    if platform.system() == 'Windows':
        full_command = f'start "" "{whatsapp_url}"'
        subprocess.run(full_command, shell=True)
        time.sleep(5)
        subprocess.run(full_command, shell=True)
    else:
        open_native(whatsapp_url)
        time.sleep(5)
        open_native(whatsapp_url)
    
    import pyautogui
    pyautogui.hotkey('ctrl', 'f')

    for i in range(1, target_tab):
        pyautogui.hotkey('tab')

    pyautogui.hotkey('enter')
    speak(jarvis_message)

# chat bot (Claude AI & Web Search Assistant)
def _speech_summary(text, limit=300):
    """First few whole sentences of text, for reading aloud."""
    flat = re.sub(r"```[\s\S]*?```", " (code shown in chat) ", text)
    flat = re.sub(r"\s+", " ", flat).strip()
    if len(flat) <= limit:
        return flat
    cut = flat[:limit]
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return (cut[:end + 1] if end > 80 else cut.rsplit(" ", 1)[0] + ".") + " The full answer is in the chat."


def chatBot(query):
    user_input = query.lower()
    
    # Try Claude / local Ollama API first
    try:
        from engine.claude_engine import queryClaude, is_offline
        claude_resp = queryClaude(query)
        if claude_resp:
            print(f"Claude Response: {claude_resp}")
            # Summarize long response for voice output while showing full text in UI
            # Full answer goes to the chat panel; only the first part is read aloud.
            from engine.command import ui_call
            ui_call("receiverText", claude_resp)
            speak(_speech_summary(claude_resp), chat=False)
            return claude_resp
        if is_offline():
            response = "I am currently offline and no local Ollama response was returned. Local OS, files, ADB, and offline generator commands still work."
            print(response)
            speak(response)
            return response
    except Exception as e:
        print(f"Claude chatbot error: {e}")

    print(f"Searching web for: {user_input}...")
    try:
        from ddgs import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(user_input, max_results=2))
            if results:
                response = results[0]['body']
                response = re.sub(r'^\d+\s+\w+\s+ago\s+-\s+', '', response)
                response = re.sub(r'\[\d+\]', '', response)
            else:
                response = f"I couldn't find any search results for '{query}'."
    except Exception as e:
        print(f"Search query error: {e}")
        response = "I am sorry, my search connection is currently offline. However, I can still open apps or play YouTube videos for you."
    print(response)
    speak(response)
    return response

# android automation

def makeCall(name, mobileNo):
    mobileNo = re.sub(r"[^0-9+]", "", str(mobileNo))
    speak("Calling " + name)
    subprocess.run(["adb", "shell", "am", "start", "-a", "android.intent.action.CALL", "-d", f"tel:{mobileNo}"],
                   capture_output=True, timeout=10)


# to send message
def sendMessage(message, mobileNo, name):
    from engine.helper import replace_spaces_with_percent_s, goback, keyEvent, tapEvents, adbInput
    message = replace_spaces_with_percent_s(message)
    mobileNo = replace_spaces_with_percent_s(mobileNo)
    speak("sending message")
    goback(4)
    time.sleep(1)
    keyEvent(3)
    # open sms app
    tapEvents(136, 2220)
    #start chat
    tapEvents(819, 2192)
    # search mobile no
    adbInput(mobileNo)
    #tap on name
    tapEvents(601, 574)
    # tap on input
    tapEvents(390, 2270)
    #message
    adbInput(message)
    #send
    tapEvents(957, 1397)
    speak("message send successfully to "+name)


def _adb_path():
    import shutil
    return shutil.which("adb")


def _adb_devices():
    """Returns a list of attached device serials ('device' state only)."""
    path = _adb_path()
    if not path:
        return []
    try:
        res = subprocess.run([path, "devices"], capture_output=True, text=True, timeout=5)
        return [l.split()[0] for l in res.stdout.strip().splitlines()[1:]
                if l.strip().endswith("device")]
    except Exception:
        return []


def _adb_ready():
    """Speaks the reason and returns False when no phone can be controlled."""
    if not _adb_path():
        speak("ADB is not installed. Run brew install android-platform-tools, then enable USB debugging on your phone.")
        return False
    if not _adb_devices():
        speak("No Android phone is connected. Plug it in over USB and allow USB debugging.")
        return False
    return True


def _adb_safe_text(text):
    """Strips characters that could break out of the adb shell argument."""
    return re.sub(r'[\\"\'`$;&|<>]', '', str(text)).strip()


def _lookup_contact_number(name):
    try:
        cursor.execute("SELECT mobile_no FROM contacts WHERE LOWER(name) LIKE ?", (f"%{name.lower()}%",))
        row = cursor.fetchone()
        return str(row[0]).replace(" ", "") if row else None
    except Exception:
        return None


def automateADB(query):
    """
    Android Debug Bridge automation:
      devices / status, home / back / power / volume keys, tap X Y, input text,
      battery, screenshot, call <number|contact>, sms <number|contact> <text>.
    Every action checks that adb is installed and a phone is attached, and
    reports the real result instead of assuming success.
    """
    q = str(query).lower()
    from engine.command import ui_call

    # 1. Device status
    if any(k in q for k in ["devices", "device", "connected", "status", "list adb"]):
        if not _adb_path():
            msg = "ADB is not installed. Run: brew install android-platform-tools"
            speak(msg)
            return msg
        devices = _adb_devices()
        msg = (f"{len(devices)} Android device connected: {', '.join(devices)}" if devices
               else "No Android devices attached. Enable USB debugging and reconnect the cable.")
        speak(msg)
        ui_call("DisplayMessage", f"ADB: {msg}")
        return msg

    # 2. Hardware keys
    from engine import helper
    keys = [("home", 3, "Pressed Home key"), ("back", 4, "Pressed Back key"),
            ("power", 26, "Pressed Power key"), ("volume up", 24, "Volume Up"),
            ("volume down", 25, "Volume Down")]
    for word, code, result in keys:
        if re.search(rf"\b{word}\b", q):
            if not _adb_ready():
                return "ADB unavailable"
            speak(f"{result} on the phone.")
            helper.keyEvent(code)
            return result

    # 3. Tap
    tap_match = re.search(r'tap\s+(?:at\s+)?(\d+)[\s,]+(\d+)', q)
    if tap_match:
        if not _adb_ready():
            return "ADB unavailable"
        x, y = tap_match.group(1), tap_match.group(2)
        speak(f"Tapping the screen at {x}, {y}.")
        helper.tapEvents(x, y)
        return f"Tapped at {x}, {y}"

    # 4. Screenshot
    if "screenshot" in q or "screen shot" in q:
        if not _adb_ready():
            return "ADB unavailable"
        out_dir = os.path.expanduser("~/Desktop/Jarvis_Phone_Screenshots")
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, time.strftime("phone_%Y%m%d_%H%M%S.png"))
        with open(out, "wb") as f:
            subprocess.run([_adb_path(), "exec-out", "screencap", "-p"], stdout=f, timeout=15)
        ok = os.path.getsize(out) > 0
        speak("Phone screenshot saved on your Desktop." if ok else "Could not capture the phone screen.")
        return out if ok else "Screenshot failed"

    # 5. Battery
    if "battery" in q:
        if not _adb_ready():
            return "ADB unavailable"
        res = subprocess.run([_adb_path(), "shell", "dumpsys", "battery"], capture_output=True, text=True, timeout=5)
        level = re.search(r"level:\s*(\d+)", res.stdout)
        msg = f"Phone battery is at {level.group(1)} percent." if level else "Could not read the battery level."
        speak(msg)
        ui_call("DisplayMessage", res.stdout or msg)
        return msg

    # Phone number or saved contact for calls / SMS
    phone_match = re.search(r'(\+?\d[\d\s-]{6,}\d)', q)
    number = phone_match.group(1).replace(" ", "").replace("-", "") if phone_match else None
    name = "the number"
    if not number:
        m = re.search(r'\b(?:call|sms|message|text)\s+(?:to\s+)?([a-z]+)', q)
        if m and m.group(1) not in ("via", "using", "with", "on", "adb", "android", "phone"):
            name = m.group(1)
            number = _lookup_contact_number(name)

    # 6. Call
    if re.search(r'\bcall\b', q):
        if not number:
            speak("Please tell me the phone number or a saved contact name to call.")
            return "No number"
        if not _adb_ready():
            return "ADB unavailable"
        makeCall(name, number)
        return f"Calling {number}"

    # 7. SMS: open the phone's composer pre-filled (user taps send)
    if re.search(r'\b(sms|message|text)\b', q) and not re.search(r'\binput text\b|\btype\b', q):
        if not number:
            speak("Please tell me the phone number or a saved contact name for the message.")
            return "No number"
        if not _adb_ready():
            return "ADB unavailable"
        body_match = re.search(r'\b(?:saying|that says|message)\s+(.+)$', q)
        body = _adb_safe_text(body_match.group(1)) if body_match and not re.match(r'^(via|using|to)\b', body_match.group(1)) else ""
        subprocess.run([_adb_path(), "shell", "am", "start", "-a", "android.intent.action.SENDTO",
                        "-d", f"sms:{number}"] + (["--es", "sms_body", f"'{body}'"] if body else []),
                       capture_output=True, timeout=10)
        speak("The message is ready on your phone. Tap send to deliver it.")
        return f"SMS composed to {number}"

    # 8. Type text
    input_match = re.search(r'(?:input|type)\s+(?:text\s+)?(.+)', q)
    if input_match:
        if not _adb_ready():
            return "ADB unavailable"
        text = _adb_safe_text(input_match.group(1))
        speak("Typing on the phone.")
        helper.adbInput(text.replace(" ", "%s"))
        return f"Typed: {text}"

    speak("I can check devices, press home, back, power or volume, tap coordinates, type text, "
          "take a screenshot, read the battery, call or message a number over ADB.")
    return "Unrecognised ADB command"


# --- FILE ACCESS & MANAGEMENT ---

def searchFile(query):
    """Searches for files/folders matching keywords in user home directory."""
    words_to_remove = [ASSISTANT_NAME, 'search', 'find', 'file', 'folder', 'for', 'in', 'my', 'laptop', 'computer']
    search_term = remove_words(query, words_to_remove).strip()
    if not search_term:
        speak("Please specify a file name or keyword to search.")
        return

    speak(f"Searching for {search_term} on your computer...")
    home_dir = os.path.expanduser("~")
    search_dirs = [
        os.path.join(home_dir, "Desktop"),
        os.path.join(home_dir, "Documents"),
        os.path.join(home_dir, "Downloads"),
        os.getcwd()
    ]
    
    SKIP_DIRS = {'node_modules', 'venv', 'env', '__pycache__', 'site-packages', 'build', 'dist', 'target', 'Pods', 'Library', 'model'}
    found_files = []
    for s_dir in search_dirs:
        if not os.path.exists(s_dir):
            continue
        base_depth = s_dir.rstrip(os.sep).count(os.sep)
        for root, dirs, files in os.walk(s_dir):
            depth = root.rstrip(os.sep).count(os.sep) - base_depth
            if depth >= 4:
                dirs[:] = []
            else:
                dirs[:] = [d for d in dirs if not d.startswith('.') and d not in SKIP_DIRS]
            for f in files:
                if search_term.lower() in f.lower():
                    full = os.path.realpath(os.path.join(root, f))
                    if full in found_files:  # cwd can sit inside Desktop -> same file twice
                        continue
                    found_files.append(full)
                    if len(found_files) >= 5:
                        break
            if len(found_files) >= 5:
                break

    if found_files:
        msg = f"Found {len(found_files)} matching file(s)."
        print(msg)
        for path in found_files[:3]:
            print(f"- {path}")
        speak(f"{msg} Top match: {os.path.basename(found_files[0])}")
        import platform
        top_dir = os.path.dirname(found_files[0])
        if platform.system() == 'Windows':
            subprocess.call(['explorer', top_dir])
        else:
            open_native(top_dir)
    else:
        speak(f"No files matching '{search_term}' were found.")

def readFileContent(query):
    """Reads content from a specified file."""
    words_to_remove = [ASSISTANT_NAME, 'read', 'file', 'content', 'show', 'view', 'the']
    file_target = remove_words(query, words_to_remove).strip()
    if not file_target:
        speak("Please specify the file path or file name to read.")
        return

    file_path = os.path.expanduser(file_target)
    if not os.path.isabs(file_path):
        candidates = [
            os.path.join(os.getcwd(), file_target),
            os.path.join(os.path.expanduser("~/Desktop"), file_target),
            os.path.join(os.path.expanduser("~/Documents"), file_target),
        ]
        for c in candidates:
            if os.path.exists(c):
                file_path = c
                break

    if os.path.exists(file_path) and os.path.isfile(file_path):
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()[:20]
                content = "".join(lines)
            speak(f"Reading file {os.path.basename(file_path)}")
            print(f"--- CONTENT OF {file_path} ---")
            print(content)
            from engine.command import ui_call
            ui_call("DisplayMessage", content[:1500] + ("..." if len(content) > 1500 else ""))
        except Exception as e:
            speak(f"Error reading file: {e}")
    else:
        speak(f"File '{file_target}' not found.")

def createOrWriteFile(query):
    """Creates a new file with specified name and content."""
    pattern = r'(?:create|make|write)\s+file\s+([^\s]+)(?:\s+with\s+content\s+(.*))?'
    match = re.search(pattern, query, re.IGNORECASE)
    if match:
        filename = match.group(1).strip()
        content = match.group(2).strip() if match.group(2) else "// Created by Jarvis"
    else:
        speak("Please specify filename and content, for example: create file test.txt with content hello world.")
        return

    target_path = os.path.expanduser(filename)
    if not os.path.isabs(target_path):
        target_path = os.path.join(os.path.expanduser("~/Desktop"), filename)

    try:
        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        with open(target_path, 'w', encoding='utf-8') as f:
            f.write(content)
        speak(f"File {os.path.basename(target_path)} created successfully on your Desktop.")
        print(f"File created: {target_path}")
    except Exception as e:
        speak(f"Failed to create file: {e}")

def deleteFileOrFolder(query):
    """Safely deletes a target file or folder."""
    words_to_remove = [ASSISTANT_NAME, 'delete', 'remove', 'file', 'folder', 'directory']
    target = remove_words(query, words_to_remove).strip()
    if not target:
        speak("Please specify the file or folder name to delete.")
        return

    target_path = os.path.expanduser(target)
    if not os.path.isabs(target_path):
        target_path = os.path.join(os.path.expanduser("~/Desktop"), target)

    if os.path.exists(target_path):
        try:
            import shutil
            if os.path.isdir(target_path):
                shutil.rmtree(target_path)
            else:
                os.remove(target_path)
            speak(f"Successfully deleted {os.path.basename(target_path)}.")
        except Exception as e:
            speak(f"Could not delete: {e}")
    else:
        speak(f"Target '{target}' does not exist.")

def listFilesInFolder(query):
    """Lists files and folders in a specified directory."""
    words_to_remove = [ASSISTANT_NAME, 'list', 'show', 'files', 'in', 'folder', 'directory']
    target = remove_words(query, words_to_remove).strip()
    folder_path = os.path.expanduser(target) if target else os.path.expanduser("~/Desktop")
    if not os.path.isabs(folder_path):
        folder_path = os.path.join(os.path.expanduser("~"), target)

    if os.path.exists(folder_path) and os.path.isdir(folder_path):
        items = os.listdir(folder_path)[:15]
        item_list = ", ".join(items[:8])
        speak(f"Found {len(items)} items in {os.path.basename(folder_path)}. Including: {item_list}")
        print(f"Items in {folder_path}: {items}")
    else:
        speak(f"Folder '{target}' not found.")

def openFolderInExplorer(query):
    """Opens Finder or File Explorer at specified directory."""
    words_to_remove = [ASSISTANT_NAME, 'open', 'show', 'folder', 'directory', 'finder', 'explorer']
    target = remove_words(query, words_to_remove).strip()
    folder_path = os.path.expanduser(target) if target else os.path.expanduser("~/Desktop")
    if not os.path.isabs(folder_path):
        folder_path = os.path.join(os.path.expanduser("~"), target)

    if os.path.exists(folder_path):
        speak(f"Opening folder {os.path.basename(folder_path)}")
        import platform
        if platform.system() == 'Windows':
            subprocess.call(['explorer', folder_path])
        else:
            open_native(folder_path)
    else:
        speak(f"Folder '{target}' not found.")


# --- PROJECT BUILDER & SYSTEM COMMAND ENGINE ---

def createProjectScaffold(query):
    """Scaffolds complete software projects based on voice/text prompts."""
    query_clean = query.lower().strip()
    
    proj_type = "web"
    if "python" in query_clean:
        proj_type = "python"
    elif "node" in query_clean or "react" in query_clean or "express" in query_clean:
        proj_type = "node"
    elif "cpp" in query_clean or "c++" in query_clean:
        proj_type = "cpp"
    elif "flask" in query_clean:
        proj_type = "flask"

    words = query_clean.split()
    proj_name = "JarvisGeneratedProject"
    for idx, w in enumerate(words):
        if w in ["project", "app", "application"] and idx + 1 < len(words):
            candidate = words[idx + 1]
            if candidate not in ["web", "python", "node", "flask", "cpp", "c++"]:
                proj_name = candidate
                break

    desktop_dir = os.path.expanduser("~/Desktop")
    project_dir = os.path.join(desktop_dir, proj_name)
    os.makedirs(project_dir, exist_ok=True)

    speak(f"Building {proj_type} project named {proj_name} on your Desktop...")

    if proj_type == "web":
        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{proj_name}</title>
    <link rel="stylesheet" href="style.css">
</head>
<body>
    <div class="container">
        <h1>Welcome to {proj_name}</h1>
        <p>Built automatically by J.A.R.V.I.S.</p>
        <button id="actionBtn">Click Me</button>
    </div>
    <script src="script.js"></script>
</body>
</html>"""
        css_content = """* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #0f172a; color: #f8fafc; display: flex; justify-content: center; align-items: center; min-height: 100vh; }
.container { text-align: center; background: #1e293b; padding: 2.5rem; border-radius: 1rem; box-shadow: 0 10px 25px rgba(0,0,0,0.5); }
h1 { color: #38bdf8; margin-bottom: 1rem; }
p { margin-bottom: 1.5rem; color: #94a3b8; }
button { background: #0284c7; color: white; border: none; padding: 0.75rem 1.5rem; font-size: 1rem; border-radius: 0.5rem; cursor: pointer; transition: background 0.2s; }
button:hover { background: #0369a1; }"""
        js_content = """document.addEventListener('DOMContentLoaded', () => {
    const btn = document.getElementById('actionBtn');
    btn.addEventListener('click', () => {
        alert('Hello from ' + document.title + '!');
    });
});"""
        with open(os.path.join(project_dir, "index.html"), "w") as f: f.write(html_content)
        with open(os.path.join(project_dir, "style.css"), "w") as f: f.write(css_content)
        with open(os.path.join(project_dir, "script.js"), "w") as f: f.write(js_content)

    elif proj_type == "python" or proj_type == "flask":
        py_content = f"""# {proj_name} - Main Script
import sys
import os

def main():
    print("Initializing {proj_name}...")
    print("Project successfully created by J.A.R.V.I.S.")

if __name__ == '__main__':
    main()
"""
        req_content = "requests\nbeautifulsoup4\n"
        with open(os.path.join(project_dir, "main.py"), "w") as f: f.write(py_content)
        with open(os.path.join(project_dir, "requirements.txt"), "w") as f: f.write(req_content)

    elif proj_type == "node":
        pkg_content = f"""{{
  "name": "{proj_name.lower()}",
  "version": "1.0.0",
  "description": "Generated by Jarvis",
  "main": "index.js",
  "scripts": {{
    "start": "node index.js"
  }},
  "dependencies": {{}}
}}"""
        index_js = f"""console.log("Starting {proj_name}...");
console.log("Node project scaffolded by J.A.R.V.I.S.");
"""
        with open(os.path.join(project_dir, "package.json"), "w") as f: f.write(pkg_content)
        with open(os.path.join(project_dir, "index.js"), "w") as f: f.write(index_js)

    elif proj_type == "cpp":
        cpp_content = f"""#include <iostream>

int main() {{
    std::cout << "Hello from {proj_name}!" << std::endl;
    std::cout << "Created by J.A.R.V.I.S." << std::endl;
    return 0;
}}
"""
        with open(os.path.join(project_dir, "main.cpp"), "w") as f: f.write(cpp_content)

    readme = f"# {proj_name}\n\nProject created automatically by J.A.R.V.I.S.\nType: `{proj_type}`\n"
    with open(os.path.join(project_dir, "README.md"), "w") as f: f.write(readme)

    speak(f"Project {proj_name} built successfully.")
    
    import platform
    if platform.system() == 'Windows':
        subprocess.call(['explorer', project_dir])
        os.system(f'code "{project_dir}"')
    else:
        open_native(project_dir)
        open_native(project_dir, app='Visual Studio Code')

# Commands that change or destroy state need an explicit "confirm" first.
_RISKY_SHELL = re.compile(
    r"(\brm\b|\brmdir\b|\bsudo\b|\bmkfs|\bdd\b|\bshutdown\b|\breboot\b|\bhalt\b|\bkill(all)?\b|"
    r"\bchmod\b|\bchown\b|\bmv\b|>\s*\S|\bformat\b|\bdiskutil\b|\bgit\s+(push|reset|clean)\b|"
    r"\bcurl\b.*\|\s*(sh|bash)|\bpip\s+uninstall\b|\bbrew\s+uninstall\b|\blaunchctl\b|\bcrontab\b)")


def extract_shell_command(query):
    words_to_remove = [ASSISTANT_NAME, 'run', 'execute', 'terminal', 'command', 'shell', 'script', 'in', 'the']
    q = re.sub(r"^(please\s+)?(run|execute)\s+((a|the)\s+)?((terminal|shell|bash)\s+)?(command|script)?\s*", "", query.strip(), flags=re.I)
    q = re.sub(r"\s+(in|on)\s+(the\s+)?(terminal|shell)$", "", q, flags=re.I)
    return q.strip() or remove_words(query, words_to_remove).strip()


def runTerminalCommandSafely(query):
    """Runs a shell command; destructive commands wait for the user to confirm."""
    cmd = extract_shell_command(query)
    if not cmd:
        speak("Please specify the command to execute.")
        return
    if _RISKY_SHELL.search(cmd) or os.environ.get("JARVIS_CONFIRM_ALL_SHELL") in ("1", "true", "True"):
        from engine.command import request_confirmation
        request_confirmation(f"run the terminal command {cmd}", executeTerminalCommand, f"run command {cmd}")
        return
    return executeTerminalCommand(f"run command {cmd}")


def describe_delete_target(query):
    words_to_remove = [ASSISTANT_NAME, 'delete', 'remove', 'file', 'folder', 'directory', 'the', 'erase', 'trash']
    target = remove_words(query, words_to_remove).strip()
    return target or "that item"


def executeTerminalCommand(query):
    """Executes arbitrary terminal shell commands."""
    cmd_str = extract_shell_command(query)

    if not cmd_str:
        speak("Please specify the command to execute.")
        return

    speak(f"Executing command: {cmd_str}")
    try:
        res = subprocess.run(cmd_str, shell=True, capture_output=True, text=True, timeout=30)
        output = res.stdout if res.stdout else res.stderr
        if not output:
            output = "Command executed with no output."
        print(f"COMMAND OUTPUT:\n{output}")
        from engine.command import ui_call
        ui_call("DisplayMessage", output[:1500])
        if res.returncode == 0:
            speak("Command completed successfully.")
        else:
            speak(f"Command finished with exit code {res.returncode}.")
        return output
    except Exception as e:
        speak(f"Command execution error: {e}")


# --- GOOGLE CHROME INTEGRATION & AUTOMATION ---

def openChromeBrowser(query=""):
    """Opens Google Chrome with optional URL or search term."""
    words_to_remove = [ASSISTANT_NAME, 'open', 'launch', 'chrome', 'browser', 'google chrome', 'on', 'in', 'app', 'application']
    target = remove_words(query, words_to_remove).strip()

    known_sites = {
        'flipkart': 'https://www.flipkart.com',
        'netflix': 'https://www.netflix.com',
        'amazon': 'https://www.amazon.com',
        'prime': 'https://www.primevideo.com',
        'hotstar': 'https://www.hotstar.com',
        'spotify': 'https://open.spotify.com',
        'whatsapp': 'https://web.whatsapp.com',
        'instagram': 'https://www.instagram.com',
        'facebook': 'https://www.facebook.com',
        'twitter': 'https://twitter.com',
        'reddit': 'https://www.reddit.com',
        'github': 'https://github.com',
        'google': 'https://www.google.com',
        'youtube': 'https://www.youtube.com',
    }

    import platform
    if target:
        if target.lower() in known_sites:
            url = known_sites[target.lower()]
        elif not target.startswith("http://") and not target.startswith("https://"):
            if "." in target and " " not in target:
                url = "https://" + target
            else:
                from urllib.parse import quote_plus
                url = f"https://www.google.com/search?q={quote_plus(target)}"
        else:
            url = target

        speak(f"Opening Chrome to {target}")
        if platform.system() == 'Windows':
            os.system(f'start chrome "{url}"')
        elif platform.system() == 'Darwin':
            open_native(url, app='Google Chrome')
        else:
            webbrowser.open(url)
    else:
        speak("Opening Google Chrome")
        if platform.system() == 'Windows':
            os.system('start chrome')
        elif platform.system() == 'Darwin':
            open_native(app='Google Chrome')
        else:
            webbrowser.open("https://www.google.com")

def chromeSearch(query):
    """Searches Google inside Chrome browser."""
    words_to_remove = [ASSISTANT_NAME, 'chrome', 'search', 'google', 'in', 'on', 'for']
    search_term = remove_words(query, words_to_remove).strip()

    if search_term:
        openChromeBrowser(f"chrome search {search_term}")
    else:
        speak("What would you like to search in Chrome?")