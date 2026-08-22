import os
from pipes import quote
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
import pyautogui
from engine.command import speak
from engine.config import ASSISTANT_NAME
# Playing assiatnt sound function
import pywhatkit as kit
import pvporcupine

from engine.helper import extract_yt_term, remove_words
from hugchat import hugchat

con = sqlite3.connect("jarvis.db", check_same_thread=False)
cursor = con.cursor()

@eel.expose
def playAssistantSound():
    print("playAssistantSound started...")
    music_dir = os.path.join("www", "assests", "audio", "jarvis.mp3")
    import platform
    if platform.system() == "Darwin":
        subprocess.call(["afplay", music_dir])
    else:
        # Fallback for other OSes if needed
        pass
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
            subprocess.call(['open', os.path.expanduser('~')])
        return

    if app_name in ['terminal', 'command prompt', 'cmd']:
        if is_windows:
            os.system('start cmd')
        else:
            subprocess.call(['open', '-a', 'Terminal'])
        return

    if app_name in ['vscode', 'code', 'visual studio code']:
        if is_windows:
            os.system('code')
        else:
            subprocess.call(['open', '-a', 'Visual Studio Code'])
        return

    if app_name in ['calculator', 'calc']:
        if is_windows:
            os.system('calc')
        else:
            subprocess.call(['open', '-a', 'Calculator'])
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
                subprocess.call(['open', '-a', sys_path])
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
            res = subprocess.call(['open', '-a', app_name])
            if res != 0:
                webbrowser.open(f"https://www.{app_name}.com")
    except Exception:
        webbrowser.open(f"https://www.google.com/search?q={app_name}")

       

def PlayYoutube(query):
    search_term = extract_yt_term(query)
    speak("Playing "+search_term+" on YouTube")
    kit.playonyt(search_term)


def hotword():
    if pyaudio is None:
        print("PyAudio is not installed. Hotword detection is unavailable.")
        return
    porcupine=None
    paud=None
    audio_stream=None
    try:
       
        # pre trained keywords    
        porcupine=pvporcupine.create(keywords=["jarvis","alexa"]) 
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

                # pressing shorcut key win+j
                import pyautogui as autogui
                autogui.keyDown("win")
                autogui.press("j")
                time.sleep(2)
                autogui.keyUp("win")
                
    except:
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
        subprocess.run(['open', whatsapp_url])
        time.sleep(5)
        subprocess.run(['open', whatsapp_url])
    
    pyautogui.hotkey('ctrl', 'f')

    for i in range(1, target_tab):
        pyautogui.hotkey('tab')

    pyautogui.hotkey('enter')
    speak(jarvis_message)

# chat bot (Claude AI & Web Search Assistant)
def chatBot(query):
    user_input = query.lower()
    
    # Try Claude API first
    try:
        from engine.claude_engine import queryClaude
        claude_resp = queryClaude(query)
        if claude_resp:
            print(f"Claude Response: {claude_resp}")
            # Summarize long response for voice output while showing full text in UI
            short_speech = claude_resp[:250] + ("..." if len(claude_resp) > 250 else "")
            eel.DisplayMessage(claude_resp)
            speak(short_speech)
            return claude_resp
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
    mobileNo =mobileNo.replace(" ", "")
    speak("Calling "+name)
    command = 'adb shell am start -a android.intent.action.CALL -d tel:'+mobileNo
    os.system(command)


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
    
    found_files = []
    for s_dir in search_dirs:
        if not os.path.exists(s_dir):
            continue
        for root, dirs, files in os.walk(s_dir):
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            for f in files:
                if search_term.lower() in f.lower():
                    found_files.append(os.path.join(root, f))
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
            subprocess.call(['open', top_dir])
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
            eel.DisplayMessage(content[:200] + ("..." if len(content) > 200 else ""))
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
            subprocess.call(['open', folder_path])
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
        subprocess.call(['open', project_dir])
        subprocess.call(['open', '-a', 'Visual Studio Code', project_dir])

def executeTerminalCommand(query):
    """Executes arbitrary terminal shell commands."""
    words_to_remove = [ASSISTANT_NAME, 'run', 'execute', 'terminal', 'command', 'shell', 'script']
    cmd_str = remove_words(query, words_to_remove).strip()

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
        eel.DisplayMessage(output[:250])
        speak("Command completed successfully.")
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
            subprocess.call(['open', '-a', 'Google Chrome', url])
        else:
            webbrowser.open(url)
    else:
        speak("Opening Google Chrome")
        if platform.system() == 'Windows':
            os.system('start chrome')
        elif platform.system() == 'Darwin':
            subprocess.call(['open', '-a', 'Google Chrome'])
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