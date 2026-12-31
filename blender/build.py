"""Night shift. Build from factory settings with Blender 5.2+."""

import bpy as b
import bmesh
import random
from math import atan2, ceil, cos, pi, radians, sin, sqrt, tau
from mathutils import Vector as V, Matrix as M
import numpy as np
from pathlib import Path

root = Path(__file__).resolve().parents[1]
out = root / "_qa"
out.mkdir(exist_ok=True)
random.seed(41)
b.ops.wm.read_factory_settings(use_empty=True)
s = b.context.scene
s.unit_settings.system = "METRIC"
s.frame_start = 1
s.frame_end = 240
s.render.fps = 24
s.render.engine = "CYCLES"
s.render.resolution_x = 1080
s.render.resolution_y = 1920
s.render.resolution_percentage = 100
s.render.image_settings.file_format = "PNG"
s.render.image_settings.compression = 15
s.render.filepath = "//_qa/frames/"
s.render.use_persistent_data = False
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Medium High Contrast"
c = s.cycles
c.samples = 10
c.max_bounces = 3
c.diffuse_bounces = 1
c.glossy_bounces = 2
c.volume_bounces = 0
c.use_denoising = True
c.use_adaptive_sampling = False
c.sample_clamp_indirect = 12


def gpu():
    p = b.context.preferences.addons["cycles"].preferences
    try:
        p.compute_device_type = "METAL"
        p.refresh_devices()
        for d in p.devices:
            d.use = d.type == "METAL"
        if any(d.use for d in p.devices):
            c.device = "GPU"
    except TypeError:
        pass


gpu()


def collection(name):
    o = b.data.collections.new(name)
    s.collection.children.link(o)
    return o


boat = collection("Vessel")
env = collection("Sound")
lights = collection("Practical lights")
birds = collection("Gulls")


def obj(name, data=None, col=boat, parent=None, pos=(0, 0, 0)):
    o = b.data.objects.new(name, data)
    col.objects.link(o)
    o.parent = parent
    o.location = pos
    return o


vessel = obj("Rig_Trawler")


def keys(o, attr, fn, step=3):
    for f in list(range(1, 241, step)) + [241]:
        setattr(o, attr, fn((f - 1) / 24))
        o.keyframe_insert(attr, frame=f)


def heave(t):
    return 0.16 * sin(t * 2.15 - 0.8) + 0.064 * cos(3.1 * t)


keys(vessel, "location", lambda t: (0.05 * sin(0.8 * t), 0.11 * cos(1.33 * t), heave(t)))
keys(
    vessel,
    "rotation_euler",
    lambda t: (0.031 * sin(1.86 * t), 0.020 * sin(2.18 * t + 0.9) - 0.01, 0.011 * cos(0.8 * t)),
)
cam = obj("CAM_Boat_Hero", b.data.cameras.new("Night glass"), env)
s.camera = cam
cam.data.lens = 50
cam.data.clip_end = 1500


def eye(t):
    return V((-13.2 + 0.38 * sin(t * 0.9), -65.8 + 0.55 * sin(t * 1.4), 2.37 + 0.24 * cos(t * 2.1)))


keys(cam, "location", eye)


def view(t):
    a = V(
        (-0.43 + 0.16 * sin(1.42 * t), 0, 2.96 + 0.43 * cos(2.13 * t - 0.9) + 0.17 * sin(3.65 * t))
    )
    return (
        (a - eye(t)).to_track_quat("-Z", "Y").to_matrix()
        @ M.Rotation(0.014 * sin(2 * t + 1), 3, "Z")
    ).to_euler()


keys(cam, "rotation_euler", view)


def node(nt, typ, **kw):
    a = nt.nodes.new("ShaderNode" + typ)
    for k, v in kw.items():
        setattr(a, k, v)
    return a


def plug(nt, n, k, val):
    if isinstance(val, b.types.NodeSocket):
        nt.links.new(val, n.inputs[k])
    else:
        n.inputs[k].default_value = val


def mathn(nt, op, x, y):
    a = node(nt, "Math", operation=op)
    plug(nt, a, 0, x)
    plug(nt, a, 1, y)
    return a.outputs[0]


def mix(nt, q, a, d):
    n = node(nt, "MixRGB")
    plug(nt, n, 0, q)
    plug(nt, n, 1, a)
    plug(nt, n, 2, d)
    return n.outputs[0]


def principled(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def mat(name, color, r=0.4, metal=0, e=0, grit=0):
    m = b.data.materials.new("M_" + name)
    m.diffuse_color = (*color, 1)
    m.roughness = r
    m.metallic = metal
    nt = m.node_tree
    p = principled(m)
    for k, v in [
        ("Base Color", (*color, 1)),
        ("Roughness", r),
        ("Metallic", metal),
        ("Emission Color", (*color, 1)),
        ("Emission Strength", e),
    ]:
        plug(nt, p, k, v)
    if grit:
        coord = node(nt, "TexCoord").outputs["Object"]
        noise = node(nt, "TexNoise")
        plug(nt, noise, 0, coord)
        plug(nt, noise, "Scale", grit)
        plug(nt, noise, "Detail", 6)
        a = node(nt, "ValToRGB")
        ramp = a.color_ramp
        for el, t, k in zip(ramp.elements, [0.3, 0.62], [0.71, 1.02]):
            el.position = t
            el.color = (*[v * k for v in color], 1)
        plug(nt, a, 0, noise.outputs[0])
        plug(nt, p, 0, a.outputs[0])
        bump = node(nt, "Bump")
        plug(nt, bump, "Height", noise.outputs[0])
        plug(nt, bump, "Strength", 0.38)
        plug(nt, bump, "Distance", 0.005)
        plug(nt, p, "Normal", bump.outputs[0])
    return m


white = mat("Salt_Ivory", (0.71, 0.705, 0.6), 0.43, grit=3)
dark = mat("Midnight_Paint", (0.062, 0.084, 0.097), 0.33, grit=6)
trim = mat("Gunmetal", (0.16, 0.19, 0.21), 0.32, 1)
steel = mat("Steel", (0.5, 0.53, 0.51), 0.33, 1)
deck = mat("Teak", (0.21, 0.115, 0.065), 0.66, grit=6)
glass = mat("Wheelhouse_Glass", (0.006, 0.022, 0.036), 0.115)
rubber = mat("Rubber", (0.016, 0.02, 0.024), 0.58)
orange = mat("Ochre", (0.84, 0.234, 0.034), 0.34, grit=5)
red = mat("Vermilion", (0.72, 0.036, 0.008), 0.4)
rope = mat("Hemp", (0.35, 0.252, 0.136), 0.78)
bulb = mat("Halogen", (1, 0.61, 0.27), 0.2, e=22)
cold = mat("Fluorescent", (0.73, 0.9, 1), 0.26, e=6)
nav = mat("Beacon", (1, 0.04, 0.006), 0.18, e=8)


# Each component uses closed solids. All measurements are in metres.
def start():
    global vs, fs, ms, mi, ss
    vs = []
    fs = []
    ms = []
    mi = []
    ss = []


start()


def solid(rows, m, smooth=False, ring=False):
    n = len(rows[0])
    row_count = len(rows)
    i = len(vs)
    if m not in ms:
        ms.append(m)

    def face(ids, sm=False):
        fs.append(tuple(i + j for j in ids))
        mi.append(ms.index(m))
        ss.append(sm)

    for row in rows:
        vs.extend(row)
    for j in range(row_count if ring else row_count - 1):
        a = n * j
        d = n * ((j + 1) % row_count)
        for k in range(n):
            u = (k + 1) % n
            face([a + k, a + u, d + u, d + k], smooth)
    if not ring:
        face(list(reversed(range(n))))
        face(list(range(n * (row_count - 1), n * row_count)))


def finish(name, parent=vessel, col=boat, pos=(0, 0, 0), bevel=0):
    me = b.data.meshes.new("SM_" + name)
    me.from_pydata(vs, [], fs)
    for m in ms:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", np.array(mi, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.array(ss, dtype=np.bool_))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    # Individual projection charts for the procedural materials.
    uv = bm.loops.layers.uv.new("PanelUV")
    bm.normal_update()
    cols = ceil(sqrt(len(bm.faces)))
    for i, f in enumerate(bm.faces):
        u = f.normal.orthogonal().normalized()
        v = f.normal.cross(u)
        a = [(p.vert.co.dot(u), p.vert.co.dot(v)) for p in f.loops]
        x, y = map(min, zip(*a))
        w, h = map(max, zip(*a))
        sc = 0.94 / max(w - x, h - y, 1e-8)
        for lp, (xx, yy) in zip(f.loops, a):
            lp[uv].uv = (
                (i % cols + 0.03 + (xx - x) * sc) / cols,
                (i // cols + 0.03 + (yy - y) * sc) / cols,
            )
    bm.to_mesh(me)
    bm.free()
    me.update()
    o = obj(me.name, me, col, parent, pos)
    if bevel:
        mod = o.modifiers.new("Edge radii", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.harden_normals = True
        o.modifiers.new("Normals", "WEIGHTED_NORMAL").keep_sharp = True
    start()
    return o


def box(p, d, m, rot=None):
    x, y, z = [v / 2 for v in d]
    rot = rot or M.Identity(3)
    solid(
        [
            [V(p) + rot @ V((a, c, h)) for a, c in [(-x, -y), (x, -y), (x, y), (-x, y)]]
            for h in [-z, z]
        ],
        m,
    )


def rod(a, d, r, m, n=10, r2=None):
    a = V(a)
    d = V(d)
    w = (d - a).normalized()
    u = w.orthogonal().normalized()
    v = w.cross(u)
    solid(
        [
            [p + rr * (cos(t * tau / n) * u + sin(t * tau / n) * v) for t in range(n)]
            for p, rr in [(a, r), (d, r if r2 is None else r2)]
        ],
        m,
        True,
    )


def pipe(ps, r, m, n=10):
    rows = []
    for i, p in enumerate(ps):
        w = (V(ps[min(i + 1, len(ps) - 1)]) - V(ps[max(0, i - 1)])).normalized()
        if i == 0:
            u = w.orthogonal().normalized()
        v = w.cross(u).normalized()
        u = v.cross(w)
        rows.append([V(p) + r * (cos(t * tau / n) * u + sin(t * tau / n) * v) for t in range(n)])
    solid(rows, m, True)


def ring(p, R, r, m, axis="Y"):
    rot = M.Rotation(pi / 2, 3, "X") if axis == "Y" else M.Identity(3)
    solid(
        [
            [
                V(p)
                + rot
                @ V(
                    (
                        (R + r * cos(j * pi / 5)) * cos(i * pi / 20),
                        (R + r * cos(j * pi / 5)) * sin(i * pi / 20),
                        r * sin(j * pi / 5),
                    )
                )
                for j in range(10)
            ]
            for i in range(40)
        ],
        m,
        True,
        True,
    )


def beam(a, d, w, h, m):
    a = V(a)
    d = V(d)
    box((a + d) / 2, (w, h, (d - a).length), m, (d - a).to_track_quat("Z", "Y").to_matrix())


def breadth(x):
    u = max(0, (x - 2) / 8)
    return 2.78 - 0.45 * (max(0, -x / 10) ** 4) - 2.69 * u**2.35


def sheer(x):
    return 3.24 + 0.38 * (max(0, -x / 10) ** 3) + 0.99 * (max(0, x / 10) ** 3)


def station(t, x):
    h = sheer(x)
    return (
        x + max(0, x / 10) ** 4 * (t - h) * 0.36 - max(0, -x / 10) ** 5 * (t - h) * 0.108,
        breadth(x) * (1 - 0.025 * (h - t) - 0.36 * (max(0, 1.2 - t) / 2.65) ** 2),
        t,
    )


# Continuous flared plating; the upper surface follows the sheer line.
xs = np.linspace(-10, 10, 55)
N = len(xs)
bands = [
    (-1.25, 0.83, dark),
    (-0.56, 0.95, dark),
    (0.55, 1, dark),
    (1.89, 1, dark),
    (1.919, 1.027, trim),
    (2.014, 1.027, trim),
    (2.044, 1, trim),
    (3.206, 1, white),
    (3.24, 1.012, deck),
    (3.29, 1.012, deck),
]


def panel(idx, m, sm=False):
    if m not in ms:
        ms.append(m)
    fs.append(idx)
    mi.append(ms.index(m))
    ss.append(sm)


for j, (z, factor, m) in enumerate(bands):
    for sign in [-1, 1]:
        for x in xs:
            a, y, h = station(z + min(1, max(0, z / 3.24)) * (sheer(x) - 3.24), x)
            vs.append((a, sign * y * factor, h))
    if j:
        a = 2 * N * (j - 1)
        d = a + 2 * N
        for i in range(N - 1):
            for k in (0, N):
                panel((a + k + i, a + k + i + 1, d + k + i + 1, d + k + i), m, True)
        for k in (0, N - 1):
            panel((a + k, a + k + N, d + k + N, d + k), m)
for i in range(N - 1):
    for a, m in [(0, dark), (d, deck)]:
        panel((a + i, a + i + 1, a + i + N + 1, a + i + N), m)
finish("Sheer", bevel=0.008)
for sign in (-1, 1):

    def rail(x, z):
        return (x, sign * (breadth(x) - 0.046), sheer(x) + z)

    for z in [0.48, 1.11]:
        pipe([rail(x, z) for x in np.linspace(-9.91, 9.91, 38)], 0.042 if z > 1 else 0.026, white)
    for x in np.linspace(-9.9, 9.9, 22):
        rod(rail(x, 0.061), rail(x, 1.14), 0.03, white)
        rod(rail(x, -0.034), rail(x, 0.14), 0.06, trim)
    for x in [-8.3, -6.7, -4.3, -2.35]:
        y = sign * station(0.67, x)[1]
        rod((x, y - sign * 0.19, 0.67), (x, y + sign * 0.108, 0.67), 0.28, rubber, 24)
        ring((x, y + sign * 0.073, 0.67), 0.25, 0.057, trim)
    for x in [-7.7, -4.6, -2.8, 0.4, 2.1, 5.7]:
        for j in range(6):
            z = 2.29 + j * 0.162
            xx, y, _ = station(z, x)
            rod((xx, y * sign - sign * 0.094, z), (xx, y * sign + sign * 0.046, z), 0.024, steel, 8)
for z in [0.48, 1.11]:
    rod(rail(-9.91, z), (-9.91, -rail(-9.91, z)[1], sheer(-9.91) + z), 0.032, white)
finish("Bulwarks")
# forward wheelhouse, flared window band & deckhouse
box((4.31, 0, 4.25), (4.22, 3.94, 1.96), white)
box((4.32, 0, 5.19), (4.53, 4.13, 0.14), trim)
box((4.32, 0, 5.77), (4.12, 3.92, 1.109), glass)
box((4.32, 0, 6.44), (4.84, 4.5, 0.36), white)
box((4.32, 0, 6.68), (4.96, 4.58, 0.14), dark)
box((4.1, 0, 7.16), (2.65, 2.39, 0.87), white)
box((4.1, 0, 7.64), (2.83, 2.48, 0.14), white)
for sg in (-1, 1):
    for x in np.linspace(2.23, 6.4, 7):
        box((x, sg * 1.996, 5.75), (0.083, 0.115, 1.16), white)
    for y in np.linspace(-1.94, 1.94, 6):
        box((4.32 + sg * 2.086, y, 5.75), (0.105, 0.087, 1.208), white)
    for j in range(3):
        x = 4.57 + j * 0.58
        box((x, sg * 1.985, 4.62), (0.45, 0.071, 0.51), trim)
        box((x, sg * 2.017, 4.62), (0.36, 0.036, 0.424), glass)
    for x in (2.62, 3.55):
        box((x, sg * 2, 4.16), (0.77, 0.096, 1.65), trim)
        box((x, sg * 2.055, 4.16), (0.692, 0.06, 1.555), white)
        box((x, sg * 2.09, 4.48), (0.46, 0.048, 0.47), glass)
    box((4.32, sg * 2.23, 6.47), (1.27, 0.08, 0.29), white)
    for x in [3.2, 5.4]:
        box((x, sg * 2.098, 6.245), (0.46, 0.09, 0.053), cold)
for i in range(7):
    box((0.35 + i * 0.24, 0, 3.43 + i * 0.247), (0.272, 2.04, 0.21), white)
for sy in [-0.82, 0.82]:
    beam((0.27, sy, 3.26), (2.15, sy, 5.18), 0.14, 0.15, trim)
finish("PilotHouse", bevel=0.009)
for sg in [-1, 1]:
    y = sg * 2.15
    for x in np.linspace(2, 6.63, 8):
        rod((x, y, 6.7), (x, y, 7.61), 0.027, white)
    for z in (7.16, 7.58):
        pipe([(2, -sg * 0.035, z), (2, y, z), (6.63, y, z), (6.63, -sg * 0.035, z)], 0.032, white)
    for x in [4.9, 5.38]:
        rod((x, sg * 2.134, 3.18), (x, sg * 2.134, 6.31), 0.032, steel)
    for z in np.arange(3.59, 6.3, 0.27):
        rod((4.88, sg * 2.134, z), (5.41, sg * 2.134, z), 0.026, steel)
    for x in [4.9, 5.38]:
        for z in (3.5, 5.14):
            rod((x, y, z), (x, sg * 1.93, z), 0.033, steel)
    ring((2.67, y, 4.025), 0.277, 0.081, red)
    for a in range(4):
        x = 2.67 + 0.277 * cos(a * pi / 2)
        z = 4.025 + 0.277 * sin(a * pi / 2)
        rod((x, y, z), (x, sg * 1.9, z), 0.052, white)
    ring((3.87, y, 4.41), 0.444, 0.072, rubber)
    for x in [3.5, 4.24]:
        rod((x, y, 4.64), (x, sg * 1.91, 4.64), 0.075, trim)
    for x in [2.62, 3.55]:
        rod((x + 0.16, sg * 2.1, 4.01), (x + 0.28, sg * 2.167, 4.01), 0.025, steel)
    for t in [0, 1]:
        rod(
            (0.35 + t * 1.45, sg * 0.95, 3.37 + t * 1.48),
            (0.35 + t * 1.45, sg * 0.95, 4.25 + t * 1.48),
            0.033,
            white,
        )
    rod((0.35, sg * 0.95, 4.25), (1.83, sg * 0.95, 5.75), 0.037, white)
    for x in [-8.4, 7.85]:
        z = sheer(x)
        rod((x, sg * 1.03, z - 0.16), (x, sg * 1.03, z + 0.78), 0.16, trim, 16)
        rod((x - 0.44, sg * 1.03, z + 0.68), (x + 0.44, sg * 1.03, z + 0.68), 0.084, trim)
pipe(
    [
        (-1.46, -1.53, 3.2),
        (-1.46, -1.53, 4.8),
        (-1.39, -1.53, 4.92),
        (-0.96, -1.53, 4.92),
        (-0.83, -1.53, 4.78),
        (-0.83, -1.53, 3.2),
    ],
    0.085,
    trim,
    14,
)
rod((1.28, -1.63, 3.21), (1.28, -1.63, 7.63), 0.057, white)
for z in (5.38, 6.29, 6.75):
    rod((1.26, -1.63, z), (2.55, -1.63, z), 0.041, white)
rod((1.28, -1.63, 6.12), (0.79, -1.63, 6.12), 0.27, white, 24)
rod((0.79, -1.63, 5.75), (0.79, -1.63, 6.56), 0.028, white)
finish("Rigging")
rod((4.25, 0, 7.52), (4.25, 0, 10.52), 0.418, white, 24, 0.154)
for j, z in enumerate((8.29, 9.16, 10)):
    x = 4.25 - j * 0.12
    box((x, 0, z), (2.32 - j * 0.42, 1.39, 0.14), white)
    box((x, 0, z + 0.081), (2.35 - j * 0.42, 1.42, 0.055), steel)
    for sg in [-1, 1]:
        rod((4.25, 0, z - 0.52), (x + sg * (0.99 - j * 0.21), 0, z), 0.054, white)
    rod((x + 0.84 - j * 0.21, 0, z + 0.1), (x + 0.84 - j * 0.21, 0, z + 0.27), 0.081, trim)
    rod(
        (x + 0.84 - j * 0.21, 0, z + 0.255),
        (x + 0.84 - j * 0.21, 0, z + 0.35),
        0.058,
        bulb if j == 0 else nav,
    )
rod((4.24, 0, 9.96), (4.24, 0, 11.51), 0.033, steel)
rod((3.94, 0, 11.21), (4.34, 0, 11.21), 0.037, white)
rod((3.94, 0, 11.21), (3.94, 0, 11.29), 0.036, bulb)
for x in [3.08, 5.51]:
    rod((x, -0.91, 7.59), (x, -0.91, 9.16), 0.024, white)
# Radar bars, whip aerials and their cable stays.
for x, z in [(3.48, 8.34), (4.46, 9.24)]:
    rod((x, -0.4, z), (x, -0.4, z + 0.28), 0.048, white)
    box((x, -0.4, z + 0.27), (0.82, 0.074, 0.069), white)
for x, y, h in [(5.28, -0.28, 9.64), (3.86, 0.28, 10.89), (3.13, 0.58, 8.68)]:
    rod((x, y, 7.67), (x, y, h), 0.018, steel, 8)
rod((4.22, 0, 11.19), (5.92, 1.39, 6.68), 0.009, trim, 8)
rod((3.13, -0.48, 9.26), (2.81, -0.61, 9.05), 0.19, trim, 24, 0.265)
rod((2.81, -0.61, 9.05), (2.77, -0.63, 9.02), 0.235, bulb, 24)
finish("SignalMast")
# aft cable winch, fairlead, bait boxes, drum flanges
for y in (-0.83, 0.83):
    for a in [-1, 1]:
        beam((-6 + a * 0.84, y, 3.33), (-6, y, 4.87), 0.157, 0.17, trim)
    rod((-6, y - 0.056, 4.73), (-6, y + 0.056, 4.73), 0.802, trim, 36)
    ring((-6, y, 4.73), 0.78, 0.047, steel)
rod((-6, -1.07, 4.73), (-6, 1.07, 4.73), 0.197, steel, 20)
rod((-6, -0.8, 4.73), (-6, 0.8, 4.73), 0.57, rubber, 32)
for j in range(19):
    ring((-6, -0.72 + j * 0.08, 4.73), 0.57, 0.039, rope)
pipe([(-6.7, -1.28, 3.2), (-6.7, -1.28, 6.26), (-6.42, -1.28, 6.26)], 0.049, trim)
rod((-6.54, -1.28, 6.26), (-6.35, -1.34, 6.22), 0.145, trim, 18, 0.21)
rod((-6.35, -1.34, 6.22), (-6.31, -1.35, 6.21), 0.171, bulb, 18)
for x, y in [(-4.54, -1.79), (-3.38, -1.8), (-0.58, 1.47), (-8.44, 0)]:
    for j in range(2):
        z = sheer(x) + 0.207 + j * 0.395
        box((x, y, z), (1.117, 0.78, 0.416), deck)
        for k in [-1, 1]:
            box((x + k * 0.465, y, z), (0.057, 0.801, 0.4), steel)
        box((x, y, z + 0.16), (1.15, 0.815, 0.049), rope)
for x, y in [(-0.83, -1.51), (-1.83, 1.89), (1.75, 1.66)]:
    rod((x, y, 3.14), (x, y, 4.49), 0.364, dark, 24)
    for z in (3.4, 3.99, 4.44):
        ring((x, y, z), 0.361, 0.036, steel, "Z")
rod((-3, 0, 3.2), (-3, 0, 4.35), 0.43, orange, 24, 0.337)
rod((-3, 0, 4.19), (-3, 0, 4.38), 0.359, trim, 24)
finish("WorkingDeck")
pivot = obj("Rig_Derrick", None, boat, vessel, (-3, 0, 4.34))


def slew(t):
    u = min(1, max(0, (t - 0.15) / 3.3))
    u = u * u * (3 - 2 * u)
    return 1.17 - 1.78 * u


keys(pivot, "rotation_euler", lambda t: (0, 0, slew(t)))
beam((0, 0, -0.065), (0.35, 0, 1.87), 0.331, 0.278, orange)
beam((0.42, 0, 1.84), (-0.58, 0, 2.17), 0.36, 0.404, orange)
beam((-0.5, 0, 2.13), (-1.89, 0, 2.61), 0.205, 0.234, trim)
for x, z in [(0, 0), (0.35, 1.87), (-0.55, 2.16), (-1.85, 2.61)]:
    rod((x, -0.23, z), (x, 0.23, z), 0.129, steel, 14)
    rod((x, -0.247, z), (x, 0.246, z), 0.073, trim, 12)
rod((-0.022, 0, 0.3), (-0.29, 0, 1.35), 0.083, trim, 14)
rod((-0.28, 0, 1.31), (-0.52, 0, 2.17), 0.058, steel, 14)
pipe(
    [(0.26, -0.182, 0.12), (0.48, -0.187, 1.98), (-0.51, -0.187, 2.314), (-1.85, -0.09, 2.7)],
    0.021,
    rubber,
)
finish("Derrick", pivot, bevel=0.005)
rod((0, 0, 0.05), (0, 0, -0.49), 0.019, trim)
rod((0, -0.072, -0.42), (0, 0.072, -0.42), 0.108, orange, 14)
pipe(
    [(0, 0, -0.467), (0, 0, -0.633), (-0.072, 0, -0.7), (-0.14, 0, -0.654), (-0.139, 0, -0.58)],
    0.027,
    steel,
)
hook = finish("Hook", pivot, pos=(-1.85, 0, 2.6))
keys(
    hook,
    "rotation_euler",
    lambda t: (0.12 * cos(4 * t), 0.086 * sin(4.2 * t), 0.34 * sin(2.71 * t)),
)
# Distant and near gulls: swept primary feathers and independently banked wings.
wingmat = mat("StormPetrel", (0.092, 0.102, 0.106), 0.6)
for j in range(15):
    close = j < 3
    sg = (-1) ** j
    center = obj("Flight_%02d" % j, None, birds)
    t0 = [1.58, 2.18, 5.18][j] if close else random.uniform(0.09, 8.9)
    y0 = -41 if close else random.uniform(-7, 37)
    speed = random.uniform(3.5, 5) if close else random.uniform(2, 4.3)
    h0 = [10.29, 8.95, 9.06][j] if close else random.uniform(10.55, 20.5)
    x0 = [-4.5, -4.06, -3.6][j] if close else random.uniform(-11, 11)
    keys(
        center,
        "location",
        lambda t: (
            x0 + sg * speed * (t - t0),
            y0 - 3.4 * (t - t0),
            h0 + 0.59 * sin(t * 1.77 + j) + 0.28 * (t - t0),
        ),
    )
    keys(
        center,
        "rotation_euler",
        lambda t: (
            0.26 * sin(t * 1.62 + j),
            0.107 * sin(2.34 * t),
            atan2(-3.4, sg * speed) + 0.14 * cos(t + j),
        ),
    )
    rod((-0.238, 0, -0.005), (0.045, 0, 0), 0.024, wingmat, 10, 0.062)
    rod((0.035, 0, 0), (0.21, 0, 0.016), 0.061, wingmat, 10, 0.009)
    finish("Petrel_%02d" % j, center, birds)
    for k in [-1, 1]:
        rows = []
        for y, x, w, z in [
            (0, 0, 0.087, 0),
            (0.21, 0.022, 0.097, 0.065),
            (0.33, 0.042, 0.07, 0.078),
            (0.52, -0.079, 0.029, 0.022),
            (0.59, -0.143, 0.005, 0.012),
        ]:
            rows.append(
                [(x - w, k * y, z), (x, k * y, z + 0.019), (x + w, k * y, z), (x, k * y, z - 0.014)]
            )
        solid(rows, wingmat, True)
        wing = finish("Wing", center, birds)
        keys(
            wing,
            "rotation_euler",
            lambda t: (
                k * (0.12 + (0.35 + 0.27 * sin(t * 2 + j)) * sin((10.7 + j * 0.33) * t + j)),
                0,
                0,
            ),
            1,
        )
# Sky: low marine stratus, horizon haze, darker upper hemisphere in specular.
world = s.world = b.data.worlds.new("After midnight")
nt = world.node_tree
bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
sky = node(nt, "TexCoord").outputs["Generated"]
sp = node(nt, "SeparateXYZ")
plug(nt, sp, 0, sky)
noise = node(nt, "TexNoise")
plug(nt, noise, 0, sky)
plug(nt, noise, "Scale", 4.3)
plug(nt, noise, "Detail", 6)
cloud = mix(nt, noise.outputs[0], (0.005, 0.024, 0.047, 1), (0.049, 0.089, 0.111, 1))
g = mathn(nt, "MULTIPLY", sp.outputs[2], 8)
plug(
    nt,
    bg,
    0,
    mix(
        nt,
        node(nt, "LightPath").outputs["Is Camera Ray"],
        mix(nt, g, cloud, (0.012, 0.021, 0.035, 1)),
        cloud,
    ),
)
# Wave field in camera aligned coordinates. Fourier pairs share the same
# spatial phase at all times, so waves travel rather than dissolve.
nx, ny = 225, 431
dist = np.geomspace(4.1, 125, ny - 40)
dist = np.r_[dist, np.geomspace(126.4, 700, 40)]
D, U = np.meshgrid(dist, np.linspace(-0.265, 0.265, nx), indexing="ij")
X = -13.2 + D * (0.191 + U * 0.982)
Y = -65.8 + D * (0.982 - U * 0.191)
flat = np.stack([X, Y, X * 0], axis=2).reshape(-1, 3).astype("f")
me = b.data.meshes.new("Swell")
faces = [(i, i + 1, i + 1 + nx, i + nx) for i in range(nx * (ny - 1)) if (i + 1) % nx]
me.from_pydata(flat.tolist(), [], faces)
me.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
me.update()
sea = obj("SM_Strait", me, env)
sea.shape_key_add(name="Still")
for i, (L, amp) in enumerate(
    [
        (19, 0.108),
        (12, 0.079),
        (7.5, 0.054),
        (5, 0.037),
        (3.25, 0.026),
        (2.27, 0.015),
        (1.45, 0.009),
        (0.91, 0.005),
    ]
):
    k = tau / L
    w = sqrt(9.81 * k)
    phase = np.zeros_like(X, dtype=complex)
    for j in range(6):
        theta = random.uniform(-1.35, 1.35) + (pi if j == 0 else 0)
        phase += (
            amp
            / sqrt(6)
            * np.exp(1j * (k * (X * sin(theta) + Y * cos(theta)) + random.uniform(0, tau)))
        )
    for part, fn in [(phase.real, cos), (phase.imag, sin)]:
        sh = sea.shape_key_add(name=f"Swell {L} {fn.__name__}", from_mix=False)
        sh.slider_min = -1
        p = flat.copy()
        p[:, 2] = part.ravel()
        sh.data.foreach_set("co", p.ravel())
        keys(sh, "value", lambda t: fn(w * t), 2)
water = mat("Strait", (0.008, 0.031, 0.036), 0.112)
me.materials.append(water)
nt = water.node_tree
p = principled(water)
plug(nt, p, "IOR", 1.333)
pos = node(nt, "NewGeometry").outputs["Position"]
add = node(nt, "VectorMath", operation="ADD")
plug(nt, add, 0, pos)
keys(add.inputs[1], "default_value", lambda t: (0.14 * t, 0.41 * t, 0.09 * t))
no = node(nt, "TexNoise")
plug(nt, no, 0, add.outputs[0])
plug(nt, no, "Scale", 3.3)
plug(nt, no, "Detail", 2.7)
bump = node(nt, "Bump")
plug(nt, bump, "Height", no.outputs[0])
plug(nt, bump, "Distance", 0.043)
plug(nt, bump, "Strength", 0.58)
plug(nt, p, "Normal", bump.outputs[0])
dist = node(nt, "CameraData").outputs["View Distance"]
mist = node(nt, "MapRange")
plug(nt, mist, "Value", dist)
plug(nt, mist, "From Min", 75)
plug(nt, mist, "From Max", 225)
plug(nt, p, "Emission Color", (0.012, 0.026, 0.031, 1))
plug(nt, p, "Emission Strength", mist.outputs[0])


# Photometric practicals and soft reflections
def light(name, loc, target, power, color, size, typ="AREA", angle=62, parent=vessel):
    d = b.data.lights.new("LGT_" + name, typ)
    o = obj(d.name, d, lights, parent, loc)
    o.rotation_euler = (V(target) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    d.energy = power
    d.color = color
    if name in ("Moon", "Dusk", "Reflected"):
        o.visible_glossy = False
    if typ == "AREA":
        d.shape = "DISK"
        d.size = size
    else:
        d.shadow_soft_size = size
    if typ == "SPOT":
        d.spot_size = radians(angle)
        d.spot_blend = 0.68
    return o


light("Dusk", (-4, -8, 16), (0, 0, 3), 865, (0.44, 0.68, 1), 13, parent=None)
light("Moon", (5, 9, 12), (0, 0, 3), 1100, (0.36, 0.64, 1), 9, parent=None)
light("Rim", (-9, -4, 1.52), (-6, -2.35, 1), 46, (0.51, 0.63, 0.88), 3.6).visible_glossy = False
light("Bridge", (5.1, -2.41, 6.16), (5, -2, 4), 28, (0.8, 0.92, 1), 0.77)
light(
    "Waterline", (1.24, -3.56, 0.68), (1, -2.4, 0.08), 86, (1, 0.78, 0.32), 2.5
).visible_glossy = False
light(
    "Halo", (-6.5, -1.93, 6.37), (-6, -2, 6), 35, (1, 0.48, 0.124), 0.24, "POINT"
).visible_glossy = False
light("Warm edge", (-1, -3.05, 7), (1, 0, 3), 276, (1, 0.76, 0.46), 4).visible_glossy = False
light("Deck", (-6.26, -1.64, 6.22), (-5, -2.7, 4), 76, (1, 0.49, 0.16), 0.22, "POINT")
light("Sodium", (-5.24, -3.32, 1.94), (-4.93, -6, 0), 108, (1, 0.51, 0.21), 1.72)
light("Flood", (0.04, -3.7, 1.29), (0.32, -5.5, 0), 273, (1, 0.84, 0.42), 3.95)
light("Reflected", (0, -4.4, 0.54), (0, -1, 1.3), 245, (1, 0.81, 0.49), 5.2)
light("Spill", (-0.35, -1.61, 5.22), (1, 0, 3.7), 131, (1, 0.65, 0.26), 1.75)
source = (2.71, -0.68, 9)
target = (-3.71, -3.23, 3.54)
light("Search", source, target, 3020, (1, 0.79, 0.41), 0.24, "SPOT", 66)
# Analytic volume confined to the lamp cone. An emission profile avoids
# high variance across animation frames in a single-scattering shaft.
fog = b.data.materials.new("M_SeaMist")
nt = fog.node_tree
nt.nodes.clear()
output = node(nt, "OutputMaterial")
vol = node(nt, "VolumePrincipled")
plug(nt, vol, "Density", 0)
plug(nt, vol, "Emission Color", (1, 0.78, 0.372, 1))
tex = node(nt, "TexCoord").outputs["Object"]
sp = node(nt, "SeparateXYZ")
plug(nt, sp, 0, tex)


def op(code, x, y):
    return mathn(nt, code, x, y)


x, y, z = sp.outputs[:3]
rr = op("ADD", op("MULTIPLY", x, x), op("MULTIPLY", y, y))
zz = op("ADD", z, 0.52)
soft = op("EXPONENT", op("MULTIPLY", -8.5, op("DIVIDE", rr, op("MULTIPLY", zz, zz))), 0)
fall = op("DIVIDE", 3.83, op("ADD", op("MULTIPLY", zz, zz), 1.2))
fade = node(nt, "MapRange")
plug(nt, fade, 0, z)
plug(nt, fade, 1, 4)
plug(nt, fade, 2, 13)
plug(nt, fade, 3, 1)
plug(nt, fade, 4, 0)
plug(nt, vol, "Emission Strength", op("MULTIPLY", op("MULTIPLY", fall, soft), fade.outputs[0]))
plug(nt, output, "Volume", vol.outputs[0])
rod((0, 0, 0), (0, 0, 13.1), 0.41, fog, 32, 10)
beamobj = finish("Aerosol", vessel, lights, source)
beamobj.rotation_euler = (V(target) - V(source)).to_track_quat("Z", "Y").to_euler()
beamobj.visible_shadow = False
beamobj.visible_diffuse = False
beamobj.visible_glossy = False
# Lens bloom
ct = b.data.node_groups.new("Night optics", "CompositorNodeTree")
s.compositing_node_group = ct
ct.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
rl = ct.nodes.new("CompositorNodeRLayers")
gl = ct.nodes.new("CompositorNodeGlare")
gl.inputs["Type"].default_value = "Fog Glow"
gl.inputs["Quality"].default_value = "Medium"
gl.inputs["Threshold"].default_value = 1.12
gl.inputs["Size"].default_value = 0.59
gl.inputs["Strength"].default_value = 1.04
end = ct.nodes.new("NodeGroupOutput")
ct.links.new(rl.outputs["Image"], gl.inputs[0])
ct.links.new(gl.outputs[0], end.inputs[0])


# Lay out editable graphs by upstream distance from their outputs.
def arrange(graph):
    depth = {}

    def column(n):
        if n not in depth:
            depth[n] = max(
                (1 + column(link.to_node) for o in n.outputs for link in o.links), default=0
            )
        return depth[n]

    offsets = {}
    for n in graph.nodes:
        x = column(n)
        n.location = (480 - 315 * x, offsets.get(x, 260))
        offsets[x] = n.location.y - max(350, 220 + len(n.inputs) * 24)


for graph in [ct, world.node_tree] + [m.node_tree for m in b.data.materials if m.node_tree]:
    arrange(graph)
beamobj.display_type = "WIRE"
s.timeline_markers.new("Night watch", frame=1)
s.timeline_markers.new("Slew", frame=36)
s.timeline_markers.new("Settle", frame=85)
s.timeline_markers.new("Gulls", frame=123)
s.frame_set(1)
for a in b.context.screen.areas:
    if a.type == "VIEW_3D":
        a.spaces.active.region_3d.view_perspective = "CAMERA"
        a.spaces.active.overlay.show_overlays = False
b.context.preferences.filepaths.save_version = 0
b.ops.wm.save_as_mainfile(filepath=str(root / "NightShift.blend"), compress=True)
