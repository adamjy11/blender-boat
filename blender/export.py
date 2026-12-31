"""Static Web asset. Operates in a separate, unsaved process."""

import bpy as b
import json
from pathlib import Path
from mathutils import Vector

base = Path(__file__).resolve().parents[1]
assert json.loads((base / "_qa/qa.json").read_text())["inspection"]["pass"]
s = b.context.scene
s.frame_set(85)
rig = b.data.objects["Rig_Trawler"]
rig.animation_data_clear()
rig.location = (0, 0, 1.25)
rig.rotation_euler = (0, 0, 0)
b.context.view_layer.update()
meshes = [o for o in b.data.collections["Vessel"].objects if o.type == "MESH"]
for o in meshes:
    matrix = o.matrix_world.copy()
    o.animation_data_clear()
    o.parent = None
    o.matrix_world = matrix
for o in list(s.objects):
    if o not in meshes:
        b.data.objects.remove(o, do_unlink=True)
s.cycles.device = "CPU"
s.cycles.samples = 1
s.render.bake.margin = 3
s.render.bake.margin_type = "EXTEND"
s.render.bake.use_clear = True
b.ops.object.select_all(action="DESELECT")
for o in meshes:
    b.context.view_layer.objects.active = o
    o.select_set(True)
    bake = o.name == "SM_Sheer"
    for i, m in enumerate(list(o.data.materials)):
        p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        if not p.inputs[0].is_linked:
            continue
        m = m.copy()
        o.data.materials[i] = m
        nt = m.node_tree
        p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        for link in list(p.inputs["Normal"].links):
            nt.links.remove(link)
        if not bake:
            for link in list(p.inputs[0].links):
                nt.links.remove(link)
    if bake:
        im = b.data.images.new("Hull_Albedo", width=2048, height=2048, alpha=False)
        im.generated_color = (0.09, 0.11, 0.13, 1)
        for i, m in enumerate(list(o.data.materials)):
            m = m.copy()
            o.data.materials[i] = m
            nt = m.node_tree
            node = nt.nodes.new("ShaderNodeTexImage")
            node.image = im
            nt.nodes.active = node
            p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            em = nt.nodes.new("ShaderNodeEmission")
            if p.inputs[0].is_linked:
                nt.links.new(p.inputs[0].links[0].from_socket, em.inputs[0])
            else:
                em.inputs[0].default_value = p.inputs[0].default_value
            nt.links.new(
                em.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs[0]
            )
        assert "FINISHED" in b.ops.object.bake(type="EMIT", margin=3)
        im.filepath_raw = str(base / "_qa/hull.png")
        im.file_format = "PNG"
        im.save()
        im.pack()
        for m in o.data.materials:
            nt = m.node_tree
            p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            nt.links.new(next(n for n in nt.nodes if n.type == "TEX_IMAGE").outputs[0], p.inputs[0])
            nt.links.new(
                p.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs[0]
            )
    o.select_set(False)
for o in meshes:
    o.select_set(True)
target = base / "public/models/NightShift.glb"
target.parent.mkdir(parents=True, exist_ok=True)
assert "FINISHED" in b.ops.export_scene.gltf(
    filepath=str(target),
    export_format="GLB",
    use_selection=True,
    export_apply=True,
    export_animations=False,
    export_yup=True,
)
b.ops.wm.read_factory_settings(use_empty=True)
b.ops.import_scene.gltf(filepath=str(target))
obs = [o for o in b.context.scene.objects if o.type == "MESH"]
pts = [o.matrix_world @ Vector(pt) for o in obs for pt in o.bound_box]
lo = tuple(min(p[i] for p in pts) for i in range(3))
hi = tuple(max(p[i] for p in pts) for i in range(3))
print("ROUND TRIP", len(obs), lo, hi, len(b.data.images), target.stat().st_size)
assert len(obs) == 8 and abs(lo[2]) < 0.001 and hi[0] - lo[0] > 19 and len(b.data.images) > 0
