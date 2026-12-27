# 🎬 ASCII Video Player

Turns any video into colour ASCII art. Before it plays, the characters start scattered off-screen, fly in from every direction, and assemble into the first frame.

Built by [Farhan Hasan (Void)](https://github.com/farhan12946).

<!-- Demo: drop a demo.mp4 or GIF here once recorded -->

## ✨ Features

There are two ways to use it:

**`play_ascii.py` — the pop-up player**
- Plays a video as colour ASCII art in a desktop window (Tkinter)
- Intro: characters start scattered off-screen, flicker as random symbols, fly in with staggered ease-out motion, and assemble into the first frame
- Plays with sound (via ffplay) and loops until you close the window
- Press **R** to restart with the intro, **Esc** to close
- Picks the most recently modified video in its own folder (ignores `output.mp4`), or takes a path: `python play_ascii.py myclip.mp4`
- Supports mp4, mov, mkv, avi, webm, m4v and gif
- Shrinks the window to fit smaller screens

**`ascii_video.py` — the MP4 exporter**
- Exports a colour ASCII MP4 with the same fly-in intro, played once
- Keeps the original audio, delayed to match the intro
- `play_ascii.py` imports it, so both files must stay in the same folder
- Player settings do not affect the exporter

## 📋 Requirements

- Python 3.8+
- Pillow 8.2+
- ffmpeg, ffprobe and ffplay on PATH (ffplay is only needed for player sound)
- A monospace font: Consolas, DejaVu Sans Mono or Menlo

## 🛠 Setup

**Windows**

1. Install Python and tick "Add to PATH" during setup.
2. Install ffmpeg:
   ```
   winget install Gyan.FFmpeg
   ```
3. Reopen your terminal, then install Pillow:
   ```
   python -m pip install pillow
   ```

**Ubuntu / Debian**

```
sudo apt install ffmpeg python3-tk python3-pil python3-pil.imagetk fonts-dejavu-core
```

## ▶️ Usage

Put a video file in the same folder as the scripts, then run:

```
python play_ascii.py
```

Or point it at a specific file:

```
python play_ascii.py myclip.mp4
```

To export an MP4 instead of playing it:

```
python ascii_video.py input.mp4 --out output.mp4
```

Exporter options:

| Option | Default | What it does |
| --- | --- | --- |
| `--text` | `FARHAN` | Word whose letters draw the picture |
| `--width` | `110` | Characters per row |
| `--intro` | `2.5` | Fly-in intro length in seconds |
| `--fps` | `24` | Frames per second |
| `--out` | `output.mp4` | Output file |

## ⚙️ Player settings

These live at the top of `play_ascii.py`. Edit them and rerun.

| Setting | Default | What it does |
| --- | --- | --- |
| `PLAY_SPEED` | `1.0` | Video and sound speed |
| `INTRO_SECONDS` | `2.5` | Assembly time. `0` skips the intro |
| `TEXT` | `"VOID"` | Letters used to draw the picture |
| `CHAR_SIZE` | `5` | Character size in pixels. Smaller is sharper (4 to 8) |
| `FRAME_WIDTH` | `880` | Window width in pixels |
| `FPS` | `24` | Frames per second |
| `SOUND` | `True` | Play sound with the video |

## 📁 Project structure

```
ascii-video-player/
├── play_ascii.py    # pop-up player (main entry point)
├── ascii_video.py   # ASCII engine + MP4 exporter
├── requirements.txt
├── README.md
└── LICENSE
```

## 🔍 How it works

1. ffmpeg decodes the video into frames.
2. Each frame is contrast-adjusted and shrunk to a character grid. Rows are halved because characters are about twice as tall as wide.
3. Brightness picks the character: lowercase letters for mid-tones, uppercase for bright areas, blank for dark areas.
4. Each character takes its colour from the video, brightened for a dark background.
5. Pillow draws the characters; ffmpeg encodes the export.

## 🩹 Troubleshooting

- **"ffmpeg was not found on PATH"** — reopen your terminal or editor so it picks up the new PATH.
- **"No module named PIL"** — install Pillow with the same Python that runs the script: `python -m pip install pillow`.
- **"Put a video file in ..."** — add a video to the script's folder, or pass a path: `python play_ascii.py myclip.mp4`.
- **Choppy playback** — raise `CHAR_SIZE` to make the grid smaller and faster to draw.

## 🧪 Testing status

Tested on Linux with a short generated clip. Windows and macOS are not yet verified. Player audio has not been checked by ear.

## 🙏 Credit

Inspired by an Instagram reel: https://www.instagram.com/reel/DhK-ZJly95o/

Built with help from Claude (AI).

## 📄 License

MIT — see [LICENSE](LICENSE).
