"""Configuration management for did-u-miss-me."""

import json
import platform
from pathlib import Path

CONFIG_PATH = Path.home() / ".did-u-miss-me.json"
OUTPUT_DIR = Path.home() / "did-u-miss-me"
SEGMENT_DIR = Path.home() / ".did-u-miss-me-buffer"

# Rolling buffer: 5 minutes max, in 10-second segments
SEGMENT_DURATION = 10  # seconds per segment
MAX_BUFFER_SECONDS = 300  # 5 minutes

CAPTURE_DURATIONS = {
    "30 seconds": 30,
    "2 minutes": 120,
    "5 minutes": 300,
}

IS_WINDOWS = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"


def default_config() -> dict:
    if IS_WINDOWS:
        audio_input = "audio=Analog (1+2) (RME Fireface UFX)"
        audio_format = "dshow"
        video_input = "desktop"
        video_format = "gdigrab"
    elif IS_MAC:
        audio_input = ":0"
        audio_format = "avfoundation"
        video_input = "1:"  # screen capture
        video_format = "avfoundation"
    else:
        audio_input = "default"
        audio_format = "pulse"
        video_input = "/dev/video0"
        video_format = "v4l2"

    return {
        "audio_input": audio_input,
        "audio_format": audio_format,
        "video_input": video_input,
        "video_format": video_format,
    }


def load_config() -> dict:
    cfg = default_config()
    if CONFIG_PATH.exists():
        try:
            stored = json.loads(CONFIG_PATH.read_text())
            cfg.update(stored)
        except (json.JSONDecodeError, OSError):
            pass
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2))


def ensure_dirs() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    SEGMENT_DIR.mkdir(exist_ok=True)
    (SEGMENT_DIR / "audio").mkdir(exist_ok=True)
    (SEGMENT_DIR / "video").mkdir(exist_ok=True)
