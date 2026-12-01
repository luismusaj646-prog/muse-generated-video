"""60s adventure: twelve 5s Muse clips, each started from the previous last frame.

Story, one continuous walk, no location jump:
  0-5   step onto the right-hand path
  5-10  walk a few steps under the trees
  10-15 step over a root
  15-20 pass a fallen log
  20-25 the trees open, they slow and stop
  25-30 a stream shows ahead, 爱音 lifts one hand
  30-35 walk to the water and stop
  35-40 the short character lowers a little toward a flat stone
  40-45 one step onto the stepping stones
  45-50 reach the far bank, an uphill path starts
  50-55 a few steps up the slope
  55-60 stop, both face the camera, forest behind them
"""

from __future__ import annotations

import base64
import io
import json
import subprocess
import time
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
SHEETS = ROOT.parent
KEY = Path(
    r"C:/Users/xxx/Desktop/work/code/projects/network-device-management/muse2api/data/api_key"
).read_text(encoding="utf-8").strip()
API = "http://127.0.0.1:18610/v1/videos"
START = SHEETS / "探险-首帧-写实.jpg"

LOCK = (
    "5 seconds, 16:9, fixed camera, no cut. Using the provided still as the identity anchor. "
    "Keep both faces exactly. The short ash-gray haired character stays on the left. "
    "爱音, the tall pink-haired girl, stays on the right and about twice as tall. "
    "Both keep facing the camera. Do not turn either head to profile. "
    "preserve identity exactly, no face morphing, no wardrobe change, no added hood, "
    "no identity swap, strict character continuity. "
)

BEATS = [
    "They take one small step onto the right-hand path. The short character stays half a step behind, arms sway a little. The stone by their feet is left behind.",
    "They walk two slow steps further along that same path. Trees are closer. The path stays under their feet.",
    "The path narrows. They step carefully over one tree root. Movement stays small.",
    "They pass a fallen log lying along the left side of the path and keep walking slowly.",
    "The trees open into a brighter clearing. They slow down and stop.",
    "A shallow stream glints ahead. 爱音 raises one hand a little toward it, still facing the camera. The short character stays beside her.",
    "They walk to the stream bank and stop at the water's edge.",
    "The short character bends the knees slightly toward one flat stone at the water, face still toward the camera. 爱音 stands beside them.",
    "They take one slow step onto the flat stones in the shallow water.",
    "They reach the far bank. A narrow uphill path begins. They take one step onto it.",
    "They walk two slow steps up the gentle slope. Light shows through the trees ahead.",
    "They stop and hold still, both facing the camera. The path they walked is behind them.",
]


def log(msg: str) -> None:
    print(msg, flush=True)


def data_url(path: Path) -> str:
    im = Image.open(path).convert("RGB")
    im.thumbnail((1280, 720))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=85)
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
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(tmp),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    dur = float(probe.stdout.strip() or "0")
    if dur > 5.4:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(tmp),
                "-t",
                "5",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-an",
                str(dest),
            ],
            check=True,
            capture_output=True,
        )
        tmp.unlink()
    else:
        tmp.replace(dest)
    return dur


def last_frame(clip: Path, dest: Path) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-sseof",
            "-0.08",
            "-i",
            str(clip),
            "-frames:v",
            "1",
            "-update",
            "1",
            str(dest),
        ],
        check=True,
        capture_output=True,
    )


def concat(clips: list[Path]) -> Path:
    lst = ROOT / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in clips), encoding="utf-8")
    out = ROOT / "探险-60s.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(lst),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(out),
        ],
        check=True,
        capture_output=True,
    )
    return out


def main() -> None:
    banned = ("企鹅", "penguin", "Penguin", "凑企鹅")
    for beat in BEATS:
        hit = [w for w in banned if w in (LOCK + beat)]
        if hit:
            raise SystemExit(f"banned {hit}")
    frame = START
    clips: list[Path] = []
    for i, beat in enumerate(BEATS):
        task = post_video(LOCK + beat, frame)
        log(f"TASK {i} {task.get('id')} {task.get('status')}")
        done = poll(task["id"])
        if done.get("status") != "succeeded":
            log(f"FAIL {i} {json.dumps(done.get('error'), ensure_ascii=False)}")
            raise SystemExit(1)
        clip = ROOT / f"c{i:02d}.mp4"
        dur = save_clip(done, clip)
        clips.append(clip)
        nxt = ROOT / f"f{i:02d}.jpg"
        last_frame(clip, nxt)
        frame = nxt
        log(f"CLIP {i} {clip.name} from {dur:.2f}s")
    out = concat(clips)
    log(f"DONE {out} {out.stat().st_size}")


if __name__ == "__main__":
    main()
