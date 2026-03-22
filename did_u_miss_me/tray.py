"""System tray icon and menu for did-u-miss-me."""

import threading
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

from .capture import CaptureEngine
from .config import CAPTURE_DURATIONS, load_config, save_config
from .devices import list_devices


def _create_icon_image() -> Image.Image:
    """Generate a simple red circle tray icon."""
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Red recording dot
    margin = 8
    draw.ellipse(
        [margin, margin, size - margin, size - margin],
        fill=(220, 40, 40, 255),
    )
    # Inner glow
    inner = 18
    draw.ellipse(
        [inner, inner, size - inner, size - inner],
        fill=(255, 100, 100, 255),
    )
    return img


class TrayApp:
    def __init__(self):
        self.config = load_config()
        self.audio_engine = CaptureEngine(
            "audio",
            self.config["audio_input"],
            self.config["audio_format"],
        )
        self.video_engine = CaptureEngine(
            "video",
            self.config["video_input"],
            self.config["video_format"],
        )
        self._icon: pystray.Icon | None = None
        self._devices: dict[str, list[str]] = {"audio": [], "video": []}

    def run(self) -> None:
        from .config import ensure_dirs
        ensure_dirs()

        self.audio_engine.start()
        self.video_engine.start()

        self._icon = pystray.Icon(
            "did-u-miss-me",
            icon=_create_icon_image(),
            title="did-u-miss-me (capturing)",
            menu=self._build_menu(),
        )
        self._icon.run()

    def _build_menu(self) -> pystray.Menu:
        return pystray.Menu(
            pystray.MenuItem(
                "Capture Audio",
                pystray.Menu(
                    *[
                        pystray.MenuItem(
                            label,
                            self._make_capture_handler("audio", secs),
                        )
                        for label, secs in CAPTURE_DURATIONS.items()
                    ]
                ),
            ),
            pystray.MenuItem(
                "Capture Video",
                pystray.Menu(
                    *[
                        pystray.MenuItem(
                            label,
                            self._make_capture_handler("video", secs),
                        )
                        for label, secs in CAPTURE_DURATIONS.items()
                    ]
                ),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Audio Input",
                self._build_device_menu("audio"),
            ),
            pystray.MenuItem(
                "Video Input",
                self._build_device_menu("video"),
            ),
            pystray.MenuItem(
                "Refresh Devices",
                self._on_refresh_devices,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Status",
                self._on_status,
                enabled=False,
            ),
            pystray.MenuItem("Quit", self._on_quit),
        )

    def _build_device_menu(self, media_type: str) -> pystray.Menu:
        from .config import IS_WINDOWS, IS_MAC

        devices = list(self._devices.get(media_type, []))

        # Add screen capture option for video
        if media_type == "video":
            if IS_WINDOWS:
                devices.insert(0, "Desktop (Screen Capture)")
            elif IS_MAC:
                devices.insert(0, "Screen Capture")

        if not devices:
            return pystray.Menu(
                pystray.MenuItem("(click Refresh Devices)", None, enabled=False),
            )

        current = self.config.get(f"{media_type}_input", "")

        def make_handler(device_name: str):
            def handler(icon, item):
                self._select_device(media_type, device_name)
            return handler

        def is_checked(device_name: str):
            def check(item):
                return device_name in current
            return check

        items = []
        for dev in devices:
            items.append(
                pystray.MenuItem(
                    dev,
                    make_handler(dev),
                    checked=is_checked(dev),
                )
            )
        return pystray.Menu(*items)

    def _select_device(self, media_type: str, device_name: str) -> None:
        from .config import IS_WINDOWS, IS_MAC

        fmt = self.config.get(f"{media_type}_format", "dshow")

        # Handle screen capture special cases
        if device_name == "Desktop (Screen Capture)" and IS_WINDOWS:
            input_str = "desktop"
            fmt = "gdigrab"
        elif device_name == "Screen Capture" and IS_MAC:
            input_str = "1:"
            fmt = "avfoundation"
        elif fmt in ("dshow", "gdigrab") and IS_WINDOWS:
            # Selecting a dshow webcam for video
            input_str = f"{media_type}={device_name}"
            fmt = "dshow"
        elif fmt == "avfoundation":
            devices = self._devices.get(media_type, [])
            try:
                idx = devices.index(device_name)
            except ValueError:
                idx = 0
            input_str = f"{idx}:" if media_type == "video" else f":{idx}"
        else:
            input_str = device_name

        self.config[f"{media_type}_input"] = input_str
        self.config[f"{media_type}_format"] = fmt
        save_config(self.config)

        engine = self.audio_engine if media_type == "audio" else self.video_engine
        engine.update_device(input_str, fmt)

        if self._icon:
            self._icon.menu = self._build_menu()
            self._icon.update_menu()

    def _on_refresh_devices(self, icon, item) -> None:
        def refresh():
            self._devices = list_devices()
            icon.menu = self._build_menu()
            icon.update_menu()
            icon.notify("Devices refreshed", "did-u-miss-me")

        threading.Thread(target=refresh, daemon=True).start()

    def _make_capture_handler(self, media_type: str, duration: int):
        def handler(icon, item):
            def do_capture():
                engine = self.audio_engine if media_type == "audio" else self.video_engine
                icon.notify(f"Saving last {duration}s of {media_type}...", "did-u-miss-me")
                result = engine.save_clip(duration)
                if result:
                    icon.notify(f"Saved: {result.name}", "did-u-miss-me")
                else:
                    icon.notify(f"Failed to save {media_type} clip", "did-u-miss-me")

            threading.Thread(target=do_capture, daemon=True).start()

        return handler

    def _on_status(self, icon, item) -> None:
        pass

    def _on_quit(self, icon, item) -> None:
        self.audio_engine.stop()
        self.video_engine.stop()
        icon.stop()
