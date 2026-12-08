import os
import sys

# Always run inside the project's virtual environment (.venv), however Jarvis was started,
# so every installed package (pypdf, msal, ...) is available.
_HERE = os.path.dirname(os.path.abspath(__file__))
_VENV_PY = os.path.join(_HERE, ".venv", "bin", "python")
if (os.path.exists(_VENV_PY) and os.path.realpath(sys.prefix) != os.path.realpath(os.path.join(_HERE, ".venv"))
        and not os.environ.get("JARVIS_NO_VENV_SWITCH")):
    print(f"Switching to project virtualenv: {_VENV_PY}")
    os.environ["JARVIS_NO_VENV_SWITCH"] = "1"
    os.execv(_VENV_PY, [_VENV_PY, os.path.abspath(__file__)] + sys.argv[1:])
os.chdir(_HERE)
print(f"Python: {sys.executable}")

import multiprocessing
import subprocess
from dotenv import load_dotenv

load_dotenv()

# To run Jarvis
def startJarvis():
        # Code for process 1
        print("Process 1 is running.")
        from main import start
        start()

# To run hotword
def listenHotword():
        # Code for process 2
        print("Process 2 is running.")
        from engine.features import hotword
        hotword()


# Start both processes
if __name__ == '__main__':
        p2 = None
        if os.environ.get("PICOVOICE_ACCESS_KEY", "").strip():
            p2 = multiprocessing.Process(target=listenHotword)
        else:
            print("Hotword listener disabled (PICOVOICE_ACCESS_KEY not configured).")

        import platform
        if platform.system() == 'Windows':
            p1 = multiprocessing.Process(target=startJarvis)
            p1.start()
            subprocess.call([r'device.bat'])
            if p2 is not None:
                p2.start()
            p1.join()
        else:
            print("On macOS, running Jarvis on the main thread to allow Camera/GUI access...")
            if p2 is not None:
                p2.start()
            startJarvis()

        if p2 is not None and p2.is_alive():
            p2.terminate()
            p2.join()

        print("system stop")
        
        