import os

# Use pystray's in-memory backend, so tests never show a real tray icon.
os.environ["PYSTRAY_BACKEND"] = "dummy"
