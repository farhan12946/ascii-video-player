import io
import random
import shutil
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path

from PIL import Image, ImageTk

import ascii_video as av

PLAY_SPEED = 1.0
INTRO_SECONDS = 2.5
TEXT = "VOID"
CHAR_SIZE = 5
FRAME_WIDTH = 880
FPS = 24
SOUND = True

WIDTH = FRAME_WIDTH // CHAR_SIZE
av.CELL_W, av.CELL_H = CHAR_SIZE, CHAR_SIZE * 2
av.FONT_SIZE = round(CHAR_SIZE * 1.75)

VIDEO_TYPES = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".gif"}


def find_video():
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        if not path.is_file():
            sys.exit(f"Video not found: {path}")
        return path
    folder = Path(__file__).resolve().parent
    videos = [p for p in folder.iterdir()
              if p.suffix.lower() in VIDEO_TYPES and p.name != "output.mp4"]
    if not videos:
        sys.exit(f"Put a video file in {folder}")
    return max(videos, key=lambda p: p.stat().st_mtime)


class Player:
    def __init__(self, root, video):
        self.root, self.video = root, video
        self.glyphs = av.Glyphs(av.load_font())
        self.ramp = av.build_ramp(TEXT, self.glyphs)
        self.flicker = sorted(set((TEXT.lower() + TEXT.upper()).replace(" ", ""))) + list(av.SYMBOLS)

        first = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:v:0",
             "-frames:v", "1", "-vf", "scale=trunc(iw*sar):ih",
             "-f", "image2pipe", "-c:v", "png", "-"],
            capture_output=True).stdout
        if not first:
            sys.exit(f"Could not read video: {video}")
        with Image.open(io.BytesIO(first)) as img:
            src_w, src_h = img.size
        self.cols = WIDTH
        self.rows = max(1, round(src_h / src_w * WIDTH * 0.5))
        self.size = (self.cols * av.CELL_W, self.rows * av.CELL_H)

        fit = min(1.0, root.winfo_screenwidth() * 0.9 / self.size[0],
                  root.winfo_screenheight() * 0.85 / self.size[1])
        self.view = (round(self.size[0] * fit), round(self.size[1] * fit))

        self.audio = SOUND and bool(shutil.which("ffplay")) and av.has_audio(video)
        self.label = tk.Label(root, bd=0, bg="#0a0a0c")
        self.label.pack()
        self.video_proc = self.audio_proc = self.job = None

    def start(self):
        self.stop()
        self.open_video()
        self.particles = av.make_particles(self.grid, self.size, INTRO_SECONDS) if INTRO_SECONDS > 0 else []
        self.began = time.perf_counter()
        self.playing_since = None
        self.tick()

    def open_video(self):
        self.video_proc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-i", str(self.video), "-map", "0:v:0",
             "-vf", f"fps={FPS},scale={self.cols}:{self.rows}",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            stdout=subprocess.PIPE)
        self.index = -1
        self.grid = None
        if not self.read_to(0):
            sys.exit("No frames in the video.")

    def read_to(self, target):
        count = self.cols * self.rows * 3
        data = None
        while self.index < target:
            chunk = self.video_proc.stdout.read(count)
            if len(chunk) < count:
                break
            data = chunk
            self.index += 1
        if data:
            img = Image.frombytes("RGB", (self.cols, self.rows), data)
            self.grid = av.color_grid(img, self.cols, self.rows, self.ramp)
        return self.index >= target

    def intro_frame(self, now):
        img = av.new_canvas(self.size)
        for ch, tx, ty, sx, sy, delay, travel, color in self.particles:
            t = min(max((now - delay) / travel, 0.0), 1.0)
            eased = 1 - (1 - t) ** 3
            pos = (round(sx + (tx - sx) * eased), round(sy + (ty - sy) * eased))
            shown = ch if t >= 1 else random.choice(self.flicker)
            img.paste(color, pos, self.glyphs.mask(shown))
        return img

    def show(self, img):
        if self.view != self.size:
            img = img.resize(self.view, Image.LANCZOS)
        self.photo = ImageTk.PhotoImage(img)
        self.label.configure(image=self.photo)

    def start_audio(self):
        if not self.audio:
            return
        speed, steps = PLAY_SPEED, []
        while speed > 2:
            steps.append("atempo=2.0")
            speed /= 2
        while speed < 0.5:
            steps.append("atempo=0.5")
            speed /= 0.5
        steps.append(f"atempo={speed}")
        self.audio_proc = subprocess.Popen(
            ["ffplay", "-v", "error", "-nodisp", "-autoexit", "-vn",
             "-af", ",".join(steps), str(self.video)])

    def tick(self):
        started = time.perf_counter()
        elapsed = started - self.began
        if elapsed < INTRO_SECONDS:
            self.show(self.intro_frame(elapsed))
        else:
            if self.playing_since is None:
                self.playing_since = started
                self.start_audio()
            target = int((started - self.playing_since) * PLAY_SPEED * FPS)
            more = self.read_to(target)
            self.show(av.draw_grid(self.grid, self.size, self.glyphs))
            if not more:
                self.stop_processes()
                self.open_video()
                self.playing_since = None
        spent = time.perf_counter() - started
        self.job = self.root.after(max(1, int((1 / FPS - spent) * 1000)), self.tick)

    def stop(self):
        if self.job:
            self.root.after_cancel(self.job)
            self.job = None
        self.stop_processes()

    def stop_processes(self):
        for proc in (self.video_proc, self.audio_proc):
            if proc:
                proc.kill()
                proc.wait()
        self.video_proc = self.audio_proc = None

    def close(self):
        self.stop()
        self.root.destroy()


def main():
    if PLAY_SPEED <= 0:
        sys.exit("PLAY_SPEED must be above 0.")
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} was not found on PATH.")
    video = find_video()
    root = tk.Tk()
    root.title(f"ASCII - {video.name}")
    root.resizable(False, False)
    player = Player(root, video)
    root.bind("<Escape>", lambda e: player.close())
    root.bind("r", lambda e: player.start())
    root.protocol("WM_DELETE_WINDOW", player.close)
    player.start()
    root.mainloop()


if __name__ == "__main__":
    main()
