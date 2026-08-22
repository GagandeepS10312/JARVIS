import os
import eel
import time

from engine.features import *
from engine.command import *
from engine.auth import recoganize

has_initialized = False

def start():
    eel.init("www")
    playAssistantSound()

    @eel.expose
    def init():
        global has_initialized
        if has_initialized:
            return
        
        import platform
        if platform.system() == 'Darwin':
            # On macOS, we run init on the main thread instead, so ignore JS background thread trigger
            return
            
        has_initialized = True

        import platform
        if platform.system() == 'Windows':
            subprocess.call([r'device.bat'])
        else:
            print("Skipping device.bat (Windows-only batch script) on macOS.")
        eel.hideLoader()
        speak("Ready for Face Authentication")
        print("Starting face authentication...")
        flag = recoganize.AuthenticateFace()
        print(f"Face authentication completed. flag={flag}")
        if flag == 1:
            print("Authentication successful! Loading main dashboard...")
            print("Calling eel.hideFaceAuth()...")
            eel.hideFaceAuth()
            speak("Face Authentication Successful")
            print("Calling eel.hideFaceAuthSuccess()...")
            eel.hideFaceAuthSuccess()
            speak("Hello, Welcome Sir, How can i Help You")
            print("Calling eel.hideStart()...")
            eel.hideStart()
            print("Calling playAssistantSound()...")
            playAssistantSound()
            print("Dashboard load completed.")

            # Trigger Safari email analysis on startup (macOS-only)
            import platform
            if platform.system() == 'Darwin':
                try:
                    from engine.email_engine import analyzeSafariMails
                    import threading
                    threading.Thread(target=lambda: analyzeSafariMails(on_startup=True)).start()
                except Exception as e:
                    print(f"Failed to start background email analysis: {e}")
        else:
            print("Authentication failed!")
            speak("Face Authentication Fail")

    def init_macos():
        global has_initialized
        if has_initialized:
            return
        has_initialized = True

        print("Skipping device.bat (Windows-only batch script) on macOS.")
        eel.hideLoader()
        speak("Ready for Face Authentication")
        print("Starting face authentication...")
        flag = recoganize.AuthenticateFace()
        print(f"Face authentication completed. flag={flag}")
        if flag == 1:
            print("Authentication successful! Loading main dashboard...")
            print("Calling eel.hideFaceAuth()...")
            eel.hideFaceAuth()
            speak("Face Authentication Successful")
            print("Calling eel.hideFaceAuthSuccess()...")
            eel.hideFaceAuthSuccess()
            speak("Hello, Welcome Sir, How can i Help You")
            print("Calling eel.hideStart()...")
            eel.hideStart()
            print("Calling playAssistantSound()...")
            playAssistantSound()
            print("Dashboard load completed.")

            # Trigger Safari email analysis on startup (macOS-only)
            import platform
            if platform.system() == 'Darwin':
                try:
                    from engine.email_engine import analyzeSafariMails
                    import threading
                    threading.Thread(target=lambda: analyzeSafariMails(on_startup=True)).start()
                except Exception as e:
                    print(f"Failed to start background email analysis: {e}")
        else:
            print("Authentication failed!")
            speak("Face Authentication Fail")

    import platform
    import webview

    if platform.system() == 'Windows':
        import threading
        print("Starting Eel server in background thread...")
        server_thread = threading.Thread(target=lambda: eel.start('index.html', mode=None, host='localhost', block=True))
        server_thread.daemon = True
        server_thread.start()

        time.sleep(1.0)
        print("Launching native Windows Desktop App Window via PyWebView...")
        window = webview.create_window('J.A.R.V.I.S. Desktop OS Assistant', 'http://localhost:8000/index.html', width=1280, height=800, resizable=True)
        webview.start()

    elif platform.system() == 'Darwin':
        import threading
        print("Starting Eel web server in a background thread...")
        server_thread = threading.Thread(target=lambda: eel.start('index.html', mode=None, host='localhost', block=True))
        server_thread.daemon = True
        server_thread.start()

        time.sleep(1.0)

        # Trigger macOS face auth scan in background thread
        auth_thread = threading.Thread(target=init_macos)
        auth_thread.daemon = True
        auth_thread.start()

        # Launch native macOS Desktop App Window using Cocoa WebKit via PyWebView
        print("Launching native macOS Desktop App Window via PyWebView...")
        window = webview.create_window('J.A.R.V.I.S. Desktop OS Assistant', 'http://localhost:8000/index.html', width=1280, height=800, resizable=True)
        webview.start()

    else:
        import threading
        server_thread = threading.Thread(target=lambda: eel.start('index.html', mode=None, host='localhost', block=True))
        server_thread.daemon = True
        server_thread.start()
        time.sleep(1.0)
        window = webview.create_window('J.A.R.V.I.S. Desktop OS Assistant', 'http://localhost:8000/index.html', width=1280, height=800, resizable=True)
        webview.start()
        eel.start('index.html', mode=None, host='localhost', block=True)