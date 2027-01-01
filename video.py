"""15 sn deneme. Kullanim:
  python video.py ses
  python video.py ciz <Male_Adult_01> <parca> <parca_sayisi>
  python video.py montaj
Kaynaklar: science.howstuffworks.com/science-vs-myth/everyday-myths/question730.htm
           tkelevator.com/us-en/company/insights/fear-of-elevators.html"""
import sys, os, json, math, random, subprocess

FPS = 15
LINES = ["What happens if your elevator cable snaps?",
         "Most have four to eight cables, and often just one can hold the car.",
         "But even if they all broke, safety brakes would grab the guide rails.",
         "So the car stops, long before the bottom."]

def ses():
    import numpy as np, soundfile as sf
    from kokoro_onnx import Kokoro
    k = Kokoro("kokoro-v1.0.onnx", "voices-v1.0.bin")
    parts, durs = [], []
    for t in LINES:
        a, sr = k.create(t, voice="am_michael", speed=1.08, lang="en-us")
        a = np.concatenate([a, np.zeros(int(sr*0.2), a.dtype)])
        parts.append(a); durs.append(len(a)/sr)
    sf.write("ses.wav", np.concatenate(parts), sr)
    json.dump(durs, open("sure.json", "w"))
    print("Toplam sure:", round(sum(durs), 1))

def montaj():
    durs = json.load(open("sure.json"))
    def ts(s): return f"0:{int(s//60):02d}:{s%60:05.2f}"
    ev, t0 = [], 0.0
    for text, d in zip(LINES, durs):
        w = text.split()
        chunks = [" ".join(w[i:i+3]) for i in range(0, len(w), 3)]
        total, t = sum(map(len, chunks)), t0
        for c in chunks:
            e = t + (d - 0.2)*len(c)/total
            ev.append(f"Dialogue: 0,{ts(t)},{ts(e)},A,,0,0,0,,{c.upper()}")
            t = e
        t0 += d
    open("alt.ass", "w").write(
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 720\nPlayResY: 1280\n\n[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,Bold,BorderStyle,Outline,Alignment,MarginL,MarginR,MarginV\n"
        "Style: A,DejaVu Sans,54,&H0040D1FF,&H00000000,-1,1,5,2,40,40,260\n\n[Events]\n"
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n" + "\n".join(ev))
    subprocess.run(["ffmpeg", "-y", "-framerate", str(FPS), "-i", "kareler/f%04d.png", "-i", "ses.wav",
        "-vf", "ass=alt.ass", "-r", "30", "-c:v", "libx264", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-shortest", "deneme.mp4"], check=True)

def ciz(asset, part, n):
    src = open("render.py").read().split("sc.render.filepath")[0]
    g = {"__name__": "sahne"}
    sys.argv = ["render.py", asset]
    exec(compile(src, "render.py", "exec"), g)
    bpy, Vector, sc, cam, box, tube, mat = (g[x] for x in ("bpy", "Vector", "sc", "cam", "box", "tube", "mat"))
    H, cable, dark, meshes = g["H"], g["cable"], g["dark"], g["meshes"]
    sc.render.resolution_x, sc.render.resolution_y = 720, 1280
    sc.render.resolution_percentage = int(os.environ.get("PCT", "100"))
    sc.cycles.samples = int(os.environ.get("SAMPLES", "24"))
    sc.render.use_persistent_data = True

    # Iki halat daha (toplam 5)
    strands = [o for o in sc.collection.objects if o.type == "CURVE" and o.data.materials[0] == cable]
    for o in list(strands[6:12]):                    # ortadaki halat
        for dx in (-0.28, 0.28):
            c = o.copy(); c.data = o.data.copy(); sc.collection.objects.link(c)
            for p in c.data.splines[0].points: p.co.x += dx
            strands.append(c)
    for x in (-0.28, 0.28): box(x, 0, H + 0.19, 0.06, 0.06, 0.12, dark)

    # Kopma: her telin ust parcasi ayri nesne
    SNAP = 3.35
    z0 = H + 0.14
    frac = (SNAP - z0)/(699*0.006)
    lower = []
    for o in strands:
        up = o.copy(); up.data = o.data.copy(); sc.collection.objects.link(up)
        up.data.bevel_factor_start = frac
        o.data.bevel_factor_end = frac
        lower.append((o, up, [tuple(p.co) for p in o.data.splines[0].points]))

    spark = mat("spark", (1.0, 0.55, 0.12), emit=25)
    rnd = random.Random(4)
    sparks = []
    for i in range(45):
        v = Vector((rnd.uniform(-1, 1), rnd.uniform(-0.8, 0.3), rnd.uniform(-0.4, 1.2)))
        o = tube([(0, 0, 0), tuple(v*0.035)], 0.004, spark)
        sparks.append((o, v, Vector((rnd.choice((-0.28, -0.14, 0, 0.14, 0.28)), 0, SNAP))))

    # Emniyet freni (sol ray, kabinin altinda)
    red = mat("brake", (0.55, 0.06, 0.03), 0.6, 0.35)
    BZ = -0.33
    wedges = [(box(-1.09 + s*0.11, 0.055, BZ, 0.065, 0.06, 0.2, red, 0.012), s) for s in (-1, 1)]
    box(-0.90, 0.06, BZ, 0.13, 0.16, 0.28, dark)
    box(-0.93, 0.06, -0.19, 0.08, 0.14, 0.07, dark)

    # Kayan arka plan (dusus hissi)
    back = []
    for o in list(sc.collection.objects):
        if o.type != "MESH" or not o.data.materials or o.data.materials[0] != dark: continue
        x, y, z = o.location
        if abs(x) > 1.2: back.append((o, z, 1.8))
        elif y > 1.2:
            o.hide_render = True
    for i in range(-3, 6):
        back.append((box(0, 1.23, i*1.3, 3.4, 0.06, 0.08, dark), i*1.3, 1.3))

    roots = [o for o in sc.collection.objects if o.parent is None and (o.type == "ARMATURE" or o in meshes)]
    base = [o.location.copy() for o in roots]

    def face(**v):
        for me in meshes:
            if not me.data.shape_keys: continue
            for kb in me.data.shape_keys.key_blocks:
                low = kb.name.lower()
                if not low.startswith("ak_"): continue
                for key, val in v.items():
                    if key in low: kb.value = val

    extra = bpy.data.lights.new("f", "AREA"); extra.size = 0.5; extra.energy = 0
    ex = bpy.data.objects.new("f", extra); sc.collection.objects.link(ex)
    ex.location = (-0.5, -0.8, 0.1); g["look"](ex, (-1.09, 0.06, BZ))

    def shoot(pos, target, lens, fstop=2.0):
        cam.location = pos; g["look"](cam, target); cam.data.lens = lens
        cam.data.dof.focus_distance = (Vector(target) - Vector(pos)).length
        cam.data.dof.aperture_fstop = fstop

    def lerp(a, b, t): return tuple(a[i] + (b[i] - a[i])*t for i in range(3))

    durs = json.load(open("sure.json"))
    starts = [sum(durs[:i]) for i in range(4)]
    total = int(sum(durs)*FPS)
    os.makedirs("kareler", exist_ok=True)
    step = int(os.environ.get("STEP", "1"))
    relaxed = False
    for f in range(part, total, n*step):
        T = f/FPS
        s = max(i for i in range(4) if T >= starts[i] - 1e-6)
        t = (T - starts[s])/durs[s]
        snapped, off, clamp, snap_t = False, 0.0, 0.0, 0.0
        extra.energy = 0
        face(jawopen=0.5, eyewide=0.8, browinnerup=0.8, mouthsmile=0.0)
        if s == 0:
            shoot(lerp((1.25, -6.1, 1.65), (0.5, -4.4, 1.6), t), (0, 0, 1.38), 51)
        elif s == 1:
            shoot(lerp((0.9, -2.6, 2.9), (-0.5, -2.2, 3.7), t), (0, 0, 3.15), 55)
        elif s == 2 and t < 0.4:
            snapped, snap_t = t > 0.12, max(0, t - 0.12)*durs[s]
            off = snap_t*snap_t*1.5
            shoot((0.25, -2.5, 3.35), (0, 0, 3.3), 55, 2.8)
        elif s == 2:
            u = (t - 0.4)/0.6
            snapped, snap_t = True, 2.0
            clamp = min(1.0, max(0.0, (u - 0.25)/0.2))
            off = 2.6*min(u, 0.45) - (1.3/0.45)*max(0, min(u, 0.45) - 0.25)**2*2
            extra.energy = 12
            shoot(lerp((-0.55, -1.15, -0.12), (-0.72, -0.85, -0.22), u), (-1.07, 0.06, BZ), 60, 2.8)
        else:
            snapped, snap_t, clamp = True, 2.0, 1.0
            if not relaxed:
                relaxed = True
                for side in ("L", "R"):
                    hx = (g["arm"].matrix_world @ g["bone"](f"{side} UpperArm").head).x
                    d = 1 if hx > 0 else -1
                    g["aim"](f"{side} UpperArm", f"{side} Forearm", (d*0.22, 0, -1))
                    g["aim"](f"{side} Forearm", f"{side} Hand", (d*0.1, -0.12, -1))
            face(jawopen=0.05, eyewide=0.1, browinnerup=0.2, mouthsmile=0.6)
            shoot(lerp((-0.9, -4.6, 1.5), (-1.4, -6.6, 1.7), t), (0, 0, 1.35), 51)

        for o, up, pts in lower:
            up.location.z = 3.0*snap_t if snapped else 0
            up.hide_render = snap_t > 0.8
            bend = min(1.0, snap_t*1.5) if snapped else 0
            for p, co in zip(o.data.splines[0].points, pts):
                q = max(0.0, (co[2] - z0)/(SNAP - z0))
                rope = round(co[0]/0.14)          # -2..2, ayni halatin telleri birlikte
                p.co = (co[0] + 0.11*bend*q*q*rope, co[1] - 0.1*bend*q*q,
                        co[2] - 0.25*bend*q*q, 1)
        for o, v, p0 in sparks:
            o.hide_render = not (snapped and snap_t < 0.6)
            o.location = p0 + v*snap_t*0.9 + Vector((0, 0, -2.5*snap_t*snap_t))
        for o, side in wedges:
            o.location.x = -1.09 + side*(0.11 - 0.068*clamp)
        for o, z, period in back:
            o.location.z = z + (off % period)
        bob = 0.008*math.sin(T*5)
        for o, b in zip(roots, base):
            o.location = b + Vector((0, 0, bob))

        sc.render.filepath = os.path.abspath(f"kareler/f{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print("kare", f, "/", total, flush=True)

a = sys.argv[1:]
if a[0] == "ses": ses()
elif a[0] == "montaj": montaj()
else: ciz(a[1], int(a[2]), int(a[3]))
