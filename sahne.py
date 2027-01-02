"""Fizzlemind genel sahne sistemi: herhangi bir senaryoyu video yapar.
  python sahne.py plan [senaryolar/x.json] | ses | onizle <Avatars> | duzelt | sina <Avatars>
                  | ciz <Avatars> <parca> <sayi> | montaj
Gemini her sahne icin konuya ozel Python kodu (ve yedek olarak basit sahne verisi) yazar.
Yazilan kod YALNIZCA gizli anahtarsiz islerde (onizle, sina, ciz) calistirilir.
Kod hata verirse o sahne basit veriyle cizilir."""
import sys, os, glob, json, math, random, re, signal, subprocess, time, base64, urllib.request, urllib.error
import video

PLACES = ("street", "room", "workshop", "field", "sea", "sky", "lab", "studio")
ACTIONS = ("idle_neutral_01", "idle_look_around_01", "gestic_talk_neutral_01", "gestic_talk_excited_01",
           "gestic_listen_excited_01", "gestic_listen_sad_01", "idle_nervous_01", "cheer_01", "claphands_01",
           "work_table", "documents_check", "wave_01")
SHAPES = ("box", "cylinder", "sphere", "cone", "torus", "pipe", "gear")
COLORS = {"wood": (.22, .10, .035), "steel": (.55, .56, .58), "iron": (.06, .065, .07), "brass": (.75, .52, .18),
          "stone": (.2, .19, .18), "paint": (.5, .5, .5), "cloth": (.35, .3, .25), "glass": (.8, .9, 1),
          "glow": (1, .6, .2), "leaf": (.05, .18, .03), "water": (.02, .12, .18), "skin": (.6, .35, .22)}

def num(x, d=0.0, lo=-60.0, hi=60.0):
    try: x = float(x)
    except (TypeError, ValueError): return d
    return min(hi, max(lo, x)) if math.isfinite(x) else d
def vec(x, d=(0, 0, 0), lo=-60.0, hi=60.0):
    if not isinstance(x, (list, tuple)) or len(x) != 3: return tuple(d)
    return tuple(num(v, d[i], lo, hi) for i, v in enumerate(x))
def items(x, limit): return [i for i in x if isinstance(i, dict)][:limit] if isinstance(x, list) else []

SFX = ("whoosh", "tick", "creak", "thud", "bell", "pop", "splash", "wind", "steam", "sparkle", "gears", "heartbeat")
MOODS = ("curious", "tense", "triumph", "mystery", "playful")

# ---------------- Gemini ve Poly Haven ----------------
def ask(parts):
    key = os.environ["GEMINI_API_KEY"]; api = "https://generativelanguage.googleapis.com/v1beta/"
    def get(url, data=None):
        h = {"x-goog-api-key": key, "Content-Type": "application/json"}
        return json.load(urllib.request.urlopen(urllib.request.Request(url, data, h), timeout=240))
    full, lite = [], []
    for i in range(5):
        try:
            for m in get(api + "models?pageSize=200")["models"]:
                v = re.fullmatch(r"models/gemini-(\d+(?:\.\d+)?)-flash(-lite)?", m["name"])
                if v and "generateContent" in m.get("supportedGenerationMethods", []):
                    (lite if v.group(2) else full).append((float(v.group(1)), m["name"]))
            break
        except OSError as e: print("Model listesi alinamadi", e, flush=True); time.sleep(30)
    models = [n for _, n in sorted(full, reverse=True)[:3] + sorted(lite, reverse=True)[:2]] or ["models/gemini-flash-latest"]
    body = json.dumps({"contents": [{"parts": parts}], "generationConfig": {"responseMimeType": "application/json"}}).encode()
    for attempt in range(15):
        model = models[attempt % len(models)]
        try:
            r = get(api + model + ":generateContent", body)
            out = json.loads(r["candidates"][0]["content"]["parts"][-1]["text"])
            if isinstance(out, dict): return out
        except urllib.error.HTTPError as e: print("Gemini hatasi", model, e.code, e.read().decode()[:200], flush=True)
        except (KeyError, IndexError, ValueError, TypeError, OSError) as e: print("Yanit alinamadi", model, repr(e), flush=True)
        time.sleep(10 if (attempt + 1) % len(models) else min(60*((attempt + 1)//len(models)), 180))
    sys.exit("Gemini su an cok yogun; 1-2 saat sonra tekrar calistirin")

def web(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fizzlemind-shorts"}), timeout=180).read()

def catalog():
    try: return json.loads(web("https://api.polyhaven.com/assets?t=models"))
    except Exception as e:
        print("Model listesi alinamadi", e); return {}

def download(scenes, cat):
    """Sahnelerde istenen modelleri models/<id>/ altina indirir."""
    wanted = {p.get("asset") for s in scenes for p in items(s.get("parts"), 80) if p.get("shape") == "model"}
    wanted |= {a for s in scenes if isinstance(s.get("assets"), list) for a in s["assets"][:12] if isinstance(a, str)}
    for aid in sorted(a for a in wanted if isinstance(a, str) and a in cat and re.fullmatch(r"\w+", a)):
        d = os.path.join("models", aid)
        if os.path.exists(os.path.join(d, "model.gltf")): continue
        try:
            g = json.loads(web("https://api.polyhaven.com/files/" + aid))["gltf"]["1k"]["gltf"]
            for rel, f in g.get("include", {}).items():
                path = os.path.normpath(os.path.join(d, rel))
                if not path.startswith(d + os.sep): raise ValueError("gecersiz dosya yolu " + rel)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as out: out.write(web(f["url"]))
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "model.gltf"), "wb") as out: out.write(web(g["url"]))
            print("Model:", aid, flush=True)
        except Exception as e: print("Model alinamadi", aid, e, flush=True)

# ---------------- sahne kodu ----------------
CHECKLIST = """COMMON MISTAKES TO AVOID:
- Floating or intersecting parts: every part rests on the ground or touches its support; compute positions from sizes.
- Subject too small or cut off: it fills about 60% of frame width for the WHOLE camera move and stays inside the frame.
- Captions cover the bottom quarter of the frame: keep the subject in the middle and upper middle.
- The picture must show exactly what the line says, understandable with the sound off; one clear subject per scene.
- Nothing blocks the camera; the camera is never inside an object or behind a wall (keep |x|<4.5 and -5.5<y<4 indoors).
- Too dark or blown out: subject must contrast with the background; light night scenes with k.light.
- Repetition: neighbouring scenes differ in distance, angle or place. Something moves in every scene.
- No written text, logos or flags made of shapes. Do not build humans or animals from simple shapes."""

def light_check(png):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", png, "-vf", "scale=36:64,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    mean = sum(raw)/len(raw); spread = (sum((v - mean)**2 for v in raw)/len(raw))**.5
    if mean < 35: return "frame is far too dark"
    if mean > 215: return "frame is blown out"
    if spread < 14: return "frame looks empty or flat, subject barely visible"

API_DOC = """Write, for each scene, the Python source of `def build(k):` that creates a scene specific to its line.
Available names: bpy, bmesh, math, random, Vector, Matrix, Euler, Quaternion. No imports, files or network.
Helper k (Z is up, metres, ground z=0, camera on the -Y side):
 k.place(name, night=False)  one of street room workshop field sea sky lab studio; call first (gives ground, walls, lights)
 k.mat(kind, color=None)     kind: wood steel iron brass stone paint cloth glass glow leaf water skin; color (r,g,b) 0-1
 k.box(pos,(sx,sy,sz),mat,rot=(0,0,0))  k.cyl(pos,radius,height,mat,rot)  k.sphere(pos,radius,mat)
 k.cone(pos,radius,height,mat,rot)  k.torus(pos,diameter,thickness,mat,rot)  k.gear(pos,radius,width,mat,rot)
 k.pipe(points,radius,mat)   smooth rod or cable through points       (all return a bpy object)
 k.model(asset_id,pos,size)  ready realistic model; pos = bottom centre, size = longest side; may return None
 k.person(sex,pos,turn,action)  realistic adult in business clothes (use for any era, whenever the story has a person); actions: """ + " ".join(ACTIONS) + """
 k.light(pos,energy,size,color,look)   k.camera(start,end,look,lens)  (required)
build may return update(u, t): u goes 0..1 over the scene, t is seconds. Move objects there; recompute from u every
call, never accumulate. Keep it under 400 objects. You may build meshes with bmesh for better shapes.
Quality: recognisable, detailed objects made of well-joined parts; clear motion showing what the line says; the subject
fills the narrow vertical frame. No blood, injuries or disasters."""

EXAMPLE = """def build(k):
    k.place("studio")
    steel, brass = k.mat("steel"), k.mat("brass")
    k.box((0, 0.2, 1.4), (1.6, 0.1, 1.6), k.mat("wood"))
    big = k.gear((-0.25, 0, 1.3), 0.45, 0.12, brass, (90, 0, 0))
    small = k.gear((0.42, 0, 1.62), 0.3, 0.12, steel, (90, 0, 0))
    k.pipe([(-0.25, -0.12, 1.3), (-0.25, 0.25, 1.3)], 0.05, steel)
    k.pipe([(0.42, -0.12, 1.62), (0.42, 0.25, 1.62)], 0.05, steel)
    k.camera((1.0, -4.2, 2.0), (0.3, -3.0, 1.6), (0.05, 0, 1.4), 55)
    def update(u, t):
        big.rotation_euler.y = u * 3.0
        small.rotation_euler.y = -u * 4.5
    return update"""

def write_code(scenes, cat):
    for start in range(0, len(scenes), 4):
        group = scenes[start:start + 4]
        lines = [{"i": start + j, "line": s["line"], "idea": {key: s.get(key) for key in ("place", "people", "camera")}} for j, s in enumerate(group)]
        try: out = ask([{"text": f"""{API_DOC}
Return JSON {{"scenes":[{{"i":index,"assets":[model ids used, from MODELS],"code":"def build(k): ..."}}]}}
EXAMPLE:
{EXAMPLE}
{CHECKLIST}
MODELS: {" ".join(sorted(cat))}
SCENES: {json.dumps(lines)}"""}])
        except SystemExit as e:
            print("Sahne kodu alinamadi, bu sahneler basit cizilecek:", e, flush=True); continue
        for r in items(out.get("scenes"), 8):
            i = int(num(r.get("i"), -1, -1, 99))
            if start <= i < start + len(group) and isinstance(r.get("code"), str):
                scenes[i]["code"] = r["code"]; scenes[i]["assets"] = r.get("assets")
        print("Sahne kodu:", start + len(group), "/", len(scenes), flush=True)

# ---------------- plan ----------------
def rules(cat):
    names = " ".join(sorted(cat))
    return f"""Scene format: {{"place":one of {PLACES},"night":false,"label":"max 24 chars or empty","mood":one of {MOODS},"sfx":[[u,one of {SFX}]] (0-3 sounds matching what happens at moment u, 0 to 1),
"people":[{{"sex":"m|f","pos":[x,y,0],"turn":degrees,"action":one of {ACTIONS}}}],
"parts":[{{"shape":"model","asset":"id from MODELS","pos":[x,y,z of the model's bottom centre],"size":[longest side in metres,0,0],"rot":[deg,deg,deg],"move":[[u,[dx,dy,dz]],...],"spin":turns}},
{{"shape":one of {SHAPES},"pos":[x,y,z of centre],"size":[sx,sy,sz],"rot":[deg,deg,deg],"mat":one of {tuple(COLORS)},"color":[r,g,b] 0-1 optional,
"points":[[x,y,z],...] (pipe only, size[0]=thickness),"move":[[u,[dx,dy,dz]],...] u from 0 to 1,"spin":turns around the part's local Z axis}}],
"camera":{{"from":[x,y,z],"to":[x,y,z],"look":[x,y,z],"lens":35-70}}}}
Units are metres, Z is up, the ground is z=0, the camera is usually on the -Y side looking toward +Y. People are 1.75 m
and face -Y when turn=0.
Use a ready model from MODELS whenever one fits: real detailed objects look far better than shapes. Furnish each scene
with several fitting models. Only build from shapes what MODELS does not have, using 8-60 touching parts that form a
recognisable thing; never floating random blocks. Animate what the line describes. Keep the subject in the centre of a
narrow vertical frame and fill it. Vary place, distance and angle; scene 1 is a striking close view. Use "studio" for
mechanism close-ups. People wear modern business suits; still include them whenever the story has a person, also in historical stories.
No blood, injuries or disasters.
{CHECKLIST}
MODELS: {names}"""

def plan(path=None):
    path = path or max(glob.glob("senaryolar/*.json"), key=lambda p: int(subprocess.check_output(["git", "log", "-1", "--format=%ct", "--", p]) or 0))
    meta = json.load(open(path, encoding="utf-8"))
    if not meta.get("gecti"): sys.exit("Bu senaryo kalite kontrolunden gecmemis: " + path)
    cat = catalog()
    for attempt in range(3):
        out = ask([{"text": f"""You are the 3D director of a vertical (9:16) animated short. Return JSON {{"scenes":[...]}} with exactly one
scene per line, {len(meta['lines'])} scenes, same order.
{rules(cat)}
LINES: {json.dumps(meta['lines'])}"""}])
        scenes = items(out.get("scenes"), 40)
        if len(scenes) == len(meta["lines"]): break
        print("Sahne sayisi tutmadi", len(scenes))
    else: sys.exit("Sahne plani uretilemedi")
    for s, l in zip(scenes, meta["lines"]): s["line"] = l["line"]
    write_code(scenes, cat)
    download(scenes, cat)
    save(scenes)
    y = {k: meta.get(k, "") for k in ("title", "text", "kapak")}
    y["text"] += "\n\n3D assets: Powered by Poly Haven. Characters: Microsoft Rocketbox (MIT)."
    json.dump(y, open("yayin.json", "w", encoding="utf-8"))

def save(scenes):
    with open("plan.json", "w", encoding="utf-8") as f: json.dump({"scenes": scenes}, f, indent=1)

# ---------------- ornek kare ve duzeltme ----------------
def onizle(avatars):
    """Anahtarsiz is: her sahneden bir kare cizer, kod hatalarini onizleme/hatalar.json'a yazar."""
    os.environ.update(ONIZLE="0.5", PCT="40", SAMPLES="8", KLASOR="onizleme")
    ciz(avatars, 0, 1)

def duzelt():
    """Anahtarli is: kareleri ve hatalari Gemini'ye gosterir, zayif sahnelerin kodunu bir kez yeniletir.
    Burada uretilen kodun hicbiri calistirilmaz."""
    cat = catalog()
    scenes = json.load(open("plan.json", encoding="utf-8"))["scenes"]
    errors = json.load(open("onizleme/hatalar.json", encoding="utf-8"))
    frames = sorted(glob.glob("onizleme/f*.png"))
    if len(frames) != len(scenes): sys.exit("Ornek kare sayisi tutmadi")
    parts = [{"text": f"""You are a harsh art director and Blender programmer. Below: for each scene its line, code, error
(if the code crashed, the frame shows a simple fallback) and one rendered frame. Score each frame 1-10 (recognisable,
well framed and lit, nothing floating, professional). Rewrite the code of the weakest or crashed scenes (score under 7,
at most 8 scenes). Return JSON {{"scores":[one integer per scene],"fixes":[{{"i":index,"assets":[ids],"code":"def build(k): ..."}}]}}
{API_DOC}
{CHECKLIST}
MODELS: {" ".join(sorted(cat))}"""}]
    for i, (f, sc) in enumerate(zip(frames, scenes)):
        jpg = f[:-4] + ".jpg"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f, jpg], check=True)
        warn = light_check(f)
        if warn: print("Sahne", i, "uyari:", warn, flush=True)
        parts.append({"text": f"SCENE {i}\nLINE: {sc['line']}\nMEASURED PROBLEM (must fix): {warn or 'none'}\nERROR: {errors.get(str(i), 'none')}\nCODE:\n{sc.get('code', 'none')}"})
        with open(jpg, "rb") as img: parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(img.read()).decode()}})
    try: review = ask(parts)
    except SystemExit as e:
        print("Gorsel kontrol yapilamadi, mevcut sahnelerle devam:", e, flush=True)
        save(scenes); return
    raw = review.get("scores") if isinstance(review.get("scores"), list) else []
    scores = [num(x, 0, 0, 10) for x in raw][:len(scenes)]
    print("Puanlar", scores, "hatali sahneler", sorted(errors), flush=True)
    for fix in items(review.get("fixes"), 8):
        i = int(num(fix.get("i"), -1, -1, 99))
        if 0 <= i < len(scenes) and isinstance(fix.get("code"), str):
            if str(i) not in errors and scenes[i].get("code"): scenes[i]["old_code"] = scenes[i]["code"]
            scenes[i]["code"] = fix["code"]; scenes[i]["assets"] = fix.get("assets")
    download(scenes, cat); save(scenes)
    if scores and sum(scores)/len(scores) < num(os.environ.get("ESIK"), 4, 0, 10):
        sys.exit("Goruntu kalitesi cok dusuk; cizim baslatilmadi. 'onizleme' dosyasini Claude'a gonderin.")

def sina(avatars):
    """Anahtarsiz is: cizimden once her sahne kodunu dener; bozuk olani eski koda ya da basit veriye dondurur."""
    os.environ["SINA"] = "1"
    ciz(avatars, 0, 1)

# ---------------- video.py'nin ses/altyazi/montaj araclarini bu plana bagla ----------------
def load():
    sc = json.load(open("plan.json", encoding="utf-8"))["scenes"]
    clean = lambda t: re.sub(r"[\[\]{}\n]", " ", str(t))
    video.SCRIPT = "\n".join(f"[s{i}] {clean(s['line'])}" for i, s in enumerate(sc))
    video.LABELS = {f"s{i}": clean(s["label"])[:24].upper() for i, s in enumerate(sc) if s.get("label")}
    video.STYLE = "warm, energetic storyteller; brisk pace, short pauses, curious opening, confident ending"
    video.muzik = lambda dur, st: muzik(dur, st, sc)
    return sc

def ses():
    load()
    if not os.path.exists("ham.wav"): video.tts(tries=10)   # yogunlukta 10 kez dener
    cut = "silenceremove=start_periods=1:start_threshold=-42dB:stop_periods=-1:stop_duration=0.35:stop_threshold=-42dB"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "ham.wav", "-af", cut, "ses.wav"], check=True)
    video.align()

def muzik(dur, st, scenes):
    import numpy as np, wave
    SR = 44100; out = np.zeros(int(SR*dur)); rnd = random.Random(video.SCRIPT)
    root = rnd.choice((43, 45, 47, 48, 50))
    def add(t0, x):
        i = int(t0*SR); n = min(len(x), len(out) - i)
        if n > 0: out[i:i+n] += x[:n]
    def tone(m, d, vol, decay):
        t = np.arange(int(d*SR))/SR
        x = sum(np.sin(2*np.pi*440*2**((m - 69)/12)*k*t)/k**2 for k in (1, 2, 3))
        env = np.exp(-t*decay)*np.minimum(1, t/0.005) if decay else np.minimum(1, t/0.5)*np.minimum(1, (d - t)/0.5)
        return x*vol*env
    styles = {"curious": ((0, 5, -2, 3), (0, 4, 7), .4), "tense": ((0, 1, 0, -1), (0, 3, 7), .25), "triumph": ((3, 10, 5, 0), (0, 4, 7), .3),
              "mystery": ((0, -4, 1, -5), (0, 3, 6), .55), "playful": ((0, 7, 9, 5), (0, 4, 7), .2)}
    for i, (a, _) in enumerate(st):
        b = st[i+1][0] if i + 1 < len(st) else dur
        prog, chord, step = styles.get(str(scenes[i].get("mood")), styles["curious"])
        base = root + prog[i % 4]
        for n in chord: add(a, tone(base + 12 + n, b - a + 0.4, 0.028, 0))
        for k in range(int((b - a)/step)): add(a + k*step, tone(base + 12 + rnd.choice(chord), 0.4, 0.08, 9))
        if i:
            t = np.arange(int(.22*SR))/SR
            add(a - .22, np.convolve([rnd.uniform(-1, 1) for _ in t], np.ones(12)/12, "same")*0.1*(t/.22)**3)
    for i, (a, _) in enumerate(st):
        b = st[i+1][0] if i + 1 < len(st) else dur
        cues = scenes[i].get("sfx")
        for c in (cues if isinstance(cues, list) else [])[:3]:
            if isinstance(c, list) and len(c) == 2 and c[1] in SFX:
                add(a + num(c[0], 0, 0, .95)*(b - a), efekt(c[1], SR, rnd))
    out *= np.minimum(1, (dur - np.arange(len(out))/SR)/1.5)
    out /= max(1.0, np.abs(out).max()/0.8)
    with wave.open("muzik.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out*32767).astype(np.int16).tobytes())

def efekt(name, SR, rnd):
    """Kodla uretilen ses efekti (lisans gerektirmez)."""
    import numpy as np
    gen = np.random.default_rng(rnd.randrange(10**9))
    t = lambda d: np.arange(int(d*SR))/SR
    sin = lambda f, x: np.sin(2*np.pi*f*x)
    noise = lambda d, k: np.convolve(gen.uniform(-1, 1, int(d*SR)), np.ones(k)/k, "same")
    def hits(d, times, one):
        x = np.zeros(int(d*SR))
        for at in times:
            i = int(at*SR); n = min(len(one), len(x) - i); x[i:i+n] += one[:n]
        return x
    click = noise(.03, 3)*np.exp(-t(.03)*180)
    if name == "whoosh": x = noise(.6, 14)*np.sin(np.pi*t(.6)/.6)**2*.9
    elif name == "tick": x = hits(.8, (0, .25, .5, .75), click)*.5
    elif name == "gears": x = hits(1.4, [i*.09 for i in range(15)], click)*.35
    elif name == "creak":
        u = t(.9); x = np.sign(sin(1, np.cumsum(70 + 40*sin(1.7, u))/SR))*(.5 + .5*sin(23, u))*np.sin(np.pi*u/.9)*.09
    elif name == "thud": x = (sin(62, t(.5)) + .4*noise(.5, 60))*np.exp(-t(.5)*11)*.5
    elif name == "heartbeat": x = hits(1.4, (0, .22, .9, 1.12), sin(55, t(.18))*np.exp(-t(.18)*22))*.5
    elif name == "bell": x = sum(sin(880*m, t(1.6))/(j + 1) for j, m in enumerate((1, 2.01, 2.99, 4.2)))*np.exp(-t(1.6)*3)*.09
    elif name == "pop": x = np.sin(2*np.pi*np.cumsum(300 + 5000*t(.09))/SR)*np.exp(-t(.09)*35)*.3
    elif name == "splash": x = noise(.9, 4)*np.exp(-t(.9)*5)*np.minimum(1, t(.9)/.02)*.4
    elif name == "wind": x = noise(2.0, 45)*(1 + .5*sin(.8, t(2.0)))*np.sin(np.pi*t(2.0)/2.0)*.9
    elif name == "steam": x = (gen.uniform(-1, 1, int(1.2*SR)) - noise(1.2, 6))*np.sin(np.pi*t(1.2)/1.2)*.1
    else: x = hits(1.0, [i*.08 for i in range(8)], sin(2400, t(.25))*np.exp(-t(.25)*20) + sin(3600, t(.25))*np.exp(-t(.25)*25))*.07
    return x

# ---------------- cizim ----------------
def ciz(avatars, part, n):
    import bpy, bmesh
    from mathutils import Vector as V, Matrix, Euler, Quaternion
    scenes = load(); DOKU = os.path.abspath("doku"); M = {}; CLIPS = {}
    ease = lambda t: min(1, max(0, t))**2*(3 - 2*min(1, max(0, t)))
    lerp = lambda a, b, t: V(a).lerp(V(b), t)

    def mat(kind, color=None):
        kind = kind if kind in COLORS else "paint"
        c = vec(color, COLORS[kind], 0, 1); key = (kind, c)
        if key in M: return M[key]
        m = bpy.data.materials.new(kind); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; I = b.inputs
        I["Base Color"].default_value = (*c, 1)
        I["Metallic"].default_value = 1.0 if kind in ("steel", "iron", "brass") else 0.0
        I["Roughness"].default_value = {"steel": .3, "iron": .45, "brass": .28, "glass": .05, "water": .08, "paint": .4}.get(kind, .75)
        if kind == "glass": I["Transmission Weight"].default_value = 1
        if kind == "glow": I["Emission Color"].default_value = (*c, 1); I["Emission Strength"].default_value = 6
        photo = {"wood": "ahsap", "stone": "beton"}.get(kind)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        if photo and color is None and os.path.exists(f"{DOKU}/{photo}_diff.jpg"):
            t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(f"{DOKU}/{photo}_diff.jpg", check_existing=True)
            t.projection = "BOX"; t.projection_blend = .2
            nt.links.new(tc.outputs["Object"], t.inputs["Vector"]); nt.links.new(t.outputs["Color"], I["Base Color"])
        if kind not in ("glass", "glow"):
            z = nt.nodes.new("ShaderNodeTexNoise"); z.inputs["Scale"].default_value = 3 if kind == "water" else 25; z.inputs["Detail"].default_value = 8
            p = nt.nodes.new("ShaderNodeBump"); p.inputs["Strength"].default_value = .25; p.inputs["Distance"].default_value = .03
            nt.links.new(tc.outputs["Object"], z.inputs["Vector"]); nt.links.new(z.outputs["Fac"], p.inputs["Height"]); nt.links.new(p.outputs["Normal"], I["Normal"])
        M[key] = m; return m

    def obj(data):
        o = bpy.data.objects.new("o", data); bpy.context.scene.collection.objects.link(o); return o

    def shape(kind, size, material, points=None):
        x, y, z = size
        if kind == "pipe":
            pts = [vec(p) for p in (points or [])][:60]
            if len(pts) < 2: pts = [(0, 0, 0), (0, 0, z)]
            cu = bpy.data.curves.new("c", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = max(.005, x/2); cu.use_fill_caps = True
            sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
            for p, co in zip(sp.points, pts): p.co = (*co, 1)
            cu.materials.append(material); return obj(cu)
        bm = bmesh.new()
        if kind == "sphere": bmesh.ops.create_icosphere(bm, subdivisions=3, radius=.5)
        elif kind in ("cylinder", "cone"): bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=.5, radius2=0 if kind == "cone" else .5, depth=1)
        elif kind == "gear":
            ring = [bm.verts.new((r*math.cos(a), r*math.sin(a), -.5)) for i in range(64)
                    for a, r in ((i*math.tau/64, .5 if i % 4 < 2 else .4),)]
            face = bm.faces.new(ring)
            top = bmesh.ops.extrude_face_region(bm, geom=[face])["geom"]
            bmesh.ops.translate(bm, verts=[v for v in top if isinstance(v, bmesh.types.BMVert)], vec=(0, 0, 1))
        elif kind == "torus":
            vs = [[bm.verts.new(((.4 + .1*math.cos(b))*math.cos(a), (.4 + .1*math.cos(b))*math.sin(a), .5*math.sin(b)))
                   for b in (j*math.tau/12 for j in range(12))] for a in (i*math.tau/36 for i in range(36))]
            for i in range(36):
                for j in range(12): bm.faces.new((vs[i][j], vs[(i+1) % 36][j], vs[(i+1) % 36][(j+1) % 12], vs[i][(j+1) % 12]))
        else: bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, verts=bm.verts, vec=(max(.005, abs(x)), max(.005, abs(y)), max(.005, abs(z))))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new("m"); bm.to_mesh(me); bm.free(); me.materials.append(material)
        if kind in ("sphere", "torus"): me.shade_smooth()
        o = obj(me)
        if kind in ("box", "gear"):
            md = o.modifiers.new("b", "BEVEL"); md.width = min(.02, .15*min(abs(x), abs(y), abs(z))); md.segments = 2
        return o

    def put(kind, pos, size, material, rot=(0, 0, 0)):
        o = shape(kind, size, material); o.location = pos; o.rotation_euler = [math.radians(a) for a in rot]; return o

    def area(pos, energy, size, color, look=(0, 0, 1)):
        l = bpy.data.lights.new("a", "AREA"); l.energy = energy; l.size = size; l.color = color
        o = obj(l); o.location = pos; o.rotation_euler = (V(look) - V(pos)).to_track_quat("-Z", "Y").to_euler()

    def place(name, night, seed):
        rnd = random.Random(seed); out = name in ("street", "field", "sea", "sky")
        w = bpy.data.worlds.new("w"); bpy.context.scene.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes["Background"]
        bg.inputs["Color"].default_value = (*((.01, .015, .04) if night else (.35, .55, .85) if out else (.05, .055, .07)), 1)
        if out and not night and os.path.exists(f"{DOKU}/gok.hdr"):
            t = nt.nodes.new("ShaderNodeTexEnvironment"); t.image = bpy.data.images.load(f"{DOKU}/gok.hdr", check_existing=True)
            nt.links.new(t.outputs["Color"], bg.inputs["Color"])
        if name == "street":
            put("box", (0, 0, -.1), (80, 80, .2), mat("stone", (.08, .08, .085)))
            for i in range(-5, 6):
                h = rnd.uniform(5, 14); x = i*3.6
                put("box", (x, 14, h/2), (3.2, 3, h), mat("stone", rnd.choice(((.3, .12, .07), (.35, .3, .22), (.18, .2, .23)))))
                for zz in range(1, int(h - .5), 2):
                    for xx in (-.8, .8): put("box", (x + xx, 12.48, zz + .5), (.7, .05, 1.1), mat("glow") if night and rnd.random() < .4 else mat("steel", (.1, .14, .2)))
        elif name == "field":
            put("box", (0, 0, -.1), (80, 80, .2), mat("leaf"))
            for _ in range(22):
                x, y = rnd.uniform(-18, 18), rnd.uniform(7, 30)
                put("cylinder", (x, y, 1), (.3, .3, 2), mat("wood"))
                for k in range(4): put("sphere", (x + rnd.uniform(-.6, .6), y, 2.4 + rnd.uniform(-.3, .8)), (1.6, 1.6, 1.5), mat("leaf"))
        elif name == "sea": put("box", (0, 0, -.2), (200, 200, .2), mat("water"))
        elif name in ("room", "workshop", "lab"):
            wall = {"room": ("paint", (.35, .27, .2)), "workshop": ("stone", (.22, .09, .05)), "lab": ("paint", (.55, .6, .65))}[name]
            put("box", (0, 0, -.1), (12, 12, .2), mat("wood") if name != "lab" else mat("stone", (.4, .42, .45)))
            put("box", (0, 5, 3), (12, .2, 6), mat(*wall))
            for x in (-5, 5): put("box", (x, 0, 3), (.2, 12, 6), mat(*wall))
            for x in (-2.8, 2.8):
                put("box", (x, 4.88, 2.4), (1.2, .05, 1.6), mat("glow", (.15, .25, .6) if night else (.9, .93, 1)))
        elif name == "studio":
            put("box", (0, 0, -.1), (30, 30, .2), mat("stone", (.03, .035, .05)))
            put("box", (0, 7, 7), (30, .2, 16), mat("paint", (.025, .04, .08)))
        if out:
            l = bpy.data.lights.new("s", "SUN"); l.energy = .4 if night else 3; l.color = (.6, .7, 1) if night else (1, .93, .82)
            obj(l).rotation_euler = (math.radians(50), math.radians(-25), 0)
        area((-2.5, -3.5, 4), 200, 2, (1, .92, .82)); area((3, -2, 2), 60, 2, (.55, .7, 1)); area((0, 3, 4), 120, 1.5, (.75, .82, 1))

    # ---- insanlar (video.py ile ayni hareket aktarma yontemi) ----
    def rest(arm):
        return {x.name: ((x.parent.matrix_local.inverted() @ x.matrix_local) if x.parent else x.matrix_local).to_quaternion() for x in arm.data.bones}
    def clip(name):
        if name not in CLIPS:
            p = os.path.join(os.path.dirname(os.path.abspath(avatars)), "Animations", "all_animations_max_motextr_static", name + ".max.fbx")
            if not os.path.exists(p): sys.exit("Hareket yok: " + p)
            before = set(bpy.data.objects); bpy.ops.wm.fbx_import(filepath=p)
            new = [o for o in bpy.data.objects if o not in before]
            src = next(o for o in new if o.type == "ARMATURE"); act = src.animation_data.action; bones = {}
            for l in act.layers:
                for st in l.strips:
                    for bag in st.channelbags:
                        for fc in bag.fcurves:
                            if fc.data_path.startswith('pose.bones["'):
                                bones.setdefault(fc.data_path.split('"')[1], {}).setdefault(fc.data_path.rsplit(".", 1)[1], {})[fc.array_index] = fc
            CLIPS[name] = (bones, act.frame_range[1] - act.frame_range[0], act.frame_range[0], rest(src))
            for o in new: bpy.data.objects.remove(o)
        return CLIPS[name]
    def pose(arm, name, frame, own):
        bones, length, first, src = clip(name)
        x = frame % (2*length); x = first + (x if x <= length else 2*length - x)
        for bone, kinds in bones.items():
            pb = arm.pose.bones.get(bone)
            if pb is None: continue
            if "rotation_quaternion" in kinds: q = Quaternion([kinds["rotation_quaternion"][i].evaluate(x) for i in range(4)]).normalized()
            elif "rotation_euler" in kinds: q = Euler([kinds["rotation_euler"][i].evaluate(x) for i in range(3)]).to_quaternion()
            else: q = None
            if q is not None: pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = own[bone].inverted() @ src[bone] @ q
            if "location" in kinds and bone.endswith("Pelvis"): pb.location = [kinds["location"][i].evaluate(x) for i in range(3)]
    def person(p, seed):
        female = p.get("sex") == "f"
        folders = sorted(glob.glob(os.path.join(avatars, "*", "Business_%s_*" % ("Female" if female else "Male"))))
        if not folders: sys.exit("Karakter yok")
        folder = folders[seed % len(folders)]; name = os.path.basename(folder)
        before = set(bpy.data.objects)
        bpy.ops.wm.fbx_import(filepath=os.path.join(folder, "Export", name + "_facial.fbx"))
        new = [o for o in bpy.data.objects if o not in before]
        arm = next(o for o in new if o.type == "ARMATURE")
        tex = {os.path.basename(t).lower(): t for t in glob.glob(os.path.join(folder, "Textures", "*"))}
        for me in (o for o in new if o.type == "MESH"):
            if me.data.shape_keys:
                for kb in me.data.shape_keys.key_blocks[1:]: kb.value = 0
            for m in me.data.materials:
                low = m.name.lower(); kind = "head" if "head" in low else "opacity" if "opacity" in low else "body"
                m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
                out = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
                nt.links.new(b.outputs["BSDF"], out.inputs["Surface"]); b.inputs["Roughness"].default_value = .55
                for suffix in ("color", "normal"):
                    f = next((v for k, v in tex.items() if k.endswith(f"{kind}_{suffix}.tga")), None)
                    if not f: continue
                    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(f, check_existing=True)
                    if suffix == "color":
                        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
                        if kind == "opacity": nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
                    else:
                        t.image.colorspace_settings.name = "Non-Color"; nm = nt.nodes.new("ShaderNodeNormalMap")
                        nt.links.new(t.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
        hold = obj(None); arm.parent = hold
        act = p.get("action") if p.get("action") in ACTIONS else ACTIONS[0]
        act = ("f_" if female else "m_") + act; own = rest(arm); off = (seed*37) % 211
        pose(arm, act, off, own); bpy.context.view_layer.update()
        low = min((arm.matrix_world @ b.head).z for b in arm.pose.bones if "toe" in b.name.lower())
        x, y, z = vec(p.get("pos")); hold.location = (x, y, z - low + .03); hold.rotation_euler.z = math.radians(num(p.get("turn"), 0, -360, 360))
        return lambda t: pose(arm, act, off + t*30, own)

    def model(p):
        path = os.path.abspath(os.path.join("models", str(p.get("asset")), "model.gltf"))
        if not re.fullmatch(r"\w+", str(p.get("asset"))) or not os.path.exists(path): return None
        before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path)
        new = [o for o in bpy.data.objects if o not in before]
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ V(c) for o in new if o.type == "MESH" for c in o.bound_box]
        if not pts: return None
        lo = V([min(q[k] for q in pts) for k in range(3)]); hi = V([max(q[k] for q in pts) for k in range(3)])
        k = num((p.get("size") or [1])[0] if isinstance(p.get("size"), list) else p.get("size"), 1, .05, 30)/max(1e-6, max(hi - lo))
        inner = obj(None); hold = obj(None); inner.parent = hold
        inner.scale = (k, k, k); inner.location = (-(lo.x + hi.x)/2*k, -(lo.y + hi.y)/2*k, -lo.z*k)
        for o in new:
            if o.parent not in new: o.parent = inner
        return hold

    def build(i):
        bpy.ops.wm.read_factory_settings(use_empty=True); M.clear(); CLIPS.clear()
        d = scenes[i]; s = bpy.context.scene
        place(d.get("place") if d.get("place") in PLACES else "studio", bool(d.get("night")), i)
        people = [person(p, i*3 + k) for k, p in enumerate(items(d.get("people"), 4))]
        moving = []
        for p in items(d.get("parts"), 80):
            kind = p.get("shape") if p.get("shape") in SHAPES + ("model",) else "box"
            if kind == "model":
                o = model(p)
                if o is None: continue
            else: o = shape(kind, vec(p.get("size"), (.5, .5, .5), 0, 30), mat(p.get("mat"), p.get("color")), p.get("points"))
            pos = V((0, 0, 0)) if kind == "pipe" and p.get("points") else V(vec(p.get("pos")))
            o.location = pos; o.rotation_euler = [math.radians(a) for a in vec(p.get("rot"), (0, 0, 0), -360, 360)]
            keys = []
            for k in (p.get("move") if isinstance(p.get("move"), list) else [])[:12]:
                if isinstance(k, list) and len(k) == 2: keys.append((num(k[0], 0, 0, 1), V(vec(k[1]))))
            moving.append((o, pos, o.rotation_euler.to_quaternion(), sorted(keys, key=lambda k: k[0]), num(p.get("spin"), 0, -20, 20)))
        cam = bpy.data.cameras.new("cam"); co = obj(cam); s.camera = co
        c = d.get("camera") if isinstance(d.get("camera"), dict) else {}
        a = vec(c.get("from"), (1.5, -6, 2)); b = vec(c.get("to"), a); look = V(vec(c.get("look"), (0, 0, 1.2)))
        cam.lens = num(c.get("lens"), 45, 24, 85)
        s.render.engine = "CYCLES"; s.cycles.samples = int(os.environ.get("SAMPLES", "10")); s.cycles.use_denoising = True
        s.cycles.max_bounces = 4; s.cycles.adaptive_threshold = .05; s.cycles.time_limit = 45; s.cycles.caustics_reflective = s.cycles.caustics_refractive = False; s.render.use_persistent_data = True
        s.render.resolution_x, s.render.resolution_y = 720, 1280
        s.render.resolution_percentage = int(os.environ.get("PCT", "100"))
        def frame(u, t):
            for life in people: life(t)
            for o, pos, q, keys, spin in moving:
                off = V((0, 0, 0))
                if keys:
                    off = keys[0][1] if u <= keys[0][0] else keys[-1][1]
                    for (u0, a0), (u1, a1) in zip(keys, keys[1:]):
                        if u0 <= u <= u1: off = a0.lerp(a1, ease((u - u0)/max(1e-6, u1 - u0)))
                o.location = pos + off
                if spin: o.rotation_mode = "QUATERNION"; o.rotation_quaternion = q @ Quaternion((0, 0, 1), spin*math.tau*u)
            co.location = lerp(a, b, ease(u)); co.location.z = max(.15, co.location.z)
            co.rotation_euler = (look - co.location).to_track_quat("-Z", "Y").to_euler()
        return frame

    class Helper:
        def __init__(self): self.cam, self.placed = None, False
        def place(self, name, night=False): self.placed = True; place(name if name in PLACES else "studio", bool(night), 1)
        def mat(self, kind, color=None): return mat(kind, color)
        def _add(self, kind, pos, size, m, rot=(0, 0, 0)): return put(kind, pos, size, m, rot)
        def box(self, pos, size, m, rot=(0, 0, 0)): return self._add("box", pos, size, m, rot)
        def cyl(self, pos, radius, height, m, rot=(0, 0, 0)): return self._add("cylinder", pos, (2*radius, 2*radius, height), m, rot)
        def sphere(self, pos, radius, m): return self._add("sphere", pos, (2*radius,)*3, m)
        def cone(self, pos, radius, height, m, rot=(0, 0, 0)): return self._add("cone", pos, (2*radius, 2*radius, height), m, rot)
        def torus(self, pos, diameter, thickness, m, rot=(0, 0, 0)): return self._add("torus", pos, (diameter, diameter, thickness), m, rot)
        def gear(self, pos, radius, width, m, rot=(0, 0, 0)): return self._add("gear", pos, (2*radius, 2*radius, width), m, rot)
        def pipe(self, points, radius, m): return shape("pipe", (2*radius, 0, 1), m, [list(p) for p in points])
        def model(self, asset_id, pos=(0, 0, 0), size=1):
            o = model({"asset": asset_id, "size": [size]})
            if o is not None: o.location = pos
            return o
        def person(self, sex="m", pos=(0, 0, 0), turn=0, action="idle_neutral_01"):
            self.people.append(person({"sex": sex, "pos": list(pos), "turn": turn, "action": action}, len(self.people)*3 + self.seed))
        def light(self, pos, energy, size=1, color=(1, 1, 1), look=(0, 0, 1)): area(pos, energy, size, color, look)
        def camera(self, start, end=None, look=(0, 0, 1.2), lens=45): self.cam = (V(start), V(end or start), V(look), lens)

    def setup():
        s = bpy.context.scene
        s.render.engine = "CYCLES"; s.cycles.samples = int(os.environ.get("SAMPLES", "10")); s.cycles.use_denoising = True
        s.cycles.max_bounces = 4; s.cycles.adaptive_threshold = .05; s.cycles.time_limit = 45; s.cycles.caustics_reflective = s.cycles.caustics_refractive = False; s.render.use_persistent_data = True
        s.render.resolution_x, s.render.resolution_y = 720, 1280
        s.render.resolution_percentage = int(os.environ.get("PCT", "100"))

    def alarm(*_): raise TimeoutError("sahne kodu cok uzun surdu")
    signal.signal(signal.SIGALRM, alarm)

    def build_code(i, code):
        bpy.ops.wm.read_factory_settings(use_empty=True); M.clear(); CLIPS.clear()
        k = Helper(); k.people = []; k.seed = i
        ns = {"bpy": bpy, "bmesh": bmesh, "math": math, "random": random.Random(i), "Vector": V, "Matrix": Matrix,
              "Euler": Euler, "Quaternion": Quaternion}
        signal.alarm(120)
        try:
            exec(code, ns)
            update = ns["build"](k)
            if not k.placed: k.place("studio")
        finally: signal.alarm(0)
        if k.cam is None: raise ValueError("k.camera cagrilmadi")
        a, b, look, lens = k.cam
        cam = bpy.data.cameras.new("cam"); co = obj(cam); bpy.context.scene.camera = co; cam.lens = num(lens, 45, 24, 85)
        setup()
        def frame(u, t):
            for life in k.people: life(t)
            if callable(update):
                signal.alarm(30)
                try: update(u, t)
                finally: signal.alarm(0)
            co.location = lerp(a, b, ease(u))
            co.rotation_euler = (look - co.location).to_track_quat("-Z", "Y").to_euler()
        return frame

    errors = {}
    def choose(i):
        """Calisan ilk surumu kur: yeni kod, eski kod, basit veri."""
        for key in ("code", "old_code"):
            code = scenes[i].get(key)
            if not isinstance(code, str): continue
            try:
                frame = build_code(i, code)
                for u in (0, .25, .5, .75, 1): frame(u, u*3)
                return frame
            except (Exception, SystemExit) as e:
                errors[str(i)] = repr(e)[:400]; print("Sahne", i, "kod hatasi:", errors[str(i)], flush=True)
                scenes[i].pop(key)
        return build(i)

    if os.environ.get("SINA"):
        for i in range(len(scenes)): choose(i)
        save(scenes); return

    out = os.environ.get("KLASOR", "kareler"); os.makedirs(out, exist_ok=True)
    _, dur, shots = video.timing()
    ends = [s for s, _ in shots[1:]] + [dur]
    frames = range(part, int(dur*video.FPS), n)
    if os.environ.get("ONIZLE"):
        frames = [int((s + (e - s)*float(os.environ["ONIZLE"]))*video.FPS) for (s, _), e in zip(shots, ends)]
    cur = None
    for f in frames:
        T = f/video.FPS; i = max(k for k in range(len(shots)) if T >= shots[k][0] - 1e-6)
        if i != cur: cur = i; update = choose(i)
        try: update(min(1, (T - shots[i][0])/(ends[i] - shots[i][0])), T - shots[i][0])
        except Exception as e: print("Sahne", i, "hareket hatasi", repr(e)[:200], flush=True)
        bpy.context.scene.render.filepath = os.path.abspath(f"{out}/f{f:04d}.png")
        bpy.ops.render.render(write_still=True); print("kare", f, flush=True)
    if os.environ.get("ONIZLE"):
        with open(f"{out}/hatalar.json", "w", encoding="utf-8") as fh: json.dump(errors, fh)

if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "plan": plan(args[0] if args and args[0] else None)
    elif cmd == "ses": ses()
    elif cmd == "onizle": onizle(args[0])
    elif cmd == "duzelt": duzelt()
    elif cmd == "sina": sina(args[0])
    elif cmd == "ciz": ciz(args[0], int(args[1]), int(args[2]))
    elif cmd == "montaj": load(); video.montaj()
    else: sys.exit("Bilinmeyen komut")
