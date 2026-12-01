"""60s adventure. The forest plate stays still. Figures are pasted onto it,
never onto a generated frame, so a collapsed penguin cannot be copied forward.
"""

from __future__ import annotations

import base64
import io
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
SHEETS = ROOT.parent
PLATE = ROOT / "空路.jpg"
START = ROOT / "首帧.jpg"
KEY_PATH = Path(
    r"C:/Users/xxx/Desktop/work/code/projects/network-device-management/muse2api/data/api_key"
)
API = "http://127.0.0.1:18610/v1/videos"
KEY = KEY_PATH.read_text(encoding="utf-8").strip()

W, H = 2048, 1152
# (height, x, feet_y) at clip 0 and clip 11. They move a short way up the same path.
MARKS = {
    "tomo": ((480, 400, 1060), (340, 520, 900)),
    "anon": ((900, 1080, 1060), (640, 960, 900)),
}

CHAR = (
    "Left figure keeps short ash-gray hair, straight-cut bangs, a small flat mouth, "
    "brown-red eyes, one pearl earring, a faceted cream front, black flippers "
    "and orange three-toed feet. "
    "Right figure is 爱音: long pink hair, blue eyes, a gray plaid pinafore, "
    "a white blouse and brown shoes, about twice as tall. "
    "Faces stay toward the camera. Outlines stay exactly as in the picture. "
)

BEATS = [
    "The left figure rocks once. One orange foot lifts and sets down. 爱音 lifts one shoe and sets it down. The forest stays still.",
    "They shift a short distance forward on the same path. Faces stay front. The forest stays still.",
    "They move past a root that is already on the path. The root stays put. Faces stay front.",
    "They shift a short distance further. The trees stay where they are.",
    "They shift a short distance further. Daylight stays as it is. Faces stay front.",
    "They shift a short distance further. The path stays put.",
    "They shift a short distance further and slow. Feet stay on the dirt.",
    "The left body rocks once more. Flippers stay flippers. The forest stays still.",
    "They shift a short distance further over the dirt. Orange feet and brown shoes stay the same.",
    "The path ahead rises a little. They shift a short distance onto that rise. The forest stays still.",
    "They shift a short distance further up the path. Light stays where it is.",
    "They stop. Faces stay toward the camera. The path behind them stays still.",
]


def log(msg: str) -> None:
    print(msg, flush=True)


def cutout(path: Path) -> Image.Image:
    im = Image.open(path).convert("RGB")
    w, h = im.size
    src = im.load()
    bg = src[0, 0]
    seen = bytearray(w * h)
    stack = [(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)]
    stack += [(0, y) for y in range(h)] + [(w - 1, y) for y in range(h)]

    def close(c: tuple[int, int, int]) -> bool:
        return max(abs(c[0] - bg[0]), abs(c[1] - bg[1]), abs(c[2] - bg[2])) < 22

    while stack:
        x, y = stack.pop()
        i = y * w + x
        if seen[i]:
            continue
        seen[i] = 1
        if not close(src[x, y]):
            continue
        seen[i] = 2
        if x:
            stack.append((x - 1, y))
        if x + 1 < w:
            stack.append((x + 1, y))
        if y:
            stack.append((x, y - 1))
        if y + 1 < h:
            stack.append((x, y + 1))
    rgba = im.convert("RGBA")
    px = rgba.load()
    for y in range(h):
        row = y * w
        for x in range(w):
            if seen[row + x] == 2:
                r, g, b, _ = px[x, y]
                px[x, y] = (r, g, b, 0)
    return rgba.crop(rgba.getbbox())


def sprites() -> dict[str, Image.Image]:
    sheets = {
        "tomo": SHEETS / "凑企鹅/凑企鹅-高松灯-三渲二-正面.jpg",
        "anon": SHEETS / "爱音/爱音-千早爱音-三渲二-正面.jpg",
    }
    return {name: cutout(path) for name, path in sheets.items()}


def mark(name: str, i: int) -> tuple[int, int, int]:
    a, b = MARKS[name]
    t = i / (len(BEATS) - 1)
    return tuple(round(a[k] + (b[k] - a[k]) * t) for k in range(3))


def restamp(dest: Path, parts: dict[str, Image.Image], i: int) -> None:
    base = Image.open(PLATE).convert("RGBA")
    if base.size != (W, H):
        base = base.resize((W, H), Image.Resampling.LANCZOS)
    for name in ("tomo", "anon"):
        height, x, ground = mark(name, i)
        raw = parts[name]
        sprite = raw.resize(
            (round(raw.size[0] * height / raw.size[1]), height),
            Image.Resampling.LANCZOS,
        )
        base.alpha_composite(sprite, (x, ground - sprite.size[1]))
    base.convert("RGB").save(dest, quality=95)


def data_url(path: Path) -> str:
    im = Image.open(path).convert("RGB")
    im.thumbnail((1280, 720))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=92)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def post_video(prompt: str, frame: Path) -> dict:
    body = json.dumps(
        {
            "model": "muse-video",
            "prompt": prompt,
            "duration": 5,
            "size": "16:9",
            "image": data_url(frame),
        }
    ).encode()
    req = urllib.request.Request(
        API,
        data=body,
        headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def poll(task_id: str) -> dict:
    deadline = time.time() + 560
    last = None
    while time.time() < deadline:
        time.sleep(10)
        req = urllib.request.Request(
            f"{API}/{task_id}", headers={"Authorization": "Bearer " + KEY}
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read().decode())
        mark = (d.get("status"), d.get("progress"))
        if mark != last:
            log(f"STATUS {task_id} {d.get('status')} {d.get('progress')}")
            last = mark
        if d.get("status") in ("succeeded", "failed", "cancelled"):
            return d
    raise TimeoutError(task_id)


def save_clip(task: dict, dest: Path) -> float:
    url = task["result"]["url"]
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + KEY})
    with urllib.request.urlopen(req, timeout=120) as r:
        raw = r.read()
    tmp = dest.with_suffix(".raw.mp4")
    tmp.write_bytes(raw)
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=nw=1:nk=1", str(tmp),
        ],
        capture_output=True, text=True, check=True,
    )
    dur = float(probe.stdout.strip() or "0")
    if dur > 5.4:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(tmp), "-t", "5",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(dest),
            ],
            check=True, capture_output=True,
        )
        tmp.unlink()
    else:
        tmp.replace(dest)
    return dur


def last_frame(clip: Path, dest: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-sseof", "-0.08", "-i", str(clip),
            "-frames:v", "1", "-update", "1", str(dest),
        ],
        check=True, capture_output=True,
    )


def concat(clips: list[Path]) -> Path:
    lst = ROOT / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in clips), encoding="utf-8")
    out = ROOT / "探险-60s.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(out),
        ],
        check=True, capture_output=True,
    )
    return out


def main() -> None:
    banned = ("企鹅", "penguin", "Penguin", "凑企鹅", "hood", "knee", "walk", "step")
    for beat in BEATS:
        hit = [w for w in banned if w in (CHAR + beat)]
        if hit:
            raise SystemExit(f"banned {hit}")
    parts = sprites()
    limit = 1 if len(sys.argv) > 1 and sys.argv[1] == "one" else len(BEATS)
    clips: list[Path] = []
    for i, beat in enumerate(BEATS[:limit]):
        frame = ROOT / f"a{i:02d}.jpg"
        restamp(frame, parts, i)
        log(f"STILL {i} {frame}")
        task = post_video(CHAR + beat, frame)
        log(f"TASK {i} {task.get('id')} {task.get('status')}")
        done = poll(task["id"])
        if done.get("status") != "succeeded":
            log(f"FAIL {i} {json.dumps(done.get('error'), ensure_ascii=False)}")
            raise SystemExit(1)
        clip = ROOT / f"c{i:02d}.mp4"
        dur = save_clip(done, clip)
        clips.append(clip)
        raw = ROOT / f"f{i:02d}-raw.jpg"
        last_frame(clip, raw)
        log(f"CLIP {i} {clip.name} from {dur:.2f}s")
    if limit == len(BEATS):
        out = concat(clips)
        log(f"DONE {out} {out.stat().st_size}")


if __name__ == "__main__":
    main()
