"""P2 simultaneous farm render_block.py (no confidentiality block, exact render() UTC interval)."""
import argparse
import hashlib
import json
import os
import socket
import struct
import sys
import time

import bpy

p = argparse.ArgumentParser()
p.add_argument("--project", required=True)
p.add_argument("--out", required=True)
for n in ("start", "end", "width", "height"):
    p.add_argument("--" + n, type=int, required=True)
p.add_argument("--samples", type=int, default=0)
p.add_argument("--camera", default="")
p.add_argument("--adopt", action="store_true")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def png_ok(path):
    try:
        with open(path, "rb") as f:
            head = f.read(24)
            f.seek(-12, 2)
            tail = f.read()
        return (
            head[:8] == b"\x89PNG\r\n\x1a\n"
            and tail[4:8] == b"IEND"
            and struct.unpack(">II", head[16:24]) == (a.width, a.height)
        )
    except OSError:
        return False


s = bpy.context.scene
r = s.render
r.resolution_x, r.resolution_y, r.resolution_percentage = a.width, a.height, 100
if hasattr(r.image_settings, "media_type"):
    r.image_settings.media_type = "IMAGE"
r.image_settings.file_format = "PNG"
r.use_file_extension = True
if a.samples:
    if r.engine == "CYCLES":
        s.cycles.samples = a.samples
    else:
        s.eevee.taa_render_samples = a.samples
if a.camera:
    for m in s.timeline_markers:
        m.camera = None
    s.camera = bpy.data.objects[a.camera]

fp = hashlib.sha256(
    json.dumps([sha(bpy.data.filepath), a.width, a.height, a.samples, a.camera, bpy.app.version_string]).encode()
).hexdigest()
os.makedirs(a.out, exist_ok=True)


def mark(png, meta, adopted, t0=None, t1=None):
    payload = {
        "fp": fp,
        "sha256": sha(png),
        "adopted": adopted,
        "hostname": socket.gethostname(),
        "threads": r.threads,
        "samples": s.cycles.samples if r.engine == "CYCLES" else a.samples,
        "blender_version": bpy.app.version_string,
        "render_started_utc": t0,
        "render_finished_utc": t1,
        "elapsed_s": round(t1 - t0, 3) if (t0 is not None and t1 is not None) else None,
    }
    with open(meta + ".tmp", "w") as f:
        json.dump(payload, f, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(meta + ".tmp", meta)


for n in range(a.start, a.end + 1):
    png = os.path.join(a.out, f"{n:06d}.png")
    meta = png[:-4] + ".json"
    if os.path.exists(meta):
        with open(meta) as f:
            m = json.load(f)
        if m["fp"] != fp:
            sys.exit(f"Huella distinta en frame {n}: usa otra version")
        if png_ok(png) and sha(png) == m["sha256"]:
            print("SKIP", n, flush=True)
            continue
    elif png_ok(png):
        if not a.adopt:
            sys.exit(f"PNG sin checkpoint en {n}: revisa y usa --adopt")
        mark(png, meta, True)
        print("ADOPT", n, flush=True)
        continue
    tmp = os.path.join(a.out, f".{n:06d}.{os.getpid()}.png")
    s.frame_set(n)
    r.filepath = tmp
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    t1 = time.time()
    if not png_ok(tmp):
        sys.exit(f"Frame {n} invalido")
    os.replace(tmp, png)
    mark(png, meta, False, t0=t0, t1=t1)
    print("DONE", n, f"elapsed_s={t1 - t0:.3f}", flush=True)
