"""60s side-follow adventure. Positive and negative prompts stay separate."""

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
START = ROOT.parent / "探险-首帧-写实.jpg"
KEY_PATH = Path(
    r"C:/Users/xxx/Desktop/work/code/projects/network-device-management/muse2api/data/api_key"
)
API = "http://127.0.0.1:18610/v1/videos"
KEY = KEY_PATH.read_text(encoding="utf-8").strip()

POSITIVE = (
    "The left character's body and head are one whole. "
    "Do not modify them in any way. This is the identity anchor. "
)
NEGATIVE = (
    "beak, orange on the face, flat drawing, second head, hood, extra face, 2d 手绘"
)
BEATS = [
    "The camera moves back as they come forward onto the right-hand path.",
    "The camera keeps moving back. Trees come closer beside them.",
    "The camera dips as they pass a root already on the path, then rises again.",
    "The camera stays ahead. A fallen log passes behind them on the left.",
    "The camera eases wider as the trees open and the light gets brighter.",
    "The camera follows them toward a shallow stream.",
    "The camera holds in front of them at the water's edge. The water stays shallow.",
    "The camera rises as they come up onto the dry bank. The water stays behind them.",
    "The camera keeps moving back along the bank.",
    "The camera tilts up as the path begins to rise.",
    "The camera follows them up the slope. Light shows through the trees ahead.",
    "The camera stops. They hold still. The path they followed is behind them.",
]


def log(msg: str) -> None:
    print(msg, flush=True)


def prompt_for(beat: str) -> str:
    return f"Positive:\n{POSITIVE}{beat}\n\nNegative:\n{NEGATIVE}"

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
    frame = START
    clips: list[Path] = []
    for i, beat in enumerate(BEATS):
        task = post_video(prompt_for(beat), frame)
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
