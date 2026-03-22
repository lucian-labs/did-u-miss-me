"""Enumerate available audio and video devices via FFmpeg."""

import re
import subprocess
from .config import IS_WINDOWS, IS_MAC


def list_devices() -> dict[str, list[str]]:
    """Return {'audio': [...], 'video': [...]} device names."""
    if IS_WINDOWS:
        return _list_dshow()
    elif IS_MAC:
        return _list_avfoundation()
    return {"audio": [], "video": []}


def _list_dshow() -> dict[str, list[str]]:
    """Parse dshow device listing on Windows."""
    try:
        result = subprocess.run(
            ["ffmpeg", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
            capture_output=True, text=True, timeout=10,
        )
        output = result.stderr
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return {"audio": [], "video": []}

    audio_devices = []
    video_devices = []

    for line in output.splitlines():
        if "Alternative name" in line:
            continue
        # Match lines like: [dshow @ ...] "Device Name" (audio)
        match = re.search(r'"(.+?)"\s+\((audio|video)\)', line)
        if match:
            name = match.group(1)
            dtype = match.group(2)
            if dtype == "audio":
                audio_devices.append(name)
            else:
                video_devices.append(name)

    return {"audio": audio_devices, "video": video_devices}


def _list_avfoundation() -> dict[str, list[str]]:
    """Parse avfoundation device listing on macOS."""
    try:
        result = subprocess.run(
            ["ffmpeg", "-f", "avfoundation", "-list_devices", "true", "-i", ""],
            capture_output=True, text=True, timeout=10,
        )
        output = result.stderr
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return {"audio": [], "video": []}

    audio_devices = []
    video_devices = []
    current_type = None

    for line in output.splitlines():
        if "AVFoundation video devices" in line:
            current_type = "video"
        elif "AVFoundation audio devices" in line:
            current_type = "audio"
        else:
            match = re.search(r'\[(\d+)\]\s+(.+)', line)
            if match and current_type:
                name = match.group(2).strip()
                if current_type == "audio":
                    audio_devices.append(name)
                else:
                    video_devices.append(name)

    return {"audio": audio_devices, "video": video_devices}
