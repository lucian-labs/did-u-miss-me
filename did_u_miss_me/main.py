"""Entry point for did-u-miss-me daemon."""

import shutil
import sys


def main():
    if not shutil.which("ffmpeg"):
        print("Error: ffmpeg not found on PATH. Install ffmpeg first.")
        sys.exit(1)

    print("[did-u-miss-me] Starting rolling capture daemon...")
    print("[did-u-miss-me] Right-click the tray icon for options.")

    from .tray import TrayApp
    app = TrayApp()
    app.run()


if __name__ == "__main__":
    main()
