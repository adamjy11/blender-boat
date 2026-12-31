from pathlib import Path
import bpy as b
import bmesh
import sys
import json
import os

base = Path(__file__).resolve().parents[1]
out = base / "_qa"
out.mkdir(exist_ok=True)
sys.path.insert(
    0, os.environ.get("QA_SCRIPTS", str(Path.home() / ".agents/skills/blender-asset-qa/scripts"))
)
import qa_check  # noqa: E402
import review_shots  # noqa: E402

s = b.context.scene
rig = b.data.objects["Rig_Trawler"]
rig.animation_data_clear()
rig.location = (0, 0, 1.25)
rig.rotation_euler = (0, 0, 0)
s.frame_set(110)
b.context.view_layer.update()
meshes = [x for x in b.data.collections["Vessel"].objects if x.type == "MESH"]
names = [x.name for x in meshes]
report = qa_check.run(objects=names, profile="render", tol=0.005, eps=0.0005)
print(report["errors"][:20], report["warnings"][:25])
result = {}
dg = b.context.evaluated_depsgraph_get()
for o in meshes:
    me = o.evaluated_get(dg).data
    bm = bmesh.new()
    bm.from_mesh(me)
    result[o.name] = {
        "nonmanifold": sum(not e.is_manifold for e in bm.edges),
        "triangles": len(me.loop_triangles),
    }
    bm.free()
print(result)
(out / "qa.json").write_text(json.dumps(dict(inspection=report, geometry=result), indent=2))
if "shots" in sys.argv:
    s.render.use_compositing = False
    for m in ("random", "wire"):
        print(review_shots.run(objects=names, out=str(out / (m + ".png")), mode=m, res=416))
assert report["pass"] and not sum(i["nonmanifold"] for i in result.values())
