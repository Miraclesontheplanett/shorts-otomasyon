"""Fizzlemind - gorsel 1: asansor kabininde saskin adam.
Model: Microsoft Rocketbox (MIT License, Copyright (c) Microsoft Corporation)."""
import bpy, os, sys, glob, math
from mathutils import Vector, Matrix

ASSET = os.path.abspath(sys.argv[1])          # Male_Adult_01 klasoru
PCT = int(os.environ.get("PCT", "100"))
SAMPLES = int(os.environ.get("SAMPLES", "96"))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def mat(name, color, metal=0.0, rough=0.5, noise=0.0, scale=8, emit=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    if noise:
        n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = 10
        bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = noise
        bump.inputs["Distance"].default_value = 0.05
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
        nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m

steel = mat("steel", (0.55, 0.56, 0.58), 1.0, 0.32, noise=0.04, scale=60)
dark = mat("dark", (0.10, 0.11, 0.12), 1.0, 0.4)
concrete = mat("concrete", (0.17, 0.165, 0.155), 0, 0.9, noise=0.6, scale=5)
floor = mat("floor", (0.05, 0.045, 0.04), 0, 0.35, noise=0.1, scale=30)
cable = mat("cable", (0.23, 0.23, 0.24), 1.0, 0.42)
glow = mat("glow", (1.0, 0.86, 0.65), emit=6)

def box(cx, cy, cz, sx, sy, sz, m, bevel=0.008):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, cy, cz))
    o = bpy.context.object
    o.data.transform(Matrix.Diagonal((sx, sy, sz, 1)))
    o.data.materials.append(m)
    if bevel:
        md = o.modifiers.new("b", "BEVEL"); md.width = bevel; md.segments = 3
    return o

def tube(points, radius, m):
    cu = bpy.data.curves.new("c", "CURVE"); cu.dimensions = "3D"
    cu.bevel_depth = radius; cu.bevel_resolution = 2
    sp = cu.splines.new("POLY"); sp.points.add(len(points) - 1)
    for p, co in zip(sp.points, points):
        p.co = (*co, 1)
    o = bpy.data.objects.new("c", cu); sc.collection.objects.link(o)
    cu.materials.append(m)
    return o

# Kabin (on yuzu acik). Zemin ustu z=0
W, D, H = 1.9, 1.5, 2.45
box(0, 0, -0.08, W, D, 0.16, steel)
box(0, 0, 0.005, W - 0.1, D - 0.1, 0.012, floor, 0)
box(0, 0, H + 0.07, W, D, 0.14, steel)
box(0, D/2, H/2, W, 0.05, H, steel)
for s in (-1, 1):
    box(s*(W/2 - 0.025), 0, H/2, 0.05, D, H, steel)
    box(s*(W/2 - 0.04), -D/2 + 0.04, H/2, 0.09, 0.08, H, steel)
    tube([(s*0.86, D/2 - 0.08, 1.0), (s*0.86, -D/2 + 0.25, 1.0)], 0.022, steel)
for x in (-0.32, 0.32):
    box(x, D/2 - 0.028, H/2, 0.006, 0.006, H, dark, 0)
tube([(-0.85, D/2 - 0.09, 1.0), (0.85, D/2 - 0.09, 1.0)], 0.022, steel)
box(0, 0, H - 0.005, 0.8, 0.5, 0.01, glow, 0)

# Halatlar: bukumlu 6 tel
for cx in (-0.14, 0.0, 0.14):
    for k in range(6):
        pts = []
        for i in range(700):
            z = H + 0.14 + i*0.006
            a = z*38 + k*math.pi/3
            pts.append((cx + 0.011*math.cos(a), 0.011*math.sin(a), z))
        tube(pts, 0.0065, cable)
    box(cx, 0, H + 0.19, 0.06, 0.06, 0.12, dark)

# Beton kuyu, baglantilar, T raylar
box(0, 1.35, 1.5, 4.4, 0.2, 12, concrete, 0)
for s in (-1, 1):
    box(s*1.75, 0.35, 1.5, 0.2, 2.2, 12, concrete, 0)
    box(s*1.09, 0.1, 1.5, 0.018, 0.14, 12, steel, 0.003)
    box(s*1.125, 0.1, 1.5, 0.08, 0.018, 12, steel, 0.003)
    for z in (-2.2, -0.4, 1.4, 3.2, 5.0):
        box(s*1.40, 0.1, z, 0.52, 0.09, 0.07, dark)
        box(s*0.99, 0.1, 0.1 if z < 0 else 2.38, 0.12, 0.2, 0.2, dark)
for z in (-1.6, 1.0, 3.6):
    box(0, 1.23, z, 3.4, 0.06, 0.08, dark)

# Adam
before = set(bpy.data.objects)
bpy.ops.wm.fbx_import(filepath=os.path.join(ASSET, "Export", "Male_Adult_01_facial.fbx"))
new = [o for o in bpy.data.objects if o not in before]
arm = next(o for o in new if o.type == "ARMATURE")
meshes = [o for o in new if o.type == "MESH"]

tex = {os.path.basename(p).lower(): p for p in glob.glob(os.path.join(ASSET, "Textures", "*"))}
for me in meshes:
    for m in me.data.materials:
        if not m: continue
        low = m.name.lower()
        part = "head" if "head" in low else "opacity" if "opacity" in low else "body"
        m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
        def img(suffix, noncolor=False):
            p = next((v for k, v in tex.items() if k.endswith(f"{part}_{suffix}.tga")), None)
            if not p: return None
            n = nt.nodes.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(p)
            if noncolor: n.image.colorspace_settings.name = "Non-Color"
            return n
        c = img("color")
        if not c: sys.exit(f"Doku bulunamadi: {m.name}")
        nt.links.new(c.outputs["Color"], b.inputs["Base Color"])
        if part == "opacity":
            nt.links.new(c.outputs["Alpha"], b.inputs["Alpha"])
        b.inputs["Roughness"].default_value = 0.55
        n = img("normal", True)
        if n:
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(n.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])

def upd(): bpy.context.view_layer.update()

def bone(suffix):
    suf = suffix.lower()
    for pb in arm.pose.bones:
        if pb.name.lower().endswith(suf): return pb
    sys.exit(f"Kemik yok: {suffix}. Var olanlar: {[b.name for b in arm.pose.bones]}")

def aim(name, child, direction):
    """Kemigi, cocuk eklemine dogru olan yonu 'direction' olacak sekilde dondur."""
    upd(); pb = bone(name); mw = arm.matrix_world
    head = mw @ pb.head
    cur = (mw @ bone(child).head - head).normalized()
    q = cur.rotation_difference(Vector(direction).normalized())
    T = Matrix.Translation(head)
    pb.matrix = mw.inverted() @ T @ q.to_matrix().to_4x4() @ T.inverted() @ mw @ pb.matrix
    upd()

# Kollar: dirsekler bukuk, eller iki yana (saskinlik / denge)
upd()
for side in ("L", "R"):
    hx = (arm.matrix_world @ bone(f"{side} UpperArm").head).x
    s = 1 if hx > (arm.matrix_world @ bone("Pelvis").head).x else -1
    aim(f"{side} UpperArm", f"{side} Forearm", (s*0.75, -0.15, -0.62))
    aim(f"{side} Forearm", f"{side} Hand", (s*0.55, -0.55, 0.45))
    aim(f"{side} Thigh", f"{side} Calf", (s*0.13, -0.04, -1))
    aim(f"{side} Calf", f"{side} Foot", (s*0.06, 0.08, -1))

# Yuz: agiz acik, goz ve kas yukari (isim varsa)
WANT = {"ak_25_jawopen": 0.5, "ak_21_eyewide": 0.8, "ak_22_eyewide": 0.8,
        "ak_03_browinnerup": 0.8, "ak_04_browouterup": 0.5, "ak_05_browouterup": 0.5}
used = []
for me in meshes:
    keys = me.data.shape_keys
    if not keys: continue
    for kb in keys.key_blocks:
        low = kb.name.lower()
        for k, v in WANT.items():
            if k in low:
                kb.value = v; used.append(kb.name)
print("Yuz ifadeleri:", used or "bulunamadi")
if meshes and meshes[0].data.shape_keys:
    print("Tum ifadeler:", [k.name for k in meshes[0].data.shape_keys.key_blocks][:80])

# Ayaklari zemine, ortaya yerlestir
def bounds():
    upd(); dg = bpy.context.evaluated_depsgraph_get(); pts = []
    for me in meshes:
        ev = me.evaluated_get(dg); m = ev.to_mesh()
        pts += [ev.matrix_world @ v.co for v in m.vertices]
        ev.to_mesh_clear()
    return [Vector([f(p[i] for p in pts) for i in range(3)]) for f in (min, max)]

lo, hi = bounds()
roots = [o for o in new if o.parent is None]
k = 1.78 / (hi.z - lo.z)
for o in roots:
    o.matrix_world = Matrix.Scale(k, 4) @ o.matrix_world
lo, hi = bounds()
move = Matrix.Translation((-(lo.x+hi.x)/2, -0.05 - (lo.y+hi.y)/2, 0.012 - lo.z))
for o in roots:
    o.matrix_world = move @ o.matrix_world
lo, hi = bounds()
print("Adam sinirlari:", tuple(lo), tuple(hi))

# Kamera ve isik
def look(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam)
cam.location = (1.25, -6.1, 1.65); look(cam, (0, 0, 1.38))
cam.data.lens = 51; sc.camera = cam
cam.data.dof.use_dof = True; cam.data.dof.focus_distance = (cam.location - Vector((0, 0, 1.4))).length
cam.data.dof.aperture_fstop = 1.8

def area(loc, energy, size, color, target=(0, 0, 1.2)):
    l = bpy.data.lights.new("a", "AREA"); l.energy = energy; l.size = size; l.color = color
    o = bpy.data.objects.new("a", l); sc.collection.objects.link(o); o.location = loc; look(o, target)

area((-2.0, -3.0, 3.2), 140, 1.5, (1.0, 0.93, 0.85))
area((0, -0.35, 2.35), 35, 0.6, (1.0, 0.85, 0.65), (0, 0, 0))
area((1.4, 0.9, 4.6), 180, 0.8, (0.55, 0.7, 1.0))
area((-1.4, 0.9, -1.8), 60, 0.8, (1.0, 0.6, 0.35))
area((1.5, -2.5, 0.2), 30, 1.0, (0.6, 0.75, 1.0))

w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.015, 0.018, 0.025, 1)

sc.render.engine = "CYCLES"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
sc.render.resolution_percentage = PCT
sc.render.filepath = os.path.abspath("gorsel.png")
bpy.ops.render.render(write_still=True)
print("Bitti:", sc.render.filepath)
