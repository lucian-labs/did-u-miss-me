"""Rolling buffer capture engine using FFmpeg segments."""

import os
import shutil
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

from .config import (
    IS_MAC, IS_WINDOWS,
    MAX_BUFFER_SECONDS, OUTPUT_DIR, SEGMENT_DIR, SEGMENT_DURATION,
)


class CaptureEngine:
    """Manages rolling FFmpeg capture for either audio or video."""

    def __init__(self, media_type: str, input_device: str, input_format: str):
        self.media_type = media_type  # "audio" or "video"
        self.input_device = input_device
        self.input_format = input_format
        self._process: subprocess.Popen | None = None
        self._running = False
        self._lock = threading.Lock()
        self._segment_dir = SEGMENT_DIR / media_type
        self._cleanup_thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            self._running = True

        self._segment_dir.mkdir(parents=True, exist_ok=True)
        self._clear_segments()

        thread = threading.Thread(target=self._run_ffmpeg, daemon=True)
        thread.start()

        self._cleanup_thread = threading.Thread(target=self._cleanup_loop, daemon=True)
        self._cleanup_thread.start()

    def stop(self) -> None:
        with self._lock:
            self._running = False
        if self._process:
            try:
                self._process.terminate()
                self._process.wait(timeout=5)
            except (subprocess.TimeoutExpired, OSError):
                try:
                    self._process.kill()
                except OSError:
                    pass
            self._process = None

    def update_device(self, input_device: str, input_format: str) -> None:
        was_running = self._running
        self.stop()
        self.input_device = input_device
        self.input_format = input_format
        if was_running:
            self.start()

    def save_clip(self, duration_seconds: int) -> Path | None:
        """Concatenate recent segments into a single output file."""
        segments = self._get_recent_segments(duration_seconds)
        if not segments:
            return None

        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        ext = "wav" if self.media_type == "audio" else "mp4"
        output_path = OUTPUT_DIR / f"{self.media_type}_{timestamp}.{ext}"
        OUTPUT_DIR.mkdir(exist_ok=True)

        # Write concat list
        concat_file = self._segment_dir / "concat.txt"
        with open(concat_file, "w") as f:
            for seg in segments:
                f.write(f"file '{seg}'\n")

        try:
            cmd = [
                "ffmpeg", "-y",
                "-f", "concat", "-safe", "0",
                "-i", str(concat_file),
                "-c", "copy",
                str(output_path),
            ]
            subprocess.run(cmd, capture_output=True, timeout=30)
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return None
        finally:
            concat_file.unlink(missing_ok=True)

        if output_path.exists() and output_path.stat().st_size > 0:
            return output_path
        return None

    def _build_ffmpeg_cmd(self) -> list[str]:
        segment_pattern = str(self._segment_dir / "seg_%06d")

        if self.media_type == "audio":
            segment_pattern += ".wav"
            cmd = [
                "ffmpeg", "-y",
                "-f", self.input_format,
                "-i", self.input_device,
                "-ac", "2",
                "-ar", "44100",
                "-f", "segment",
                "-segment_time", str(SEGMENT_DURATION),
                "-reset_timestamps", "1",
                "-strftime", "0",
                segment_pattern,
            ]
        else:
            segment_pattern += ".mp4"
            # gdigrab needs framerate before -i; dshow/avfoundation don't
            input_args = ["-f", self.input_format]
            if self.input_format == "gdigrab":
                input_args += ["-framerate", "15"]
            input_args += ["-i", self.input_device]

            cmd = [
                "ffmpeg", "-y",
                *input_args,
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-tune", "zerolatency",
                "-crf", "28",
                "-pix_fmt", "yuv420p",
                "-f", "segment",
                "-segment_time", str(SEGMENT_DURATION),
                "-reset_timestamps", "1",
                "-strftime", "0",
                segment_pattern,
            ]

        return cmd

    def _run_ffmpeg(self) -> None:
        while self._running:
            cmd = self._build_ffmpeg_cmd()
            try:
                self._process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    creationflags=subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0,
                )
                self._process.wait()
            except (FileNotFoundError, OSError) as e:
                print(f"[did-u-miss-me] FFmpeg error ({self.media_type}): {e}")
                time.sleep(5)

            if self._running:
                print(f"[did-u-miss-me] FFmpeg {self.media_type} exited, restarting...")
                time.sleep(1)

    def _cleanup_loop(self) -> None:
        """Remove old segments beyond the buffer window."""
        max_segments = MAX_BUFFER_SECONDS // SEGMENT_DURATION + 2
        while self._running:
            time.sleep(SEGMENT_DURATION)
            self._trim_segments(max_segments)

    def _trim_segments(self, max_count: int) -> None:
        segments = sorted(self._segment_dir.glob("seg_*"))
        excess = len(segments) - max_count
        if excess > 0:
            for seg in segments[:excess]:
                try:
                    seg.unlink()
                except OSError:
                    pass

    def _get_recent_segments(self, duration_seconds: int) -> list[Path]:
        """Get the most recent N seconds worth of segments."""
        segments = sorted(self._segment_dir.glob("seg_*"))
        count_needed = duration_seconds // SEGMENT_DURATION + 1
        return segments[-count_needed:] if segments else []

    def _clear_segments(self) -> None:
        for f in self._segment_dir.glob("seg_*"):
            try:
                f.unlink()
            except OSError:
                pass
