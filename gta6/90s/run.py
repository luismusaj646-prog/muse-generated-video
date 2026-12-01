"""1995, sixty seconds: young Ray signs the Glades land away. Six 10s clips."""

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
KEY = Path(
    r"C:/Users/xxx/Desktop/work/code/projects/network-device-management/muse2api/data/api_key"
).read_text(encoding="utf-8").strip()
BASE = "http://127.0.0.1:18610/v1"
OLD = ROOT.parent / "老警察-正面.jpg"

LOCK = (
    "The man is Ray Delgado in 1995, about 28 years old. Dark full hair, not bald. "
    "A thin dark mustache, not a gray beard. Sunburned olive skin. Smooth forehead, "
    "no scar, no cut through either eyebrow. A faded light-blue 1990s short-sleeve deputy shirt, a loose dark tie, "
    "an old leather belt, worn boots. No shoulder radio, no body camera, no tactical vest, "
    "no phone. He is one whole person. Do not change his face, age, hair, or clothes. "
    "Photoreal, cinematic, GTA 6 live-action look, 16:9. "
)
NEG = (
    "bald, gray beard, old man, eyebrow scar, scar on the face, cut on the brow, body camera, tactical vest, smartphone, anime, flat drawing, "
    "extra face, second person in the foreground, duplicate body, modern police car, medallion"
)
BEATS = [
    "0 to 3: he walks along a dirt track at the edge of a cypress swamp, dusk, one work light. "
    "3 to 7: he stops where painted plaster shows in the dirt, an eye and a pyramid. "
    "7 to 10: he looks down. He does not smile. Wide shot, full body, face readable.",
    "0 to 4: he kneels beside the painted eye. His hand hovers, then touches the plaster. "
    "4 to 8: the dark hair and the mustache stay clear. The forehead stays smooth, no scar. "
    "8 to 10: he stays kneeling. No new person.",
    "0 to 3: a man in plain work clothes stands back, only his arm and clipboard enter the frame. "
    "3 to 7: Ray takes the clipboard and signs one page. His face stays toward camera. "
    "7 to 10: he folds the page into his shirt pocket. The worker leaves the frame.",
    "0 to 4: wet gray concrete begins to pour across the painted eye. "
    "4 to 8: Ray stands and watches. He does not stop it. "
    "8 to 10: the eye is half covered. His face does not change.",
    "0 to 4: the mural is gone under smooth wet concrete. "
    "4 to 8: he looks at the gray surface, then at the pocket. "
    "8 to 10: he turns toward a dirt road. One 1990s sedan waits, lights off.",
    "0 to 4: he walks to the sedan. "
    "4 to 7: he opens the door, then looks back once at the concrete. "
    "7 to 10: he holds still, one hand on the door. Face and dark hair unchanged, no scar. No new face.",
]


def log(msg: str) -> None:
    print(msg, flush=True)


def data_url(path: Path, limit: int = 1280) -> str:
    im = Image.open(path).convert("RGB")
    im.thumbnail((limit, limit))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def post_json(url: str, payload: dict, timeout: int = 180) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + KEY})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def first_frame() -> Path:
    dest = ROOT / "首帧.jpg"
    if dest.exists() and dest.stat().st_size > 10000:
        log(f"SHEET reuse {dest}")
        return dest
    prompt = (
        "Same man as the reference, but thirty years younger, 1995, age 28. "
        "Remove the eyebrow scar completely. Smooth unbroken skin on the forehead and both eyebrows. "
        "Keep the eye shape and the sunburned olive skin. No cut, no line, no scab. "
        "Replace the bald head with dark full hair. Replace the gray beard with a thin dark mustache. "
        "Replace the sweaty modern shirt with a faded light-blue 1990s deputy short-sleeve shirt "
        "and a loose dark tie. Full body, wide 16:9. He stands at a cypress swamp construction site "
        "at dusk. At his feet, painted plaster in the dirt shows an eye and a pyramid, not yet covered. "
        "One work light. No body camera, no tactical vest, no phone. Photoreal, GTA 6 cinematic."
    )
    log("SHEET requesting")
    d = post_json(
        BASE + "/images/generations",
        {
            "prompt": prompt,
            "size": "1280x720",
            "response_format": "b64_json",
            "image": [data_url(OLD, 1024)],
        },
        timeout=240,
    )
    raw = base64.b64decode(d["data"][0]["b64_json"])
    dest.write_bytes(raw)
    log(f"SHEET {dest} {len(raw)} {Image.open(io.BytesIO(raw)).size}")
    return dest


def poll(task_id: str) -> dict:
    deadline = time.time() + 700
    last = None
    while time.time() < deadline:
        time.sleep(10)
        d = get_json(f"{BASE}/videos/{task_id}")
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
        ["ffmpeg", "-y", "-sseof", "-0.2", "-i", str(clip), "-frames:v", "1", str(dest)],
        check=True, capture_output=True,
    )


def main() -> None:
    frame = first_frame()
    clips: list[Path] = []
    for i, beat in enumerate(BEATS):
        dest = ROOT / f"c{i:02d}.mp4"
        if dest.exists() and dest.stat().st_size > 10000:
            log(f"CLIP reuse {dest.name}")
            clips.append(dest)
            nxt = ROOT / f"f{i+1:02d}.jpg"
            if not nxt.exists():
                last_frame(dest, nxt)
            frame = nxt
            continue
        prompt = f"Positive:\n{LOCK}{beat}\n\nNegative:\n{NEG}"
        log(f"CLIP post {i}")
        created = post_json(BASE + "/videos", {
            "model": "muse-video",
            "prompt": prompt,
            "duration": 10,
            "size": "16:9",
            "image": [data_url(frame)],
        })
        task = poll(created["id"])
        if task.get("status") != "succeeded":
            log(f"FAIL {i} {task.get('status')} {task.get('error')}")
            raise SystemExit(1)
        dur = save_clip(task, dest)
        log(f"CLIP {i} {dest.name} {dur:.1f}s")
        clips.append(dest)
        frame = ROOT / f"f{i+1:02d}.jpg"
        last_frame(dest, frame)
    lst = ROOT / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in clips), encoding="utf-8")
    out = ROOT / "90s.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)],
        check=True, capture_output=True,
    )
    log(f"DONE {out} {out.stat().st_size}")


if __name__ == "__main__":
    main()
