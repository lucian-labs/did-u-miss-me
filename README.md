# did-u-miss-me

A rolling audio/video capture daemon that continuously buffers your system's audio and video inputs, letting you retroactively save the last 30 seconds, 2 minutes, or 5 minutes on demand.

Never miss a moment — if you forgot to hit record, just grab what already happened.

## How it works

- Runs as a background daemon with a **system tray icon**
- Continuously captures audio and video from designated inputs using FFmpeg
- Maintains a rolling buffer (up to 5 minutes) of segmented recordings
- Right-click the tray icon to:
  - **Select audio input** device
  - **Select video input** device
  - **Capture Audio** — save the last 30s / 2min / 5min of audio
  - **Capture Video** — save the last 30s / 2min / 5min of video
- Saved clips land in `~/did-u-miss-me/` with timestamps

## Requirements

- Python 3.10+
- FFmpeg (must be on PATH)
- Windows or macOS

## Install

```bash
cd did-u-miss-me
pip install -e .
```

## Run

```bash
did-u-miss-me
```

Or run directly:

```bash
python -m did_u_miss_me
```

The tray icon appears — right-click it for all options.

## Configuration

On first run, defaults to system audio and video inputs. Change devices via the tray menu. Config is saved to `~/.did-u-miss-me.json`.

## Output

Captured clips are saved to `~/did-u-miss-me/` as:
- `audio_YYYY-MM-DD_HH-MM-SS.wav`
- `video_YYYY-MM-DD_HH-MM-SS.mp4`

## License

MIT
