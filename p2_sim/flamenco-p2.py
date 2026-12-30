"""P2 simultaneous farm recipe wrapper (public Swiss Dwellings v1.0.0 CC BY 4.0 derivative).

No POLICY or GITHUB_ACTIONS block. Threads are configurable per node via GRANJA_THREADS.
Originals in ~/archivo/render-farms-20261229/piso80-flamenco.MZvTwS/ are untouched.
"""
import os
import runpy
from pathlib import Path

import bpy

s = bpy.context.scene
s.cycles.device = "CPU"
s.cycles.use_denoising = True
s.render.threads_mode = "FIXED"
s.render.threads = max(1, int(os.environ.get("GRANJA_THREADS", "2")))

cut = [
    n
    for m in bpy.data.materials
    if m.use_nodes
    for n in m.node_tree.nodes
    if n.type == "MATH" and n.operation == "GREATER_THAN" and abs(n.inputs[1].default_value - 1.45) < 1e-4
]
if not cut:
    raise RuntimeError("Expected cut shader threshold missing")
cam = s.camera
start = tuple(cam.location)
scale = cam.data.ortho_scale
if cam.data.type != "ORTHO" or abs(scale - 32.17658615) > 1e-3:
    raise RuntimeError("Unexpected camera source")


def ease(x):
    x = max(0, min(1, x))
    return x * x * x * (x * (x * 6 - 15) + 10)


def apply_pose(i):
    if not 0 <= i < 120:
        raise ValueError(f"P2 frame out of range: {i}")
    h = 0.05 + (1.45 - 0.05) * ease(i / 71)
    t = ease((i - 72) / 47)
    for n in cut:
        n.inputs[1].default_value = h
    cam.location = (start[0] + (7.902 - start[0]) * t, start[1] + (6.661 - start[1]) * t, start[2])
    cam.data.ortho_scale = scale + (14 - scale) * t


def set_pose(scene, depsgraph=None):
    apply_pose(scene.frame_current)


bpy.app.handlers.frame_change_post.append(set_pose)
runpy.run_path(str(Path(__file__).with_name("render_block.py")), run_name="__main__")
