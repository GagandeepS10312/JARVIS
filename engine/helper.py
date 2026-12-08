import os
import re
import time


def extract_yt_term(command):
    # Define a regular expression pattern to capture the song name
    pattern = r'play\s+(.*?)\s+on\s+youtube'
    # Use re.search to find the match in the command
    match = re.search(pattern, command, re.IGNORECASE)
    # If a match is found, return the extracted song name; otherwise, return None
    return match.group(1) if match else None


def remove_words(input_string, words_to_remove):
    # Split the input string into words
    words = input_string.split()

    # Remove unwanted words
    filtered_words = [word for word in words if word.lower() not in words_to_remove]

    # Join the remaining words back into a string
    result_string = ' '.join(filtered_words)

    return result_string

# key events like receive call, stop call, go back
def keyEvent(key_code):
    command =  f'adb shell input keyevent {key_code}'
    os.system(command)
    time.sleep(1)

# Tap event used to tap anywhere on screen
def tapEvents(x, y):
    command =  f'adb shell input tap {x} {y}'
    os.system(command)
    time.sleep(1)

# Input Event is used to insert text in mobile
def adbInput(message):
    command =  f'adb shell input text "{message}"'
    os.system(command)
    time.sleep(1)

# to go complete back
def goback(key_code):
    for i in range(6):
        keyEvent(key_code)

# To replace space in string with %s for complete message send
def replace_spaces_with_percent_s(input_string):
    return input_string.replace(' ', '%s')

# ---------------------------------------------------------------------------
#  Cross-platform "open": macOS `open`, Windows startfile, Linux xdg-open
# ---------------------------------------------------------------------------
_LINUX_APPS = {
    "calculator": ["gnome-calculator", "kcalc", "galculator", "xcalc"],
    "terminal": ["x-terminal-emulator", "gnome-terminal", "konsole", "xterm"],
    "visual studio code": ["code"], "google chrome": ["google-chrome", "chromium", "chromium-browser"],
    "safari": ["xdg-open"], "finder": ["xdg-open"],
}


def open_native(target=None, app=None):
    """Opens a file/folder/URL, optionally with a named app. Returns 0 on success (like subprocess.call)."""
    import os
    import platform
    import shutil
    import subprocess
    system = platform.system()
    try:
        if system == "Darwin":
            cmd = ["open"] + (["-a", app] if app else []) + ([target] if target else [])
            return subprocess.call(cmd)
        if system == "Windows":
            if app and not target:
                return os.system(f'start "" "{app}"')
            if app:
                return os.system(f'start "" "{app}" "{target}"')
            os.startfile(target)
            return 0
        # Linux / other Unix
        if app:
            names = _LINUX_APPS.get(app.lower(), [app.lower().replace(" ", "-"), app.lower().split()[0]])
            exe = next((shutil.which(n) for n in names if shutil.which(n)), None)
            if not exe:
                return 1
            subprocess.Popen([exe] + ([target] if target else []), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return 0
        if target and shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return 0
        return 1
    except Exception as e:
        print(f"open_native failed for {app or ''} {target or ''}: {e}")
        return 1
