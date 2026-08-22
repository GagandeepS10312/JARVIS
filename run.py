import multiprocessing
import subprocess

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
        p2 = multiprocessing.Process(target=listenHotword)
        import platform
        if platform.system() == 'Windows':
            p1 = multiprocessing.Process(target=startJarvis)
            p1.start()
            subprocess.call([r'device.bat'])
            p2.start()
            p1.join()
        else:
            print("On macOS, running Jarvis on the main thread to allow Camera/GUI access...")
            p2.start()
            startJarvis()

        if p2.is_alive():
            p2.terminate()
            p2.join()

        print("system stop")
        
        