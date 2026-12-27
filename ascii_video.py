import argparse
import math
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

CELL_W, CELL_H = 8, 16
FONT_SIZE = 14
BG = (10, 10, 12)
SYMBOLS = "#@$%&*+=<>/?"
DARK_CUTOFF = 50


def run(cmd):
    result = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if result.returncode != 0:
        sys.exit(f"{cmd[0]} failed:\n{result.stderr.strip()}")
    return result.stdout


def load_font():
    candidates = [
        "C:/Windows/Fonts/consola.ttf",
        "consola.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
        "DejaVuSansMono.ttf",
        "/System/Library/Fonts/Menlo.ttc",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, FONT_SIZE)
        except OSError:
            continue
    sys.exit("No monospace font found. Install Consolas or DejaVu Sans Mono.")


class Glyphs:

    def __init__(self, font):
        self.font = font
        self.cache = {}

    def mask(self, ch):
        if ch not in self.cache:
            img = Image.new("L", (CELL_W, CELL_H), 0)
            x = (CELL_W - self.font.getlength(ch)) / 2
            ImageDraw.Draw(img).text((x, 0), ch, font=self.font, fill=255)
            self.cache[ch] = img
        return self.cache[ch]

    def ink(self, ch):
        return sum(value * count for value, count in enumerate(self.mask(ch).histogram()))


def build_ramp(text, glyphs):
    letters = [c for c in text if not c.isspace()]
    if not letters:
        sys.exit("--text needs at least one visible character.")
    lower = sorted({c.lower() for c in letters}, key=glyphs.ink)
    upper = sorted({c.upper() for c in letters}, key=glyphs.ink)
    return lower + [c for c in upper if c not in lower]


def color_grid(img, cols, rows, ramp):
    img = ImageOps.autocontrast(img.convert("RGB"), cutoff=1, preserve_tone=True)
    data = img.resize((cols, rows), Image.LANCZOS).tobytes()
    span = 256 - DARK_CUTOFF
    cells = []
    for i in range(0, len(data), 3):
        red, green, blue = data[i], data[i + 1], data[i + 2]
        peak = max(red, green, blue)
        if peak < DARK_CUTOFF:
            cells.append((" ", BG))
            continue
        boost = (90 + peak * 0.647) / peak
        color = (int(red * boost), int(green * boost), int(blue * boost))
        cells.append((ramp[(peak - DARK_CUTOFF) * len(ramp) // span], color))
    return [cells[r * cols:(r + 1) * cols] for r in range(rows)]


def to_ascii(path, cols, rows, ramp):
    with Image.open(path) as img:
        return color_grid(img, cols, rows, ramp)


def new_canvas(size):
    return Image.new("RGB", size, BG)


def draw_grid(grid, size, glyphs):
    img = new_canvas(size)
    for r, row in enumerate(grid):
        for c, (ch, color) in enumerate(row):
            if ch != " ":
                img.paste(color, (c * CELL_W, r * CELL_H), glyphs.mask(ch))
    return img


def distance_to_exit(x, y, dx, dy, size):
    w, h = size
    limits = []
    if dx > 1e-9:
        limits.append((w - x) / dx)
    elif dx < -1e-9:
        limits.append((x + CELL_W) / -dx)
    if dy > 1e-9:
        limits.append((h - y) / dy)
    elif dy < -1e-9:
        limits.append((y + CELL_H) / -dy)
    return min(limits)


def make_particles(grid, size, duration):
    diagonal = math.hypot(*size)
    settle = min(0.3, duration * 0.15)
    last_arrival = duration - settle
    particles = []
    for r, row in enumerate(grid):
        for c, (ch, color) in enumerate(row):
            if ch == " ":
                continue
            tx, ty = c * CELL_W, r * CELL_H
            angle = random.uniform(0, 2 * math.pi)
            dx, dy = math.cos(angle), math.sin(angle)
            dist = distance_to_exit(tx, ty, dx, dy, size) + random.uniform(2, diagonal * 0.6)
            delay = random.uniform(0, last_arrival * 0.4)
            travel = random.uniform(0.6, 1.0) * (last_arrival - delay)
            particles.append((ch, tx, ty, tx + dx * dist, ty + dy * dist, delay, travel, color))
    return particles


def render_intro(grid, size, glyphs, text, count, fps, out_dir):
    particles = make_particles(grid, size, count / fps)
    flicker = sorted({c for c in text + text.lower() + text.upper() if not c.isspace()})
    flicker += list(SYMBOLS)
    for i in range(count):
        now = i / fps
        img = new_canvas(size)
        for ch, tx, ty, sx, sy, delay, travel, color in particles:
            t = min(max((now - delay) / travel, 0.0), 1.0)
            if t >= 1.0 or i == count - 1:
                x, y, shown = tx, ty, ch
            else:
                eased = 1 - (1 - t) ** 3
                x = round(sx + (tx - sx) * eased)
                y = round(sy + (ty - sy) * eased)
                if x <= -CELL_W or y <= -CELL_H or x >= size[0] or y >= size[1]:
                    continue
                shown = random.choice(flicker)
            img.paste(color, (x, y), glyphs.mask(shown))
        img.save(out_dir / f"{i:06d}.png", compress_level=1)


def has_audio(path):
    out = run(["ffprobe", "-v", "error", "-select_streams", "a:0",
               "-show_entries", "stream=index", "-of", "csv=p=0", str(path)])
    return bool(out.strip())


def encode(frames_dir, source, output, fps, intro_frames, total_frames, audio):
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-framerate", str(fps), "-i", str(frames_dir / "%06d.png")]
    if audio:
        delay_ms = round(intro_frames * 1000 / fps)
        chain = "aresample=async=1:first_pts=0"
        if delay_ms:
            chain += f",adelay=delays={delay_ms}:all=1"
        cmd += ["-i", str(source), "-map", "0:v:0", "-map", "1:a:0",
                "-af", chain, "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
            "-t", f"{total_frames / fps:.6f}", "-movflags", "+faststart", str(output)]
    run(cmd)


def parse_args():
    p = argparse.ArgumentParser(description="ASCII-art video with a fly-in intro.")
    p.add_argument("input", type=Path, help="source video")
    p.add_argument("--text", default="FARHAN", help="word whose letters draw the picture")
    p.add_argument("--width", type=int, default=110, help="characters per row")
    p.add_argument("--intro", type=float, default=2.5, help="intro length in seconds")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--out", type=Path, default=Path("output.mp4"))
    args = p.parse_args()
    if not args.input.is_file():
        p.error(f"input not found: {args.input}")
    if args.input.resolve() == args.out.resolve():
        p.error("--out must be different from the input file")
    if args.width < 2 or args.fps < 1 or args.intro < 0:
        p.error("need --width >= 2, --fps >= 1 and --intro >= 0")
    return args


def main():
    args = parse_args()
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} was not found on PATH.")

    glyphs = Glyphs(load_font())
    ramp = build_ramp(args.text, glyphs)

    with tempfile.TemporaryDirectory(prefix="ascii_video_") as tmp:
        src_dir, out_dir = Path(tmp, "src"), Path(tmp, "out")
        src_dir.mkdir()
        out_dir.mkdir()

        print("Extracting frames...", flush=True)
        run(["ffmpeg", "-v", "error", "-i", str(args.input), "-map", "0:v:0",
             "-vf", f"fps={args.fps},scale=trunc(iw*sar):ih",
             str(src_dir / "%06d.png")])
        sources = sorted(src_dir.glob("*.png"))
        if not sources:
            sys.exit("No video frames found in the input.")
        print(f"  {len(sources)} frames extracted")

        with Image.open(sources[0]) as first:
            src_w, src_h = first.size
        cols = args.width
        rows = max(1, round(src_h / src_w * cols * 0.5))
        size = (cols * CELL_W + (cols * CELL_W) % 2, rows * CELL_H + (rows * CELL_H) % 2)

        intro_frames = round(args.intro * args.fps)
        first_grid = to_ascii(sources[0], cols, rows, ramp)
        if intro_frames:
            print("Rendering intro...", flush=True)
            render_intro(first_grid, size, glyphs, args.text, intro_frames, args.fps, out_dir)
            print(f"  intro rendered ({intro_frames} frames)")

        print("Rendering video frames...", flush=True)
        for i, path in enumerate(sources):
            grid = to_ascii(path, cols, rows, ramp)
            draw_grid(grid, size, glyphs).save(
                out_dir / f"{intro_frames + i:06d}.png", compress_level=1)
            if (i + 1) % 100 == 0 or i + 1 == len(sources):
                print(f"  {i + 1}/{len(sources)}", flush=True)

        audio = has_audio(args.input)
        print("Encoding" + ("..." if audio else " (input has no audio)..."), flush=True)
        encode(out_dir, args.input, args.out, args.fps,
               intro_frames, intro_frames + len(sources), audio)

    print(f"Done: {args.out}  ({size[0]}x{size[1]})")


if __name__ == "__main__":
    main()
