"""60s as six 10s clips. Each clip starts from the previous last frame."""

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
START = ROOT / "真脸首帧.jpg"
ANCHORS = [
    SHEETS / "凑企鹅/凑企鹅-高松灯-三渲二-背面.jpg",
    SHEETS / "凑企鹅/凑企鹅-高松灯-三渲二-侧面.jpg",
    SHEETS / "凑企鹅/凑企鹅-高松灯-三渲二-正面.jpg",
    SHEETS / "爱音/爱音-千早爱音-三渲二-背面.jpg",
    SHEETS / "爱音/爱音-千早爱音-三渲二-侧面.jpg",
    SHEETS / "爱音/爱音-千早爱音-三渲二-正面.jpg",
]
LOCK = """Image 1 is the shot to continue. Do not redraw the two characters.
Image 2 is 高松灯 back view. Image 3 is 高松灯 side view. Image 4 is 高松灯 front view. These three are the identity anchor for the left character.
Image 5 is 爱音 back view. Image 6 is 爱音 side view. Image 7 is 爱音 front view. These three are the identity anchor for the right character.
高松灯 stands on the left. 爱音 stands on the right. 爱音 is twice as tall as 高松灯. Their feet share the same ground. 高松灯's head reaches 爱音's waist. This height ratio never changes. Both full bodies stay in frame. No close-up. Each body and head stay one whole. The face stays the face already in image 1. 3d 二次元模型.
"""
NEG = "beak, orange on the face, flat drawing, second head, hood, extra face, 2d 手绘, close-up, crop, different face, different hairstyle, extra person, monster"
BEATS = [
    " ".join([
        "0 to 1: they stand still, facing the camera. 高松灯 has a small flat mouth and open eyes. 爱音 has a small calm smile.",
        "1 to 2: they keep standing. The height difference stays clear.",
        "2 to 3: 高松灯's body rocks once. Head and body move together. The flat mouth stays.",
        "3 to 4: the rock settles. Both faces stay as they are.",
        "4 to 5: both shift their weight forward. Heights stay the same.",
        "5 to 6: both lift one foot.",
        "6 to 7: the step moves forward onto the right-hand path.",
        "7 to 8: the step sets down. 爱音's small smile stays.",
        "8 to 9: their feet settle on the path.",
        "9 to 10: they hold. Same size as at 0 seconds.",
    ]),
    " ".join([
        "0 to 1: they take one small step. Trees come a little closer.",
        "1 to 2: they take a second small step.",
        "2 to 3: the light begins to dim slowly. No cut.",
        "3 to 4: 爱音's smile fades. Her mouth closes.",
        "4 to 5: 高松灯's brows tighten slightly. The mouth stays a small flat line. The eyes stay open.",
        "5 to 6: they take one more small step.",
        "6 to 7: a shadow starts to slide across the path ahead.",
        "7 to 8: the shadow leaves. Nothing remains on the path.",
        "8 to 9: they slow down. They do not run.",
        "9 to 10: both full bodies stay in frame. Faces stay the same.",
    ]),
    " ".join([
        "0 to 1: they stop, facing the camera.",
        "1 to 2: they look ahead. The path is empty.",
        "2 to 3: 爱音's eyes open a little wider. Her mouth stays closed.",
        "3 to 4: 高松灯 stays front-facing, flat mouth, open eyes.",
        "4 to 5: they hold still.",
        "5 to 6: low mist appears on the dirt around their feet.",
        "6 to 7: the mist stays below their knees.",
        "7 to 8: they lift one foot slowly.",
        "8 to 9: one slow step sets down.",
        "9 to 10: they remain the same size. No close-up.",
    ]),
    " ".join([
        "0 to 1: the path narrows between the trees.",
        "1 to 2: they take one careful step.",
        "2 to 3: they hold that step.",
        "3 to 4: a dry branch snaps on the left.",
        "4 to 5: 高松灯's body rocks once. The eyes blink once.",
        "5 to 6: the same face returns. The mouth is still a small flat line.",
        "6 to 7: 爱音 lifts one foot. Her mouth opens a little.",
        "7 to 8: her foot sets down and her mouth closes.",
        "8 to 9: they take one more careful step.",
        "9 to 10: the pace stays slow. Both full bodies stay in frame.",
    ]),
    " ".join([
        "0 to 1: leaves move in the wind.",
        "1 to 2: they take one slightly quicker small step.",
        "2 to 3: they slow again.",
        "3 to 4: 爱音's eyes relax. 高松灯's flat mouth stays.",
        "4 to 5: the trees begin to open a little.",
        "5 to 6: the light starts to return, gradually.",
        "6 to 7: the light is brighter. Faces stay visible.",
        "7 to 8: they take one small step into that light.",
        "8 to 9: the step sets down. Heights stay the same.",
        "9 to 10: their feet settle.",
    ]),
    " ".join([
        "0 to 1: they slow down.",
        "1 to 2: they take a last half step.",
        "2 to 3: their feet settle.",
        "3 to 4: they stop, facing the camera.",
        "4 to 5: 爱音's mouth returns to a small calm line.",
        "5 to 6: 高松灯's eyes stay open. The mouth stays flat.",
        "6 to 7: they hold still.",
        "7 to 8: they are the same size as at the start of the film.",
        "8 to 9: the darker path is behind them.",
        "9 to 10: they hold. No close-up. No new face.",
    ]),
]


def log(msg: str) -> None:
    print(msg, flush=True)


def data_url(path: Path) -> str:
    im = Image.open(path).convert("RGB")
    im.thumbnail((1024, 1024))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def prompt_for(beat: str) -> str:
    return f"Positive:\n{LOCK}{beat}\n\nNegative:\n{NEG}"


def post(prompt: str, frame: Path) -> dict:
    body = json.dumps(
        {
            "model": "muse-video",
            "prompt": prompt,
            "duration": 10,
            "size": "16:9",
            "image": [data_url(frame), *[data_url(p) for p in ANCHORS]],
        }
    ).encode()
    req = urllib.request.Request(
        API,
        data=body,
        headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode())


def poll(task_id: str) -> dict:
    deadline = time.time() + 700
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
    req = urllib.request.Request(task["result"]["url"], headers={"Authorization": "Bearer " + KEY})
    with urllib.request.urlopen(req, timeout=180) as r:
        raw = r.read()
    tmp = dest.with_suffix(".raw.mp4")
    tmp.write_bytes(raw)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(tmp)],
        capture_output=True, text=True, check=True,
    )
    dur = float(probe.stdout.strip() or "0")
    if dur > 10.4:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(tmp), "-t", "10", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(dest)],
            check=True, capture_output=True,
        )
        tmp.unlink()
    else:
        tmp.replace(dest)
    return dur


def last_frame(clip: Path, dest: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-sseof", "-0.08", "-i", str(clip), "-frames:v", "1", "-update", "1", str(dest)],
        check=True, capture_output=True,
    )


def concat(clips: list[Path]) -> Path:
    lst = ROOT / "list60.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in clips), encoding="utf-8")
    out = ROOT / "60s-拼接.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(out)],
        check=True, capture_output=True,
    )
    return out


def main() -> None:
    frame = START
    clips: list[Path] = []
    for i, beat in enumerate(BEATS):
        task = post(prompt_for(beat), frame)
        log(f"TASK {i} {task.get('id')} {task.get('status')}")
        done = poll(task["id"])
        if done.get("status") != "succeeded":
            log(f"FAIL {i} {json.dumps(done.get('error'), ensure_ascii=False)}")
            raise SystemExit(1)
        clip = ROOT / f"p{i:02d}.mp4"
        dur = save_clip(done, clip)
        clips.append(clip)
        nxt = ROOT / f"p{i:02d}.jpg"
        last_frame(clip, nxt)
        frame = nxt
        log(f"CLIP {i} {clip.name} from {dur:.2f}s")
    out = concat(clips)
    log(f"DONE {out} {out.stat().st_size}")


if __name__ == "__main__":
    main()
