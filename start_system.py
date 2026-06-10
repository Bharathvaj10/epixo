import subprocess
import time
import signal

dashboard = subprocess.Popen([
    "python3",
    "/home/alpha5/Desktop/bt_detection/dashboard/app.py"
])

time.sleep(2)

detection = subprocess.Popen([
    "python3",
    "/home/alpha5/Desktop/bt_detection/detection.py"
])

print("System Started")
print("Press Ctrl+C to stop everything")

try:
    while True:
        time.sleep(1)

except KeyboardInterrupt:
    print("\nStopping System...")

    dashboard.terminate()
    detection.terminate()

    dashboard.wait()
    detection.wait()

    print("System Stopped")