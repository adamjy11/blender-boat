"""Render missing frames, allowing interrupted jobs to resume."""

from pathlib import Path
import bpy as b

s = b.context.scene
# Keep each frame independent across long renders.
s.render.use_persistent_data = False
prefs = b.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "METAL"
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use = d.type == "METAL"
    s.cycles.device = "GPU" if any(d.use for d in prefs.devices) else "CPU"
except TypeError:
    s.cycles.device = "CPU"
print("Compute", s.cycles.device, flush=True)
folder = Path(b.path.abspath("//_qa/frames"))
folder.mkdir(exist_ok=True, parents=True)
for frame in range(1, 241):
    path = folder / f"{frame:04d}.png"
    if path.exists() and path.stat().st_size > 10000:
        continue
    s.frame_set(frame)
    s.render.filepath = str(folder / "next.png")
    b.ops.render.render(write_still=True)
    (folder / "next.png").replace(path)
    print("Complete", frame, flush=True)
