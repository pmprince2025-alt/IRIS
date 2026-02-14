import subprocess
import time
import sys
import os

def run_overlay():
    print("Starting Iris Overlay Service...")
    while True:
        try:
            # Run the overlay service
            # Use pythonw if available to hide console, but for watchdog we might want console
            # The batch file runs pythonw overlay_watchdog.py, so this script itself is hidden?
            # If launch_overlay.bat runs "pythonw overlay_watchdog.py", then this script has no console.
            # Then we should run overlay_service.py with pythonw too? Or just python?
            # If we run with python, it might pop up a console.
            # We want to run it as a subprocess.
            
            process = subprocess.Popen([sys.executable, "overlay_service.py"])
            process.wait()
            
            print(f"Overlay Service exited with code {process.returncode}. Restarting in 2 seconds...")
            time.sleep(2)
        except KeyboardInterrupt:
            print("Watchdog stopped.")
            break
        except Exception as e:
            print(f"Watchdog error: {e}")
            time.sleep(5)

if __name__ == "__main__":
    current_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(current_dir)
    run_overlay()
