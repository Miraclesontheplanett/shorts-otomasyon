"""Fizzlemind - Why does New York grow straight up? (Elisha Otis, 1854)
  python video.py ses | ciz <Avatars klasoru> <parca> <parca_sayisi> | montaj
Karakterler: Microsoft Rocketbox (MIT License, Copyright (c) Microsoft Corporation).
Kaynaklar: asme.org/topics-resources/content/elisha-graves-otis
           time.com/4700084/elevator-patent-history-otis-safety
           science.howstuffworks.com/science-vs-myth/everyday-myths/question730.htm"""
import sys, os, glob, math, random, subprocess, json, re, time, base64

FPS = 15
# [sahne] isaretinden sonraki sozler o sahnede okunur
SCRIPT = """
[gokdelen] Why does New York shoot straight into the sky?
[emir] It started with a man who said: cut my rope!
[salon] Eighteen fifty four. A crowd is staring up.
[platform] Elisha Otis stands high above them, on an open platform.
[fabrika] Two years earlier, his problem was simple.
[yuk] At a bed factory, heavy machines had to go upstairs.
[kopma] But if the rope broke, everything fell.
[yay] So he took an old wagon spring. Pulled tight by the rope, it stays bent.
[yayacik] Cut the rope, and it snaps open, straight into iron teeth.
[yalniz] Clever. But nobody was buying.
[fuar] So he bet his own life on it.
[balta] The axe swings. The rope snaps!
[saskin] People gasp.
[durdu] The platform drops, and stops.
[siparis] Suddenly, everyone wanted one.
[magaza] Three years later, a New York store carried passengers in his elevator.
[sehir] Now people could work higher than stairs allowed, and the city shot upward.
[regulator] Today, if an elevator runs too fast, a spinning governor trips,
[fren] and steel wedges bite the rails.
[final] So look up next time. Those towers began with one cut rope.
"""
STYLE = ("energetic, warm storyteller hooking one friend; brisk pace, short pauses, rising suspense, "
         "excited at the rope cut, confident ending")
LABELS = {"salon": "NEW YORK  1854", "fabrika": "1852  BED FACTORY", "yay": "LEAF SPRING", "yayacik": "RATCHET TEETH LOCK",
          "magaza": "1857  FIRST PASSENGER ELEVATOR", "regulator": "SPEED GOVERNOR", "fren": "SAFETY WEDGES"}

def parse():
    words, shots = [], []
    for part in re.split(r"(?=\[)", SCRIPT.strip()):
        if not part.strip(): continue
        name, text = part[1:].split("]", 1)
        shots.append((name, len(words))); words += text.split()
    return words, shots

def timing():
    d = json.load(open("zaman.json"))
    _, shots = parse()
    st = [(0.0 if i == 0 else max(0, d["times"][k] - 0.12), n) for i, (n, k) in enumerate(shots)]
    return d["times"], d["dur"], st

def tts(text=None, style=None, voice="Achird", out="ham.wav", tries=4):
    import urllib.request, urllib.error
    body = {"model": "gemini-3.8-flash-tts",
            "input": [{"type": "user_input", "content": [{"type": "text", "text": text or " ".join(parse()[0]),
                       "annotations": [{"type": "speech_metadata", "style": style or STYLE}]}]}],
            "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": voice}]}}
    for attempt in range(tries):
        try:
            req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/interactions", json.dumps(body).encode(),
                                         {"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"})
            reply = json.load(urllib.request.urlopen(req, timeout=300))
            data = [c["data"] for st in reply.get("steps", []) if st.get("type") == "model_output"
                    for c in st.get("content", []) if c.get("type") == "audio"][0]
            open(out, "wb").write(base64.b64decode(data)); return True
        except urllib.error.HTTPError as e:
            print("Ses hatasi", e.code, e.read().decode()[:800], flush=True)
        except Exception as e:
            print("Ses hatasi", repr(e), flush=True)
        time.sleep(60)
    if out == "ham.wav": sys.exit("Ses uretilemedi")
    return False

def kalabalik():
    """Ugultu ve saskinlik sesi (olmazsa video onsuz devam eder)."""
    for i, voice in enumerate(("Charon", "Aoede", "Puck")):
        time.sleep(25)
        tts("Look at that. Is he serious? What is he doing up there? That rope will snap. I cannot watch. <gasp> Oh!",
            "a nervous spectator in a crowd, muttering to a neighbour, then gasping in shock", voice, f"kalabalik{i}.wav", 2)

def ses():
    if not os.path.exists("ham.wav"): tts()
    def length(f): return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]))
    # bastaki/uzun sessizlikleri kisalt, tempoyu hedef sureye gore hafif hizlandir
    cut = "silenceremove=start_periods=1:start_threshold=-42dB:stop_periods=-1:stop_duration=0.35:stop_threshold=-42dB"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "ham.wav", "-af", cut, "kes.wav"], check=True)
    tempo = min(1.15, max(1.0, length("kes.wav")/58))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "kes.wav", "-af", f"atempo={tempo:.3f}", "ses.wav"], check=True)
    align()
    d = json.load(open("zaman.json"))
    words, shots = parse()
    k = dict(shots)["saskin"]                                   # "snaps!" sonrasi agir cekim icin durak
    at = max(0.0, d["times"][k] - 0.12); gap = 1.2
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "ses.wav", "-filter_complex",
        f"[0]atrim=0:{at},asetpts=N/SR/TB[a];anullsrc=r=24000:cl=mono,atrim=0:{gap}[b];[0]atrim={at},asetpts=N/SR/TB[c];[a][b][c]concat=n=3:v=0:a=1",
        "ses2.wav"], check=True)
    os.replace("ses2.wav", "ses.wav")
    d["times"] = [t + gap if i >= k else t for i, t in enumerate(d["times"])]; d["dur"] += gap
    json.dump(d, open("zaman.json", "w"))
    kalabalik()

def align():
    import difflib, numpy as np, soundfile as sf, sherpa_onnx
    d = glob.glob("sherpa-onnx-zipformer-en-*/")[0]
    g = lambda p: sorted(glob.glob(d + p))[0]
    rec = sherpa_onnx.OfflineRecognizer.from_transducer(encoder=g("encoder*[!8].onnx"), decoder=g("decoder*[!8].onnx"),
                                                        joiner=g("joiner*[!8].onnx"), tokens=d + "tokens.txt")
    a, sr = sf.read("ses.wav", dtype="float32")
    st = rec.create_stream(); st.accept_waveform(sr, a); rec.decode_stream(st)
    heard = []
    for tok, t in zip(st.result.tokens, st.result.timestamps):
        if tok.startswith((" ", "\u2581")) or not heard: heard.append([tok.strip(" \u2581"), t])
        else: heard[-1][0] += tok
    words, _ = parse()
    norm = lambda w: re.sub(r"[^a-z]", "", w.lower())
    times = [None]*len(words)
    sm = difflib.SequenceMatcher(a=[norm(w) for w in words], b=[norm(w) for w, _ in heard], autojunk=False)
    for i, j, n in sm.get_matching_blocks():
        for k in range(n): times[i + k] = heard[j + k][1]
    dur = len(a)/sr
    found = sum(t is not None for t in times)
    print("Eslesen kelime:", found, "/", len(words), "Sure:", round(dur, 1))
    if found < 0.6*len(words): sys.exit("Ses metinle eslesmedi")
    known = [(i, t) for i, t in enumerate(times) if t is not None]
    xs = [-1] + [i for i, _ in known] + [len(words)]
    ys = [0.0] + [t for _, t in known] + [dur]
    times = [float(np.interp(i, xs, ys)) for i in range(len(words))]
    json.dump({"times": times, "dur": dur + 0.6}, open("zaman.json", "w"))

def doku():
    """Poly Haven (CC0) foto dokulari; bulunamayan olursa kodla uretilen malzeme kullanilir."""
    import urllib.request
    def get(url):
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "fizzlemind-shorts"}), timeout=120).read()
    os.makedirs("doku", exist_ok=True)
    want = {"ahsap": ("textures", ["wood_table_001", "brown_planks_03", "wood_planks"], "wood"),
            "zemin": ("textures", ["wood_floor_deck", "old_wood_floor", "laminate_floor_02"], "floor"),
            "tugla": ("textures", ["red_brick_03", "brick_wall_001", "red_brick"], "brick"),
            "beton": ("textures", ["concrete_wall_008", "concrete_floor_02"], "concrete"),
            "yol": ("textures", ["asphalt_02", "asphalt_04"], "asphalt"),
            "gok.hdr": ("hdris", ["kloofendal_48d_partly_cloudy_puresky", "evening_road_01_puresky"], "skies"),
            "ic.hdr": ("hdris", ["brown_photostudio_02", "studio_small_08"], "indoor")}
    for key, (kind, ids, cat) in want.items():
        try:
            allids = json.loads(get(f"https://api.polyhaven.com/assets?t={kind}&c={cat}"))
        except Exception as e:
            print("Liste alinamadi", key, e); allids = {}
        for aid in [i for i in ids if i in allids] + sorted(allids)[:3] + ids:
            try:
                files = json.loads(get(f"https://api.polyhaven.com/files/{aid}"))
                if kind == "hdris":
                    open(f"doku/{key}", "wb").write(get(files["hdri"]["1k"]["hdr"]["url"]))
                else:
                    for src, suf in (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough")):
                        open(f"doku/{key}_{suf}.jpg", "wb").write(get(files[src]["1k"]["jpg"]["url"]))
                print("Doku:", key, aid); break
            except Exception as e:
                print("Doku alinamadi", key, aid, e)

def muzik(dur, st):
    import numpy as np, wave
    SR = 44100; out = np.zeros(int(SR*dur)); rnd = np.random.default_rng(5)
    at = {n: t for t, n in st}
    def hz(m): return 440*2**((m - 69)/12)
    def add(t0, x):
        i = int(t0*SR); n = min(len(x), len(out) - i)
        if n > 0: out[i:i+n] += x[:n]
    def tone(m, d, vol):
        t = np.arange(int(d*SR))/SR
        x = sum(np.sin(2*np.pi*hz(m)*k*t*p)/k**2 for k in (1, 2, 3) for p in (0.998, 1.002))
        return x*vol*np.minimum(1, t/0.5)*np.minimum(1, (d - t)/0.5)
    def hit(m, vol, d=0.5):
        t = np.arange(int(d*SR))/SR
        return vol*np.sin(2*np.pi*hz(m)*t)*np.exp(-t*9)*np.minimum(1, t/0.005)
    def noise(d, vol, rise):
        t = np.arange(int(d*SR))/SR; x = np.convolve(rnd.uniform(-1, 1, len(t)), np.ones(12)/12, "same")
        return x*vol*((t/d)**3 if rise else np.exp(-t*18))
    def section(a, b, chords, vol, step, m, v0, v1):
        t, i = a, 0
        while t < b:
            d = min(2.4, b - t)
            for n in chords[i % len(chords)]: add(t, tone(n, d + 0.4, vol))
            t += 2.4; i += 1
        t = a
        while t < b:
            add(t, hit(m, v0 + (v1 - v0)*(t - a)/max(0.1, b - a))); t += step
    Am, F, C, G, E = (45, 57, 60, 64), (41, 57, 60, 65), (48, 55, 60, 64), (43, 55, 59, 62), (40, 56, 59, 64)
    snap = at["balta"] + 1.4
    section(0, at["fabrika"], [Am, F, C, G], 0.028, 0.5, 57, 0.08, 0.10)
    section(at["fabrika"], at["fuar"], [Am, F, C, G], 0.025, 0.5, 45, 0.07, 0.11)
    section(at["fuar"], snap, [F, E], 0.032, 0.25, 45, 0.08, 0.24)
    section(at["siparis"], dur, [C, G, Am, F], 0.032, 0.4, 48, 0.09, 0.09)
    for t, n in st[1:]:
        add(t - 0.22, noise(0.22, 0.10, True))                    # gecis hissi
    def metal(f0, vol, d=1.2):
        t = np.arange(int(d*SR))/SR
        return vol*sum(np.sin(2*np.pi*f0*k*t)*np.exp(-t*(4 + 3*i)) for i, k in enumerate((1, 2.76, 5.4, 8.93)))/2
    def creak(vol, d):
        t = np.arange(int(d*SR))/SR
        ph = np.cumsum(38 + 22*np.sin(2*np.pi*1.3*t) + rnd.uniform(-9, 9, len(t)))/SR
        x = np.diff(np.floor(ph), prepend=0)
        x = np.convolve(x, np.sin(2*np.pi*520*np.arange(400)/SR)*np.exp(-np.arange(400)/90), "same")
        return vol*x*np.sin(np.pi*t/d)
    for n in ("emir", "platform", "fuar", "yay"): add(at[n] + 0.2, creak(0.22, 1.6))
    add(snap, noise(0.5, 0.9, False)); add(snap, hit(28, 0.5, 1.6)); add(snap, metal(410, 0.35))   # ip kopar
    add(at["durdu"] + 1.0, metal(230, 0.45)); add(at["yayacik"] + 1.2, metal(520, 0.35)); add(at["fren"] + 0.8, metal(310, 0.3))
    add(at["durdu"] + 1.0, noise(0.3, 0.6, False)); add(at["durdu"] + 1.0, hit(33, 0.5, 1.4))
    add(at["yayacik"] + 1.2, hit(93, 0.18, 0.4)); add(at["fren"] + 0.9, noise(0.7, 0.35, False))
    out *= np.minimum(1, (dur - np.arange(len(out))/SR)/1.5)
    out /= max(1.0, np.abs(out).max()/0.8)
    with wave.open("muzik.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out*32767).astype(np.int16).tobytes())

def montaj():
    times, dur, st = timing()
    words, _ = parse()
    def ts(x): return f"0:{int(x//60):02d}:{x%60:05.2f}"
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        if len(cur) == 3 or w[-1] in ".,!?:": chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    ev = []
    for n, c in enumerate(chunks):
        a = times[c[0]]; nxt = times[chunks[n+1][0]] if n + 1 < len(chunks) else dur
        ev.append(f"Dialogue: 0,{ts(a)},{ts(min(nxt, times[c[-1]] + 0.9))},A,,0,0,0,,{{\\fscx85\\fscy85\\t(0,110,\\fscx100\\fscy100)}}{' '.join(words[i] for i in c).upper()}")
    for i, (t, name) in enumerate(st):
        if name in LABELS:
            end = st[i+1][0] if i + 1 < len(st) else dur
            ev.append(f"Dialogue: 0,{ts(t+0.15)},{ts(end)},B,,0,0,0,,{{\\fad(150,100)}}{LABELS[name]}")
    kapak = "WHY SO TALL?"                       # ilk saniyede gorunen kapak yazisi
    if os.path.exists("yayin.json"):
        with open("yayin.json", encoding="utf-8") as f: kapak = json.load(f).get("kapak", "")
    kapak = kapak.replace("{", "").replace("}", "").replace("\n", " ").upper()
    if kapak: ev.append(f"Dialogue: 1,{ts(0)},{ts(1.3)},C,,0,0,0,,{{\\fad(0,200)}}{kapak}")
    open("alt.ass", "w").write(
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 720\nPlayResY: 1280\n\n[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,Bold,BorderStyle,Outline,Alignment,MarginL,MarginR,MarginV\n"
        "Style: A,DejaVu Sans,52,&H0040D1FF,&H00000000,-1,1,5,2,40,40,270\n"
        "Style: B,DejaVu Sans,34,&H00FFFFFF,&H90000000,-1,3,8,8,30,30,120\n"
        "Style: C,DejaVu Sans,76,&H00FFFFFF,&H00000000,-1,1,7,8,50,50,250\n\n[Events]\n"
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n" + "\n".join(ev))
    muzik(dur, st)
    at = {n: t for t, n in st}
    ek, filt, adlar = [], [], []
    trim = "silenceremove=start_periods=1:start_threshold=-42dB,aresample=48000"
    for i in range(3):
        if not os.path.exists(f"kalabalik{i}.wav"): continue
        for kind, start, vol in (("ugultu", 0, 0.10), ("saskin", at["saskin"] - 0.25, 0.75)):
            ix = 3 + len(adlar)
            ek += ["-i", f"kalabalik{i}.wav"]
            if kind == "ugultu":
                a, b = at["salon"], at["fabrika"]
                f = f"[{ix}:a]{trim},atrim=0:{b-a},lowpass=f=2200,aecho=0.8:0.7:45|90:0.4|0.3,volume={vol},adelay={int((a + i*0.4)*1000)}:all=1"
            else:                                                    # kaydin sonu: nefes kesilmesi
                f = (f"[{ix}:a]aresample=48000,areverse,silenceremove=start_periods=1:start_threshold=-42dB,atrim=0:1.3,areverse,"
                     f"aecho=0.8:0.7:40:0.35,volume={vol},adelay={int((start + i*0.07)*1000)}:all=1")
            filt.append(f + f"[k{ix}];"); adlar.append(f"[k{ix}]")
    karisim = ("".join(filt) + "[s][d]" + "".join(adlar) + f"amix=inputs={2 + len(adlar)}:duration=first:normalize=0,alimiter=limit=0.95[a]")
    subprocess.run(["ffmpeg", "-y", "-framerate", str(FPS), "-i", "kareler/f%04d.png", "-i", "ses.wav", "-i", "muzik.wav", *ek,
        "-filter_complex", "[0:v]ass=alt.ass,fps=30,format=yuv420p[v];"
        "[1:a]aresample=48000,apad=pad_dur=1,asplit=2[s][k];[2:a]aresample=48000,volume=0.85[m];"
        "[m][k]sidechaincompress=threshold=0.03:ratio=4:attack=20:release=350[d];" + karisim,
        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "19", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "deneme.mp4"], check=True)

# ---------------- sahne yardimcilari ----------------
def ciz(avatars, part, n):
    import bpy
    from mathutils import Vector, Matrix, Euler, Quaternion
    V = Vector
    NOW = [0.0]
    CROWD = []
    S = {}
    M = {}

    TEX = {"ahsap": ("ahsap", 0.9), "ahsap2": ("ahsap", 0.9), "ahsap_zemin": ("zemin", 0.55), "beton": ("beton", 0.4), "yol": ("yol", 0.25)}
    DOKU = os.path.abspath("doku")

    def photo(name, key, size, tint=(1, 1, 1)):
        if not os.path.exists(f"{DOKU}/{key}_diff.jpg"): return None
        m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (size, size, size)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        def tex(suffix, noncolor):
            p = f"{DOKU}/{key}_{suffix}.jpg"
            if not os.path.exists(p): return None
            t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(p, check_existing=True)
            t.projection = "BOX"; t.projection_blend = 0.2
            if noncolor: t.image.colorspace_settings.name = "Non-Color"
            nt.links.new(mp.outputs["Vector"], t.inputs["Vector"]); return t
        d = tex("diff", False)
        if name == "ahsap2":
            mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 1
            nt.links.new(d.outputs["Color"], mx.inputs["A"]); mx.inputs["B"].default_value = (0.45, 0.4, 0.38, 1)
            nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
        else: nt.links.new(d.outputs["Color"], b.inputs["Base Color"])
        t = tex("rough", True)
        if t: nt.links.new(t.outputs["Color"], b.inputs["Roughness"])
        t = tex("nor", True)
        if t:
            nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 0.8
            nt.links.new(t.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
        return m

    def mat(name, color, metal=0.0, rough=0.5, bump=0.0, scale=8, emit=0.0, var=0.0):
        if name in M: return M[name]
        if name in TEX:
            m = photo(name, *TEX[name])
            if m: M[name] = m; return m
        m = bpy.data.materials.new(name); m.use_nodes = True
        nt = m.node_tree; b = nt.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*color, 1)
        b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
        if emit:
            b.inputs["Emission Color"].default_value = (*color, 1); b.inputs["Emission Strength"].default_value = emit
        if name.startswith(("demir", "celik", "pirinc", "yaycelik")):     # yuzeyde asinma
            n2 = nt.nodes.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 7; n2.inputs["Detail"].default_value = 12
            mr = nt.nodes.new("ShaderNodeMapRange")
            mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.35, 0.65
            mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = rough*0.6, min(1, rough*1.7)
            tc2 = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc2.outputs["Object"], n2.inputs["Vector"])
            nt.links.new(n2.outputs["Fac"], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])
        if bump or var:
            tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (0.35, 2.5, 2.5) if name.startswith("ahsap") else (1, 1, 1)
            nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 8
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
            if bump:
                bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.05
                nt.links.new(nz.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
            if var:
                rp = nt.nodes.new("ShaderNodeValToRGB"); e = rp.color_ramp.elements
                e[0].position, e[1].position = 0.35, 0.65
                e[0].color = (*[c*(1-var) for c in color], 1); e[1].color = (*[min(1, c*(1+var)) for c in color], 1)
                nt.links.new(nz.outputs["Fac"], rp.inputs["Fac"]); nt.links.new(rp.outputs["Color"], b.inputs["Base Color"])
        M[name] = m
        return m

    wood = lambda: mat("ahsap", (0.22, 0.10, 0.035), rough=0.45, bump=0.2, scale=22, var=0.5)
    wood2 = lambda: mat("ahsap2", (0.09, 0.04, 0.016), rough=0.4, bump=0.15, scale=18, var=0.4)
    iron = lambda: mat("demir", (0.06, 0.065, 0.07), 1.0, 0.42, bump=0.1, scale=30)
    steel = lambda: mat("celik", (0.55, 0.56, 0.58), 1.0, 0.3, bump=0.04, scale=60)
    brass = lambda: mat("pirinc", (0.75, 0.52, 0.18), 1.0, 0.28)
    hemp = lambda: mat("kendir", (0.40, 0.27, 0.11), rough=0.85, bump=0.5, scale=90)
    stone = lambda: mat("beton", (0.17, 0.165, 0.155), rough=0.9, bump=0.6, scale=5)
    black = lambda: mat("siyah", (0.012, 0.012, 0.014), rough=0.5)

    def sc(): return bpy.context.scene

    def obj(name, data):
        o = bpy.data.objects.new(name, data); sc().collection.objects.link(o); return o

    def box(c, s, m, bevel=0.008, rot=None):
        x, y, z = (v/2 for v in s)
        v = [(i*x, j*y, k*z) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
        f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        me = bpy.data.meshes.new("k"); me.from_pydata(v, [], f); me.materials.append(m)
        o = obj("k", me); o.location = c
        if rot: o.rotation_euler = rot
        if bevel:
            md = o.modifiers.new("b", "BEVEL"); md.width = bevel; md.segments = 2
        return o

    def tube(pts, r, m):
        cu = bpy.data.curves.new("c", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 2
        sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
        for p, co in zip(sp.points, pts): p.co = (*co, 1)
        cu.use_fill_caps = True; cu.materials.append(m)
        return obj("c", cu)

    def setpts(o, pts):
        for p, co in zip(o.data.splines[0].points, pts): p.co = (*co, 1)

    def rope(x, y, z0, z1, r=0.014, m=None, turns=11):
        """Bukumlu 3 telli halat; z0 alt, z1 ust."""
        out, N = [], max(8, int((z1 - z0)*90))
        for k in range(3):
            pts = []
            for i in range(N + 1):
                z = z0 + (z1 - z0)*i/N; a = z*turns*2*math.pi/1.5 + k*2*math.pi/3
                pts.append((x + r*0.6*math.cos(a), y + r*0.6*math.sin(a), z))
            out.append(tube(pts, r*0.62, m or hemp()))
        return out

    def group(objs, name="g"):
        e = obj(name, None)
        for o in objs:
            if o.parent is None: o.parent = e
        return e

    def look(o, target):
        o.rotation_euler = (V(target) - o.location).to_track_quat("-Z", "Y").to_euler()

    def area(loc, energy, size, color, target=(0, 0, 1.2)):
        l = bpy.data.lights.new("a", "AREA"); l.energy = energy; l.size = size; l.color = color
        o = obj("a", l); o.location = loc; look(o, target); return o

    def shoot(pos, target, lens, fstop=2.2):
        T = NOW[0]
        pos = (pos[0] + 0.012*math.sin(T*2.3), pos[1], pos[2] + 0.009*math.sin(T*3.1))
        cam = sc().camera; cam.location = pos; look(cam, target); cam.data.lens = lens
        cam.data.dof.focus_distance = (V(target) - V(pos)).length; cam.data.dof.aperture_fstop = fstop

    def lerp(a, b, t): return tuple(a[i] + (b[i] - a[i])*t for i in range(3))
    def ease(t): t = min(1.0, max(0.0, t)); return t*t*(3 - 2*t)

    # ---------------- insanlar ----------------
    POSES = {
        "dur":    {"L": ((0.16, 0, -1), (0.08, -0.1, -1)), "R": ((0.16, 0, -1), (0.08, -0.1, -1))},
        "emret":  {"L": ((0.16, 0, -1), (0.08, -0.1, -1)), "R": ((0.5, -0.45, 0.25), (0.2, -0.5, 0.85))},
        "saskin": {"L": ((0.75, -0.15, -0.62), (0.55, -0.55, 0.45)), "R": ((0.75, -0.15, -0.62), (0.55, -0.55, 0.45))},
        "korku":  {"L": ((0.25, -0.5, -0.75), (-0.35, -0.35, 0.9)), "R": ((0.25, -0.5, -0.75), (-0.35, -0.35, 0.9))},
        "is":     {"L": ((0.2, -0.45, -0.85), (-0.1, -1, -0.05)), "R": ((0.2, -0.45, -0.85), (-0.1, -1, -0.05))},
    }

    CLIPS = {}
    def rest(arm):
        """Her kemigin ustune gore dinlenme donusu."""
        return {x.name: ((x.parent.matrix_local.inverted() @ x.matrix_local) if x.parent else x.matrix_local).to_quaternion()
                for x in arm.data.bones}

    def clip(arm, isim):
        """Hareket kaydini (Rocketbox) bir kez yukler: {kemik: {tur: [egriler]}}, uzunluk, dinlenme pozu."""
        if isim not in CLIPS:
            p = os.path.join(os.path.dirname(os.path.abspath(avatars)), "Animations", "all_animations_max_motextr_static", isim + ".max.fbx")
            if not os.path.exists(p): sys.exit("Hareket yok: " + p)
            before = set(bpy.data.objects)
            bpy.ops.wm.fbx_import(filepath=p)
            new = [o for o in bpy.data.objects if o not in before]
            src = next(o for o in new if o.type == "ARMATURE")
            act = src.animation_data.action
            bones = {}
            for l in act.layers:
                for st in l.strips:
                    for bag in st.channelbags:
                        for fc in bag.fcurves:
                            if not fc.data_path.startswith('pose.bones["'): continue
                            bone_name = fc.data_path.split('"')[1]; kind = fc.data_path.rsplit(".", 1)[1]
                            bones.setdefault(bone_name, {}).setdefault(kind, {})[fc.array_index] = fc
            CLIPS[isim] = (bones, act.frame_range[1] - act.frame_range[0], act.frame_range[0], rest(src))
            for o in new: bpy.data.objects.remove(o)
        return CLIPS[isim]

    def apply(arm, isim, frame, own):
        """Kaydin o karesini, dinlenme pozu farkini duzelterek karaktere uygular."""
        bones, length, first, src = clip(arm, isim)
        x = frame % (2*length); x = first + (x if x <= length else 2*length - x)      # ileri-geri: dikissiz dongu
        for name, kinds in bones.items():
            pb = arm.pose.bones.get(name)
            if pb is None or name not in own: continue
            q = None
            if "rotation_quaternion" in kinds:
                q = Quaternion([kinds["rotation_quaternion"][i].evaluate(x) for i in range(4)]).normalized()
            elif "rotation_euler" in kinds:
                q = Euler([kinds["rotation_euler"][i].evaluate(x) for i in range(3)]).to_quaternion()
            if q is not None:
                pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = own[name].inverted() @ src[name] @ q
            if "location" in kinds and name.endswith("Pelvis"):
                pb.location = [kinds["location"][i].evaluate(x) for i in range(3)]

    def person(name, pose="dur", pos=(0, 0, 0), turn=0.0, hat=False, face=None, height=1.76, anim="idle_neutral_01"):
        folder = glob.glob(os.path.join(avatars, "*", name))[0]
        before = set(bpy.data.objects)
        bpy.ops.wm.fbx_import(filepath=os.path.join(folder, "Export", name + "_facial.fbx"))
        new = [o for o in bpy.data.objects if o not in before]
        arm = next(o for o in new if o.type == "ARMATURE"); meshes = [o for o in new if o.type == "MESH"]
        tex = {os.path.basename(p).lower(): p for p in glob.glob(os.path.join(folder, "Textures", "*"))}
        for me in meshes:
            for m in me.data.materials:
                if not m: continue
                low = m.name.lower()
                kind = "head" if "head" in low else "opacity" if "opacity" in low else "body"
                m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
                out = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
                nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
                def img(suffix, noncolor=False):
                    p = next((v for k, v in tex.items() if k.endswith(f"{kind}_{suffix}.tga")), None)
                    if not p: return None
                    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(p, check_existing=True)
                    if noncolor: t.image.colorspace_settings.name = "Non-Color"
                    return t
                c = img("color")
                if not c: sys.exit(f"Doku bulunamadi: {m.name}")
                nt.links.new(c.outputs["Color"], b.inputs["Base Color"])
                if kind == "opacity": nt.links.new(c.outputs["Alpha"], b.inputs["Alpha"])
                b.inputs["Roughness"].default_value = 0.62 if kind == "body" else 0.48
                if kind == "head":
                    b.inputs["Subsurface Weight"].default_value = 0.25
                    b.inputs["Subsurface Scale"].default_value = 0.012
                sp = img("specular", True)
                if sp: nt.links.new(sp.outputs["Color"], b.inputs["Specular IOR Level"])
                t = img("normal", True)
                if t:
                    nm = nt.nodes.new("ShaderNodeNormalMap")
                    nt.links.new(t.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])

        def upd(): bpy.context.view_layer.update()
        def bone(suf):
            for pb in arm.pose.bones:
                if pb.name.lower().endswith(suf.lower()): return pb
            sys.exit("Kemik yok: " + suf)
        def aim(a, child, d):
            upd(); pb = bone(a); mw = arm.matrix_world; head = mw @ pb.head
            q = (mw @ bone(child).head - head).normalized().rotation_difference(V(d).normalized())
            T = Matrix.Translation(head)
            pb.matrix = mw.inverted() @ T @ q.to_matrix().to_4x4() @ T.inverted() @ mw @ pb.matrix
            upd()
        g = "f_" if "Female" in name else "m_"
        off = (len(bpy.data.objects)*37) % 211
        own = rest(arm)
        bpy.context.view_layer.update()
        rest_z = [(me.matrix_world @ v.co).z for me in meshes for v in me.data.vertices]
        tall = max(rest_z) - min(rest_z)
        apply(arm, g + anim, off, own)
        arms = {"emret": ("R",), "korku": ("L", "R")}.get(pose, ())        # ozel kol hareketi
        def override(k=1.0):
            upd(); mid = (arm.matrix_world @ bone("Pelvis").head).x
            for side in arms:
                sgn = 1 if (arm.matrix_world @ bone(f"{side} UpperArm").head).x > mid else -1
                up, fore = POSES[pose][side]
                turned = arm.parent.matrix_world.to_quaternion() if arm.parent else None
                for a, c, d in ((f"{side} UpperArm", f"{side} Forearm", up), (f"{side} Forearm", f"{side} Hand", fore)):
                    v = V((sgn*d[0], d[1], d[2]))
                    aim(a, c, turned @ v if turned else v)

        def set_face(**v):
            for me in meshes:
                if not me.data.shape_keys: continue
                for kb in me.data.shape_keys.key_blocks:
                    low = kb.name.lower()
                    if low.startswith("ak_"):
                        kb.value = next((val for k, val in v.items() if k in low), 0.0)
        set_face(**(face or {}))

        def bounds():
            upd(); dg = bpy.context.evaluated_depsgraph_get(); pts = []
            for me in meshes:
                ev = me.evaluated_get(dg); m = ev.to_mesh()
                pts += [ev.matrix_world @ v.co for v in m.vertices]; ev.to_mesh_clear()
            return [V([f(p[i] for p in pts) for i in range(3)]) for f in (min, max)]
        roots = [o for o in new if o.parent is None]
        k = height/tall
        for o in roots: o.matrix_world = Matrix.Scale(k, 4) @ o.matrix_world
        lo, hi = bounds()
        hc = arm.matrix_world @ bone("Head").head
        shift = Matrix.Translation((-hc.x, -hc.y, -lo.z))
        for o in roots: o.matrix_world = shift @ o.matrix_world
        override()
        upd()
        head_bone = bone("Head")
        head_rest = arm.matrix_world @ head_bone.bone.matrix_local
        extra = []
        if hat:
            top = head_rest.translation.z + 0.205
            hx, hy = head_rest.translation.x, head_rest.translation.y
            for r, h, z, m in ((0.17, 0.014, top - 0.025, black()), (0.108, 0.19, top + 0.065, black()),
                               (0.111, 0.035, top + 0.0, wood2())):
                extra.append(cyl((hx, hy - 0.015, z), r, h, m))
        upd()
        hatgroup = group(extra, "sapka") if extra else None
        root = group(roots + ([hatgroup] if hatgroup else []), "kisi")
        arm_local = arm.matrix_world.copy()
        head0 = head_rest.inverted()
        if hatgroup: upd(); hatgroup.matrix_basis = arm_local @ head_bone.matrix @ head0
        root.location = pos; root.rotation_euler.z = turn
        seed = len(bpy.data.objects)
        state = {"anim": anim}
        def life(t, talk=False, anim=None, **expr):
            apply(arm, g + (anim or state["anim"]), off + t*30, own)
            if arms: override()
            if hatgroup:
                upd(); hatgroup.matrix_basis = arm_local @ head_bone.matrix @ head0
            bl = max(0.0, 1 - abs(((t + seed*0.37) % 2.9) - 1.4)/0.09)          # goz kirpma
            set_face(**dict(expr, eyeblink=bl))
            for me in meshes:
                if not me.data.shape_keys: continue
                for kb in me.data.shape_keys.key_blocks:
                    low = kb.name.lower()
                    if low.startswith("aa_vi"):
                        pick = ("_10_aa", "_13_o", "_11_e", "_01_pp", "_14_u")[int(t*8) % 5]
                        kb.value = (0.75*abs(math.sin(t*8*math.pi)) + 0.15) if talk and low.endswith(pick) else 0.0
        return {"life": life, "root": root, "face": set_face, "meshes": meshes, "all": new + extra, "arm": arm}

    def cyl(c, r, h, m, seg=32, rot=None):
        v = [(r*math.cos(i*2*math.pi/seg), r*math.sin(i*2*math.pi/seg), z) for z in (-h/2, h/2) for i in range(seg)]
        f = [(i, (i+1) % seg, (i+1) % seg + seg, i + seg) for i in range(seg)]
        f += [tuple(range(seg))[::-1], tuple(range(seg, 2*seg))]
        me = bpy.data.meshes.new("s"); me.from_pydata(v, [], f); me.materials.append(m)
        o = obj("s", me); o.location = c
        if rot: o.rotation_euler = rot
        md = o.modifiers.new("b", "BEVEL"); md.width = 0.004; md.limit_method = "ANGLE"
        return o

    def bake(p, n=20):
        """Kisinin hareketinden n adet ag cikarir (kalabalik icin ucuz kopyalar)."""
        parts = [o for o in p["all"] if o.type == "MESH"]
        frames = []
        for k in range(n):
            p["life"](k*0.15, **p["yuz"])
            bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
            inv = p["root"].matrix_world.inverted()
            baked = []
            for o in parts:
                me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
                me.transform(inv @ o.matrix_world); baked.append(me)
            frames.append(baked)
        for o in p["all"] + [p["root"]]: bpy.data.objects.remove(o)
        return frames

    def crowd(spots, gasp=False, mood=None):
        rnd = random.Random(7)
        kinds = [("Business_Male_02", True, "idle_look_around_01"), ("Business_Female_01", False, "gestic_listen_excited_01"),
                 ("Business_Male_03", True, "gestic_talk_neutral_01"), ("Business_Female_02", False, "idle_nervous_01"),
                 ("Business_Male_07", True, "idle_neutral_01"), ("Business_Male_04", True, "idle_breathe_01"),
                 ("Business_Male_05", False, "idle_look_around_02"), ("Business_Male_06", True, "idle_nervous_02")]
        face = dict(jawopen=0.6, eyewide=1.0, browinnerup=1.0) if gasp else {}
        baked = []
        for i, (nm, h, an) in enumerate(kinds):
            if mood == "alkis": an = "claphands_01" if i % 3 else "cheer_01"
            if gasp: an = "gestic_listen_excited_01" if i % 2 else an
            p = person(nm, "korku" if gasp and i % 2 else "dur", hat=h, anim=an); p["yuz"] = face
            baked.append(bake(p))
        out = []
        for i, (x, y) in enumerate(spots):
            turn = math.atan2(x, -y)*-1 + math.pi + rnd.uniform(-0.25, 0.25)
            frames = baked[(i*3) % len(baked)]
            kids = [obj("kopya", me) for me in frames[0]]
            e = group(kids, "kalabalik")
            e.location = (x, y, 0); e.rotation_euler.z = turn; e.scale = (rnd.uniform(0.92, 1.05),)*3
            CROWD.append((e, kids, frames, rnd.randrange(40)))
            out.append(e)
        return out

    # ---------------- mekanlar ----------------
    def reset(world=(0.02, 0.022, 0.03)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        M.clear(); CROWD.clear(); CLIPS.clear()
        s = sc()
        cam = obj("cam", bpy.data.cameras.new("cam")); s.camera = cam; cam.data.dof.use_dof = True
        w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True
        w.node_tree.nodes["Background"].inputs["Color"].default_value = (*world, 1)
        s.render.engine = "CYCLES"
        s.cycles.samples = int(os.environ.get("SAMPLES", "10")); s.cycles.use_denoising = True
        s.cycles.max_bounces = 6; s.cycles.caustics_reflective = s.cycles.caustics_refractive = False
        s.render.resolution_x, s.render.resolution_y = 720, 1280
        s.render.resolution_percentage = int(os.environ.get("PCT", "100"))
        s.render.use_persistent_data = True

    def gokyuzu(file, strength, turn=0.0):
        p = f"{DOKU}/{file}"
        if not os.path.exists(p): return False
        nt = sc().world.node_tree
        t = nt.nodes.new("ShaderNodeTexEnvironment"); t.image = bpy.data.images.load(p)
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, turn)
        bg = nt.nodes["Background"]
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        nt.links.new(t.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = strength
        return True

    def hall():
        """1854 sergi salonu: demir kolonlar, kemerler, cam tavan."""
        reset((0.10, 0.13, 0.2)); gokyuzu("ic.hdr", 0.35)
        floor = mat("ahsap_zemin", (0.16, 0.085, 0.035), rough=0.4, var=0.4, scale=9)
        box((0, 2, -0.06), (24, 28, 0.1), floor, 0)
        for i in range(-24, 25): box((i*0.5, 2, -0.008), (0.006, 28, 0.004), black(), 0)
        paint = mat("boya", (0.45, 0.33, 0.16), 0.3, 0.4)
        for y in (3.5, 7.5, 11.5):
            for x in (-6, -3.4, 3.4, 6):
                cyl((x, y, 2.8), 0.09, 5.6, paint, 16)
                box((x, y, 0.15), (0.34, 0.34, 0.3), iron()); box((x, y, 5.6), (0.36, 0.36, 0.14), brass())
            for x0, x1 in ((-6, -3.4), (-3.4, 3.4), (3.4, 6)):
                c, r = (x0 + x1)/2, (x1 - x0)/2
                for dz, rr in ((0, 0.055), (0.28, 0.03)):
                    tube([(c - r*math.cos(a), y, 5.6 + dz + min(r, 2.0)*math.sin(a)) for a in (i*math.pi/24 for i in range(25))], rr, paint)
        sky = mat("gok", (0.62, 0.74, 0.95), emit=1.6)
        box((0, 14.5, 10), (40, 0.1, 22), sky, 0)
        for i in range(-10, 11): box((i*0.9, 14.4, 5), (0.07, 0.08, 11), iron(), 0)
        for z in (1.2, 3.4, 5.6, 7.8): box((0, 14.4, z), (24, 0.08, 0.09), iron(), 0)
        red = mat("kirmizi", (0.45, 0.02, 0.02), rough=0.7); white = mat("beyaz", (0.75, 0.72, 0.65), rough=0.7)
        blue = mat("mavi", (0.02, 0.05, 0.3), rough=0.7)
        for y in (3.4, 7.4):
            for i in range(25):
                x = -6 + i*0.5
                box((x, y, 4.55 - 0.35*math.sin(math.pi*((i % 6)/6))), (0.2, 0.02, 0.3), (red, white, blue)[i % 3], 0, (0, math.pi/4, 0))
        area((-3.5, -3.5, 5.5), 420, 2.5, (1.0, 0.9, 0.75))
        area((3.5, -2.0, 3.0), 120, 1.5, (0.75, 0.85, 1.0))
        area((0, 4.5, 6.5), 500, 3, (1.0, 0.95, 0.85))
        area((-2, 1.8, 4.5), 150, 1, (1.0, 0.75, 0.45), (0, 0, 2.5))

    def hoist(h, rope_top=7.0, otis=True, pose="dur", face=None, anim="idle_neutral_01"):
        """Acik platform + disli raylar + halat. Donus: hareketli grup, halat parcalari, Otis."""
        for s in (-1, 1):
            box((s*0.86, 0.15, 2.9), (0.13, 0.17, 5.8), wood2())
            for i in range(48):
                box((s*0.775, 0.15, 0.15 + i*0.115), (0.055, 0.09, 0.045), iron(), 0.004, (0, s*0.35, 0))
        box((0, 0.15, 5.85), (1.95, 0.2, 0.2), wood2()); cyl((0, 0.15, 5.7), 0.14, 0.08, iron(), rot=(math.pi/2, 0, 0))
        parts = [box((0, 0, -0.06), (1.5, 1.0, 0.12), wood())]
        for x in (-0.6, -0.2, 0.2, 0.6): parts.append(box((x, 0, 0.002), (0.005, 1.0, 0.004), black(), 0))
        for s in (-1, 1):
            parts.append(box((s*0.70, 0.15, 1.08), (0.07, 0.09, 2.16), wood()))
            parts.append(box((s*0.74, 0.15, -0.06), (0.14, 0.16, 0.09), iron()))
            parts.append(tube([(s*0.69, 0.15, 0.95), (s*0.69, -0.47, 0.95), (s*0.69, -0.47, 0)], 0.018, iron()))
        parts.append(box((0, 0.15, 2.17), (1.5, 0.12, 0.12), wood()))
        for dz in (0.0, 0.03):
            parts.append(tube([(x/10, 0.07, 2.27 + dz + (x/10)**2*-0.28) for x in range(-7, 8)], 0.012, iron()))
        g = group(parts, "platform")
        man = None
        if otis:
            man = person("Business_Male_01", pose, hat=True, face=face, anim=anim)
            man["root"].parent = g; man["root"].location = (0, -0.08, 0.008)
        g.location.z = h
        low = rope(0, 0.08, 0, rope_top - h - 2.3)
        lg = group(low, "halat_alt"); lg.location.z = h + 2.3
        return g, lg, man

    SPOTS = [(-1.7, -0.7), (1.75, -0.5), (-2.4, 0.5), (2.35, 0.8), (-1.45, 1.4), (1.5, 1.7), (-2.9, -1.6), (2.8, -1.4),
             (-0.9, 2.3), (0.8, 2.5), (-2.2, 2.6), (2.5, 2.9), (-3.4, 1.4), (3.4, 2.0), (0.0, 3.1), (-1.5, 3.6), (1.7, 3.8)]

    def brickroom():
        reset((0.03, 0.025, 0.02)); gokyuzu("ic.hdr", 0.15)
        m = bpy.data.materials.new("tugla"); m.use_nodes = True; nt = m.node_tree
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (math.pi/2, 0, 0)
        br = nt.nodes.new("ShaderNodeTexBrick")
        br.inputs["Color1"].default_value = (0.20, 0.06, 0.03, 1); br.inputs["Color2"].default_value = (0.11, 0.035, 0.02, 1)
        br.inputs["Mortar"].default_value = (0.16, 0.13, 0.10, 1); br.inputs["Scale"].default_value = 2.2
        b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.85
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], br.inputs["Vector"])
        nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.8; bp.inputs["Distance"].default_value = 0.03
        bp.invert = True
        nt.links.new(br.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
        m = photo("tugla_foto", "tugla", 0.45) or m
        box((0, 3.0, 3), (12, 0.2, 7), m, 0)
        box((0, 0, -0.06), (12, 8, 0.1), mat("ahsap_zemin", (0.12, 0.065, 0.028), rough=0.6, var=0.4, scale=7), 0)
        sun = mat("pencere", (1.0, 0.8, 0.5), emit=3.0)
        for x in (-2.3, 2.3):
            box((x, 2.88, 2.4), (1.1, 0.05, 1.7), sun, 0); box((x, 2.83, 2.4), (0.06, 0.05, 1.75), wood2())
            for z in (1.55, 2.4, 3.25): box((x, 2.83, z), (1.2, 0.07, 0.07), wood2())
        for x in (-3, 0, 3): box((x, 1.5, 4.6), (0.2, 3.2, 0.24), wood2())
        for i in range(4):                                   # istiflenmis karyolalar
            z = 0.12 + i*0.3
            for s in (-1, 1):
                box((-2.3 + s*0.55, 2.2, z + 0.15), (0.07, 0.07, 0.4), wood())
            box((-2.3, 2.2, z + 0.1), (1.2, 0.5, 0.07), wood())
        area((-3, -2.5, 3.5), 170, 1.5, (1.0, 0.82, 0.6)); area((2.5, 1.8, 3.3), 180, 1.0, (1.0, 0.75, 0.45))
        area((2.5, -2.5, 1.5), 40, 1.5, (0.6, 0.72, 1.0))

    def bench(x, y):
        box((x, y, 0.86), (1.1, 0.55, 0.07), wood())
        for sx in (-0.48, 0.48):
            for sy in (-0.2, 0.2): box((x + sx, y + sy, 0.42), (0.08, 0.08, 0.84), wood2())
        tube([(x - 0.3, y - 0.05, 0.93), (x + 0.05, y - 0.05, 0.93)], 0.022, wood2()); box((x + 0.07, y - 0.05, 0.93), (0.07, 0.16, 0.07), iron())
        tube([(x + 0.2 + 0.1*math.cos(a/6), y + 0.1*math.sin(a/6), 0.91 + a*0.0012) for a in range(120)], 0.009, iron())

    def crate(parent_z):
        parts = [box((0, 0, 0.42), (0.85, 0.65, 0.72), wood())]
        for z in (0.1, 0.74): parts.append(box((0, -0.335, z), (0.9, 0.03, 0.09), wood2()))
        for x in (-0.4, 0.4): parts.append(box((x, -0.335, 0.42), (0.09, 0.03, 0.72), wood2()))
        return group(parts, "sandik")

    def modern(doors=False):
        reset()
        W, D, H = 1.9, 1.5, 2.45
        floor = mat("zemin", (0.05, 0.045, 0.04), rough=0.35, bump=0.1, scale=30)
        box((0, 0, -0.08), (W, D, 0.16), steel()); box((0, 0, 0.005), (W - 0.1, D - 0.1, 0.012), floor, 0)
        box((0, 0, H + 0.07), (W, D, 0.14), steel()); box((0, D/2, H/2), (W, 0.05, H), steel())
        for s in (-1, 1):
            box((s*(W/2 - 0.025), 0, H/2), (0.05, D, H), steel())
            box((s*(W/2 - 0.04), -D/2 + 0.04, H/2), (0.09, 0.08, H), steel())
            tube([(s*0.86, D/2 - 0.08, 1.0), (s*0.86, -D/2 + 0.25, 1.0)], 0.022, steel())
        tube([(-0.85, D/2 - 0.09, 1.0), (0.85, D/2 - 0.09, 1.0)], 0.022, steel())
        box((0, 0, H - 0.005), (0.8, 0.5, 0.01), mat("isik", (1.0, 0.86, 0.65), emit=6), 0)
        dm = mat("halatc", (0.3, 0.3, 0.32), 1.0, 0.4)
        for x in (-0.28, -0.14, 0, 0.14, 0.28):
            rope(x, 0, H + 0.14, 7.5, 0.017, dm, 16); box((x, 0, H + 0.19), (0.06, 0.06, 0.12), iron())
        box((0, 1.35, 1.5), (4.4, 0.2, 13), stone(), 0)
        for s in (-1, 1):
            box((s*1.75, 0.35, 1.5), (0.2, 2.2, 13), stone(), 0)
            box((s*1.09, 0.1, 1.5), (0.018, 0.14, 13), steel(), 0.003); box((s*1.125, 0.1, 1.5), (0.08, 0.018, 13), steel(), 0.003)
        area((-2.0, -3.0, 3.2), 140, 1.5, (1.0, 0.93, 0.85)); area((0, -0.35, 2.35), 35, 0.6, (1.0, 0.85, 0.65), (0, 0, 0))
        area((1.4, 0.9, 4.6), 180, 0.8, (0.55, 0.7, 1.0)); area((1.5, -2.5, 0.2), 30, 1.0, (0.6, 0.75, 1.0))
        if doors:
            man = person("Male_Adult_01", face=dict(mouthsmile=0.4))
            man["root"].location = (0, 0.05, 0.012)
            ds = []
            for s in (-1, 1):
                d = box((s*0.9, -D/2 - 0.03, H/2), (0.9, 0.04, H), steel()); ds.append((d, s))
            for s in (-1, 1): box((s*1.75, -D/2 - 0.09, H/2), (0.8, 0.06, H + 0.8), stone())
            box((0, -D/2 - 0.09, H + 0.28), (2.8, 0.06, 0.4), stone())
            return ds

    def bolt(pos, r=0.022, m=None):
        m = m or iron(); rot = (math.pi/2, 0, 0)
        cyl(pos, r*1.5, 0.008, m, 16, rot); cyl((pos[0], pos[1] - 0.012, pos[2]), r, 0.02, m, 6, rot)

    def sparks(count, mtl):
        rnd = random.Random(9)
        return [(tube([(0, 0, 0), (0.05, 0, 0)], 0.004, mtl), V((rnd.uniform(-1, 1), rnd.uniform(-1, 0.2), rnd.uniform(-0.6, 1.4))))
                for _ in range(count)]

    def burst(sp, origin, t):
        for i, (o, v) in enumerate(sp):
            o.hide_render = not (0 <= t < 0.45)
            if not o.hide_render:
                o.location = V(origin[i % len(origin)]) + v*t*0.8 + V((0, 0, -2.5*t*t))
                o.rotation_euler = (v + V((0, 0, -5*t))).to_track_quat("X", "Z").to_euler()

    # ---------------- cekimler: her biri update(u, t) dondurur ----------------
    CALM = {}
    SMILE = dict(mouthsmile=0.6)
    GASP = dict(jawopen=0.5, eyewide=0.9, browinnerup=0.9)

    def build(name):
        if name == "gokdelen":
            reset((0.30, 0.36, 0.55))
            nt = sc().world.node_tree
            tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); rp = nt.nodes.new("ShaderNodeValToRGB")
            nt.links.new(tc.outputs["Generated"], sx.inputs[0]); nt.links.new(sx.outputs["Z"], rp.inputs["Fac"])
            e = rp.color_ramp.elements; e[0].position, e[0].color = 0.0, (1.0, 0.42, 0.14, 1); e[1].position, e[1].color = 0.75, (0.04, 0.10, 0.32, 1)
            mid = e.new(0.25); mid.color = (0.75, 0.38, 0.35, 1)
            nt.links.new(rp.outputs["Color"], nt.nodes["Background"].inputs["Color"])
            box((0, 40, -0.1), (200, 160, 0.2), mat("yol", (0.025, 0.025, 0.03), rough=0.5), 0)
            rnd = random.Random(21)
            glass = [mat(f"cam{i}", c, 0.85, 0.12) for i, c in enumerate(((0.10, 0.18, 0.26), (0.22, 0.22, 0.24), (0.05, 0.09, 0.15)))]
            stonem = mat("tas", (0.30, 0.22, 0.15), rough=0.7, bump=0.3, scale=3)
            win = mat("pen", (1.0, 0.72, 0.35), emit=3.0)
            def tower(x, y, w, h, m):
                box((x, y, h/2), (w, w, h), m, 0.05)
                z = 0.6
                while z < h:
                    box((x, y - w/2 - 0.01, z), (w*1.01, 0.02, 0.07), iron(), 0)
                    for k in range(5):
                        if rnd.random() < 0.28: box((x + (k - 2)*w*0.18, y - w/2 - 0.015, z + 0.22), (w*0.11, 0.015, 0.24), win, 0)
                    z += 0.75
                for k in range(-2, 3): box((x + k*w*0.2, y - w/2 - 0.02, h/2), (0.05, 0.03, h), iron(), 0)
                box((x, y, h + 0.4), (w*0.65, w*0.65, 0.8), m, 0.05); box((x, y, h + 1.4), (w*0.3, w*0.3, 1.2), iron(), 0.02)
                tube([(x, y, h + 2), (x, y, h + 4.5)], 0.05, steel())
            tower(0, 14, 4.0, 30, glass[0])
            for i in range(34):
                x = rnd.uniform(3.5, 22)*rnd.choice((-1, 1)); y = rnd.uniform(2, 40)
                tower(x, y, rnd.uniform(1.8, 3.4), rnd.uniform(6, 22), rnd.choice(glass + [stonem]))
            sl = bpy.data.lights.new("g", "SUN"); sl.energy = 4.0; sl.color = (1.0, 0.68, 0.38)
            so = obj("g", sl); so.rotation_euler = (1.2, 0, -0.9)
            gokyuzu("gok.hdr", 0.9, 1.6)
            sari = mat("taksi", (0.85, 0.5, 0.02), 0.3, 0.25); koyu = mat("arac", (0.03, 0.04, 0.07), 0.6, 0.2)
            far = mat("far", (1.0, 0.9, 0.7), emit=12); stop = mat("stop", (1.0, 0.03, 0.01), emit=8)
            cars = []
            for i in range(14):
                yon = 1 if i % 2 else -1; m = sari if i % 3 else koyu
                parts = [box((0, 0, 0.42), (1.7, 0.8, 0.4), m, 0.12), box((-0.1*yon, 0, 0.75), (0.9, 0.74, 0.32), koyu, 0.14)]
                for x in (-0.55, 0.55):
                    for y in (-0.4, 0.4): parts.append(cyl((x, y, 0.22), 0.22, 0.14, black(), 18, (math.pi/2, 0, 0)))
                for y in (-0.25, 0.25):
                    parts.append(box((0.86*yon, y, 0.45), (0.03, 0.16, 0.1), far, 0)); parts.append(box((-0.86*yon, y, 0.45), (0.03, 0.16, 0.1), stop, 0))
                g = group(parts, "araba"); cars.append((g, yon, rnd.uniform(-18, 18), 3.0 + (i % 2)*1.3 + (i % 4 > 1)*3))
            def f(u, t):
                for g, yon, x0, y in cars: g.location = ((x0 + yon*t*5 + 20) % 40 - 20, y - 5, 0)
                k = ease(u)
                shoot(lerp((5.0, -15.0, 2.0), (-2.0, -17.0, 27.0), k), lerp((0, 10, 7.0), (0, 14, 30.0), k), 28, 8)
            return f
        if name == "salon":
            hall(); hoist(2.4); crowd(SPOTS)
            return lambda u, t: shoot(lerp((2.6, -10.5, 3.6), (0.8, -7.4, 2.8), ease(u)), (0, 0, 2.4), 36, 3.0)
        if name == "platform":
            hall(); hoist(2.4); crowd(SPOTS)
            return lambda u, t: shoot(lerp((-1.5, -5.4, 0.9), (-0.7, -4.6, 1.4), ease(u)), lerp((0, 0, 2.2), (0, 0, 3.4), ease(u)), 38)
        if name == "emir":
            hall(); g, lg, man = hoist(2.4, pose="emret", anim="gestic_talk_excited_01")
            def f(u, t):
                talking = u > 0.62
                man["life"](t, talk=talking, browdown=0.45 if talking else 0.1, mouthsmile=0.0 if talking else 0.2)
                shoot(lerp((0.9, -3.6, 3.7), (0.3, -2.1, 4.0), ease(u)), (0.05, -0.05, 3.9), 55)
            return f
        if name == "neden":
            hall(); g, lg, man = hoist(2.4)
            man["face"](browinnerup=0.5, mouthsmile=0.35)
            return lambda u, t: man["life"](t) or shoot(lerp((-0.5, -2.3, 4.05), (-0.25, -1.45, 4.08), ease(u)), (0, -0.08, 4.04), 55)
        if name == "fabrika":
            brickroom(); bench(0.15, -0.35)
            man = person("Business_Male_01", pos=(0.1, 0.18, 0), face=CALM, anim="work_table")
            def f(u, t):
                man["root"].rotation_euler.z = 0.06*math.sin(t*2.2); man["life"](t, browdown=0.35)
                shoot(lerp((1.9, -3.9, 1.9), (0.9, -3.0, 1.7), ease(u)), (0, 0, 1.22), 45)
            return f
        if name in ("yuk", "kopma"):
            brickroom()
            g, lg, _ = hoist(0.6, otis=False)
            box((0, -0.1, 2.0), (0.01, 0.01, 0.01), black(), 0)
            load = crate(0); load.parent = g; load.location = (0, -0.05, 0)
            man = person("Business_Male_07", "dur" if name == "yuk" else "korku", pos=(-0.98, -0.6, 0), turn=0.5, anim="idle_look_around_01")
            if name == "yuk":
                man["face"](browdown=0.6, mouthfrown=0.6)
                def f(u, t):
                    z = 0.15 + 0.95*ease(u*1.1)
                    g.location.z = z; lg.location.z = z + 2.3; lg.scale.z = (7.0 - z - 2.3)/(7.0 - 0.6 - 2.3)
                    shoot(lerp((1.3, -5.2, 1.4), (0.5, -4.6, 2.0), ease(u)), lerp((-0.2, 0, 1.3), (-0.2, 0, 1.9), ease(u)), 35)
                return f
            man["face"](**GASP)
            g.location.z = 1.5; lg.hide_render = True
            for o in lg.children: bpy.data.objects.remove(o)
            top = group(rope(0, 0.08, 4.35, 5.7), "ust"); bot = group(rope(0, 0.08, 3.8, 4.33), "alt")
            def f(u, t):
                cut = t > 0.75
                fall = min(1.5, max(0, t - 0.75)**2*0.9)
                top.location.z = 0.12*min(1, max(0, t - 0.75)*4); top.location.x = 0.05*math.sin(t*14) if cut else 0
                bot.location.z = -fall; g.location.z = 1.5 - fall
                shoot((0.35, -5.6, 2.6), (-0.2, 0, 2.6 - fall*0.4), 36, 2.8)
            return f
        if name in ("yay", "yayacik"):
            reset((0.03, 0.025, 0.02))
            box((0, 1.1, 0), (6, 0.1, 5), mat("duvar", (0.12, 0.075, 0.045), rough=0.8, bump=0.5, scale=4, var=0.3), 0)
            for s in (-1, 1):
                box((s*0.92, 0.05, 0), (0.16, 0.2, 5), wood2())
                for i in range(-22, 23):
                    box((s*0.805, 0, i*0.11), (0.09, 0.14, 0.04), iron(), 0.006, (0, s*0.4, 0))
            beam = box((0, 0.02, -0.34), (1.36, 0.2, 0.17), wood())
            for x in (-0.5, 0.5):
                box((x, 0.02, -0.75), (0.1, 0.12, 0.65), wood()); cyl((x, -0.1, -0.34), 0.025, 0.04, brass(), rot=(math.pi/2, 0, 0))
            box((0, 0.02, -1.1), (1.4, 0.5, 0.12), wood())
            leaves = [(tube([(0, 0, 0)]*25, 0.017, mat("yaycelik", (0.16, 0.18, 0.22), 1.0, 0.3)), i) for i in range(4)]
            clamp = box((0, -0.02, 0), (0.15, 0.13, 0.17), iron())
            pawl = [(box((0, -0.02, 0), (0.11, 0.1, 0.06), mat("uc", (0.55, 0.07, 0.03), 0.7, 0.35), 0.012), s) for s in (-1, 1)]
            for x in (-0.55, -0.3, 0.3, 0.55): bolt((x, -0.085, -0.34))
            for x in (-0.6, 0.6): bolt((x, -0.235, -1.1), 0.018)
            for sx in (-0.92, 0.92):
                for i in range(-6, 7): bolt((sx, -0.06, i*0.38), 0.018)
            sp = sparks(30, mat("kivilcim", (1.0, 0.55, 0.12), emit=25))
            ring = tube([(0.06*math.cos(a/16*2*math.pi), -0.02, 0.06*math.sin(a/16*2*math.pi)) for a in range(17)], 0.017, iron())
            whole = group(rope(0, -0.02, 0, 2.6, 0.026, turns=7), "ip")
            area((-2.2, -2.6, 1.8), 110, 1.2, (1.0, 0.86, 0.65), (0, 0, 0)); area((1.8, -1.5, -0.6), 35, 0.8, (0.6, 0.72, 1.0), (0, 0, 0))
            area((0.8, 0.4, 1.6), 50, 0.6, (1.0, 0.7, 0.4), (0, 0, 0))
            def shape(b):                                 # b: 1 = gergin/bukuk, 0 = acik
                half = 0.64 + 0.12*(1 - b)
                arch = 0.36*b + 0.04*(1 - b)
                for o, i in leaves:
                    k = 1 - i*0.17
                    setpts(o, [(half*k*x, -0.02, -0.19 + i*0.036 + arch*(1 - (x*k)**2)) for x in (j/12 - 1 for j in range(25))])
                top = -0.19 + arch + 0.055
                clamp.location.z = top - 0.02; ring.location.z = top + 0.11
                for o, s in pawl: o.location = (s*(half + 0.015), -0.02, -0.19 + arch*(1 - 1.0))
                return top + 0.17
            if name == "yay":
                def f(u, t):
                    b = ease((u - 0.5)/0.3)
                    z = shape(b); whole.location.z = z
                    shoot(lerp((1.2, -4.3, 0.7), (0.45, -3.3, 0.25), ease(u)), (0, 0, 0.0), 52, 2.8)
                return f
            def f(u, t):
                rel = ease((t - 0.85)/0.35)
                z = shape(1 - rel); whole.location.z = z + rel*0.6 + max(0, t - 1.2)*0.5
                zoom = ease((t - 1.5)/1.0)
                burst(sp, [(-0.79, -0.08, -0.15), (0.79, -0.08, -0.15)], t - 1.2)
                shake = 0.02*math.sin(t*60)*math.exp(-(t - 1.2)*7) if t > 1.2 else 0
                shoot(lerp((0.3, -3.3, 0.2), (0.4, -1.45, -0.05), zoom), lerp((0, 0, shake), (0.66, 0, -0.18 + shake), zoom), 52, 2.8)
            return f
        if name == "yalniz":
            brickroom(); hoist(0.0, otis=False)
            man = person("Business_Male_01", pos=(-0.15, -0.9, 0), anim="gestic_listen_sad_01")
            return lambda u, t: man["life"](t, mouthfrown=0.8, browinnerup=0.7) or shoot(lerp((0.6, -3.4, 1.7), (1.5, -6.2, 2.6), ease(u)), (0, 0, 1.2), 42)
        if name == "fuar":
            hall(); g, lg, man = hoist(0.02, face=SMILE, anim="wave_01"); crowd(SPOTS)
            def f(u, t):
                z = 0.02 + 2.38*ease((u - 0.25)/0.7)
                g.location.z = z; lg.location.z = z + 2.3; lg.scale.z = (7.0 - z - 2.3)/(7.0 - 2.32)
                man["life"](t, mouthsmile=0.6)
                shoot((2.4, -7.0, 2.6), lerp((0, 0, 1.5), (0, 0, 3.0), ease((u - 0.25)/0.7)), 38, 2.8)
            return f
        if name == "balta":
            hall(); g, lg, man = hoist(2.4, otis=False)
            for o in list(lg.children): bpy.data.objects.remove(o)
            top = group(rope(0, 0.08, 5.25, 5.7), "ust"); bot = group(rope(0, 0.08, 4.7, 5.23), "alt")
            box((0, 0.22, 5.24), (0.3, 0.16, 0.3), wood2())
            handle = tube([(0, 0, 0), (0.75, 0, 0)], 0.028, wood())
            head = box((0.0, 0, -0.04), (0.13, 0.08, 0.24), iron(), 0.015)
            edge = box((0.0, 0, -0.19), (0.27, 0.025, 0.09), steel(), 0.006)
            axe = group([handle, head, edge], "balta")
            lifler = []
            rl = random.Random(12)
            for i in range(44):
                ust = i % 2
                lifler.append((tube([(0, 0, 0)]*7, 0.0022, hemp()), ust, rl.uniform(0, 6.28), rl.uniform(0.35, 1.0)))
            toz = sparks(26, hemp())
            def f(u, t):
                hit = 1.5                                      # "snaps"
                if t > hit: t = hit + (t - hit)*0.22 if t < hit + 1.1 else hit + 0.242 + (t - hit - 1.1)
                a = 1.15*(1 - ease((t - 1.0)/0.5)**2)
                piv = V((0.78, -0.02, 5.46))
                axe.rotation_euler.y = a
                axe.location = piv - Matrix.Rotation(a, 3, "Y") @ V((0.76, 0, 0))
                d = max(0, t - hit)
                bot.location.z = -d*d*3; top.location.x = 0.03*math.sin(d*22)*math.exp(-d*2)
                for o, ust, ang, ln in lifler:
                    o.hide_render = d <= 0
                    z0 = 5.25 if ust else 5.23 - d*d*3
                    acil = min(1, d*9)*ln
                    setpts(o, [(0.13*acil*math.cos(ang)*(j/6)**2, 0.08 + 0.13*acil*math.sin(ang)*(j/6)**2,
                                z0 + (1 if ust else -1)*(j/6)*0.17*ln*(1 if d > 0 else 0)) for j in range(7)])
                burst(toz, [(0, 0.06, 5.24)], d*1.3 if d > 0 else -1)
                if u < 0.38: shoot(lerp((0.9, -2.6, 5.0), (0.6, -2.2, 5.15), ease(u*2.6)), (0.3, 0, 5.35), 50, 2.8)
                else:
                    sars = 0.02*math.sin(t*90)*math.exp(-d*9) if d > 0 else 0
                    shoot(lerp((-0.5, -2.2, 5.15), (-0.2, -1.35, 5.2), ease((u - 0.38)/0.6)), (0.02, 0.05, 5.2 + sars), 62, 2.0)
            return f
        if name == "saskin":
            hall(); hoist(2.4, otis=False)
            crowd([(-0.55, -1.6), (0.5, -1.9), (-1.35, -1.0), (1.3, -1.15), (0.0, -0.9), (-2.1, -0.4), (2.1, -0.5)] + SPOTS[4:], gasp=True)
            for o in sc().collection.objects:
                if o.name.startswith("kalabalik"): o.rotation_euler.z = random.Random(o.name).uniform(-0.3, 0.3)
            return lambda u, t: shoot(lerp((0.35, -5.2, 1.75), (0.2, -4.3, 1.7), ease(u)), (0, -1.2, 1.5), 55, 2.0)
        if name == "durdu":
            hall(); g, lg, man = hoist(2.4, face=GASP); crowd(SPOTS)
            for o in list(lg.children): bpy.data.objects.remove(o)
            kirmizi = mat("uc", (0.55, 0.07, 0.03), 0.7, 0.35)
            pawls = []
            for sd in (-1, 1):
                p = box((sd*0.70, 0.02, 2.05), (0.12, 0.08, 0.07), kirmizi, 0.012); p.parent = g; pawls.append((p, sd))
                for i in range(4):
                    o = tube([(0, 0.03, 2.30 - i*0.025), (sd*(0.72 - i*0.1), 0.03, 2.10 - i*0.025)], 0.012, iron()); o.parent = g
            sp = sparks(30, mat("kivilcim", (1.0, 0.55, 0.12), emit=25))
            def f(u, t):
                for p, sd in pawls: p.location.x = sd*(0.70 + 0.085*ease((t - 0.8)/0.2))
                burst(sp, [(-0.77, -0.06, 4.2), (0.77, -0.06, 4.2)], (t - 1.22)*0.6)
                drop = 0.22*min(1, max(0, t - 0.9)/0.35)**2
                g.location.z = 2.4 - drop
                man["life"](t, **(SMILE if t > 2.0 else GASP))
                shake = 0.012*math.sin((t - 1.25)*40)*math.exp(-(t - 1.25)*6) if t > 1.25 else 0
                if 0.3 < u < 0.72: shoot((0.2, -1.9, 4.35), (0.62, 0, 4.28 - drop + shake), 55, 2.4)      # disler yakin plan
                else: shoot(lerp((1.3, -5.0, 2.9), (0.6, -3.8, 3.2), ease(u)), (0, 0, 3.25 + shake), 45, 2.6)
            return f
        if name == "siparis":
            brickroom()
            man = person("Business_Male_01", pos=(-0.2, -0.3, 0), face=SMILE, anim="documents_check")
            bench(0.75, -0.2)
            paper = mat("kagit", (0.75, 0.68, 0.5), rough=0.8)
            rnd = random.Random(3)
            sheets = [(box((0.75 + rnd.uniform(-0.25, 0.25), -0.3 + rnd.uniform(-0.1, 0.1), 3), (0.3, 0.21, 0.006), paper, 0, (0, 0, rnd.uniform(-1, 1))), i) for i in range(34)]
            def f(u, t):
                for o, i in sheets:
                    z = 3.0 + i*0.13 - t*2.6
                    o.location.z = max(0.9 + i*0.008, z)
                    o.rotation_euler.x = 0.5*math.sin(t*6 + i) if z > 0.9 + i*0.008 else 0
                shoot(lerp((0.5, -3.9, 1.8), (0.9, -3.2, 1.6), ease(u)), (0.25, -0.2, 1.2), 45)
            return f
        if name == "magaza":
            reset((0.05, 0.035, 0.025))
            box((0, 0, -0.06), (10, 8, 0.1), mat("mermer", (0.45, 0.40, 0.33), rough=0.2, var=0.35, scale=3), 0)
            box((0, 1.6, 2.5), (10, 0.2, 5), wood2(), 0)
            for x in (-2.6, -1.6, 1.6, 2.6):
                box((x, 1.45, 1.8), (0.75, 0.06, 2.6), wood()); cyl((x, 1.2, 3.35), 0.12, 0.2, mat("lamba", (1.0, 0.75, 0.4), emit=9))
            for x in (-1.0, 1.0): box((x, 0.1, 2.4), (0.14, 0.14, 4.8), brass())
            cab = [box((0, 0.2, -0.05), (1.8, 1.1, 0.1), wood()), box((0, 0.75, 1.1), (1.8, 0.06, 2.2), wood())]
            cab.append(box((0, 0.2, 2.3), (1.9, 1.15, 0.12), brass()))
            for i in range(-4, 5):
                if abs(i) > 2: cab.append(tube([(i*0.2, -0.33, 0), (i*0.2, -0.33, 2.25)], 0.012, brass()))
            cab.append(tube([(-0.85, -0.33, 1.0), (-0.52, -0.33, 1.0)], 0.018, brass())); cab.append(tube([(0.52, -0.33, 1.0), (0.85, -0.33, 1.0)], 0.018, brass()))
            g = group(cab, "kabin")
            for nm, x, hat in (("Business_Female_02", -0.33, False), ("Business_Male_03", 0.34, True)):
                p = person(nm, "dur", hat=hat, face=SMILE); p["root"].parent = g; p["root"].location = (x, 0.15, 0.002)
            area((-2.2, -2.8, 3.4), 160, 1.5, (1.0, 0.85, 0.62)); area((2.4, -2.0, 2.0), 60, 1.2, (0.8, 0.85, 1.0)); area((0, 0.2, 2.2), 20, 0.5, (1.0, 0.8, 0.55), (0, 0.2, 0))
            def f(u, t):
                z = 0.05 + 1.25*ease((t - 1.6)/2.4)
                g.location.z = z
                shoot(lerp((1.5, -5.0, 1.7), (0.5, -4.2, 2.1), ease(u)), lerp((0, 0, 1.2), (0, 0, 2.2), ease((t - 1.6)/2.4)), 45, 2.8)
            return f
        if name == "sehir":
            reset((0.45, 0.22, 0.16))
            box((0, 20, -0.1), (120, 80, 0.2), mat("yol", (0.03, 0.028, 0.03), rough=0.7), 0)
            rnd = random.Random(11)
            win = mat("pen", (1.0, 0.72, 0.35), emit=3.5)
            cols = [mat(f"bina{i}", c, rough=0.75, bump=0.3, scale=3) for i, c in enumerate(((0.16, 0.06, 0.04), (0.23, 0.18, 0.12), (0.10, 0.10, 0.13)))]
            towers = []
            for row in range(5):
                for i in range(-6, 7):
                    x = i*2.4 + rnd.uniform(-0.4, 0.4); y = row*4.5 + rnd.uniform(-0.8, 0.8)
                    w = rnd.uniform(1.3, 1.9); h = rnd.uniform(1.5, 3.0) + row*rnd.uniform(0.6, 2.2)
                    parts = [box((0, 0, h/2), (w, 1.4, h), rnd.choice(cols), 0), box((0, 0, h + 0.08), (w*1.08, 1.5, 0.16), iron(), 0)]
                    z = 0.5
                    while z < h - 0.3:
                        for k in range(3):
                            if rnd.random() < 0.55: parts.append(box(((k - 1)*w*0.3, -0.71, z), (w*0.16, 0.02, 0.28), win, 0))
                        z += 0.55
                    g = group(parts, "kule"); g.location = (x, y, 0)
                    towers.append((g, h, rnd.uniform(0, 0.45)))
            sun = bpy.data.lights.new("g", "SUN"); sun.energy = 2.5; sun.color = (1.0, 0.65, 0.4); so = obj("g", sun); so.rotation_euler = (1.15, 0, -0.7)
            def f(u, t):
                for g, h, d in towers:
                    k = ease((u*1.15 - d)/0.6); g.location.z = -h*0.75*(1 - k)
                shoot((3.0, -17.0, 5.0 + 3*u), (0, 6, 4.0 + 2.5*u), 35, 8)
            return f
        if name == "regulator":
            reset((0.02, 0.022, 0.03))
            box((0, 0.9, 0), (8, 0.2, 8), stone(), 0)
            red = mat("fren", (0.55, 0.06, 0.03), 0.6, 0.35)
            box((0, 0.35, 0), (0.16, 0.5, 0.16), iron()); box((0, 0.6, -0.75), (0.9, 0.5, 0.14), iron())
            for x in (-0.3, 0.3): bolt((x, 0.33, -0.75), 0.035, steel())
            parts = []
            for rr, m, th in ((0.5, steel(), 0.035), (0.44, iron(), 0.018), (0.12, steel(), 0.04)):
                parts.append(tube([(rr*math.cos(i/48*6.2832), 0, rr*math.sin(i/48*6.2832)) for i in range(49)], th, m))
            for i in range(6):
                an = i*math.pi/3
                parts.append(tube([(0, 0.02, 0), (0.47*math.cos(an), 0.02, 0.47*math.sin(an))], 0.022, iron()))
            parts.append(cyl((0, -0.03, 0), 0.075, 0.12, brass(), 24, (math.pi/2, 0, 0)))
            wheel = group(parts, "kasnak")
            arms = [(tube([(0, 0, 0), (0.1, 0, 0)], 0.028, brass()), cyl((0, 0, 0), 0.085, 0.09, red, 24, (math.pi/2, 0, 0)), i) for i in range(2)]
            spring = tube([(0, 0, 0)]*60, 0.009, steel())
            cab = mat("halatc", (0.3, 0.3, 0.32), 1.0, 0.4)
            ropes = group(rope(-0.52, 0, -3, 0.0, 0.022, cab, 16) + rope(0.52, 0, -3, 0.0, 0.022, cab, 16), "ip2")
            jaw = box((0.82, -0.02, -0.72), (0.14, 0.14, 0.34), red, 0.02); bolt((0.82, -0.1, -0.62), 0.025, steel())
            area((-1.8, -2.4, 1.6), 100, 1.0, (1.0, 0.9, 0.75), (0, 0, 0)); area((1.8, -1.2, -0.8), 40, 0.7, (0.55, 0.7, 1.0), (0, 0, 0))
            def f(u, t):
                trip = ease((u - 0.72)/0.12)
                x = min(u, 0.78); ang = -(x*5 + x*x*22)
                wheel.rotation_euler.y = -ang
                out = 0.17 + 0.23*ease((u - 0.25)/0.5)
                tips = []
                for bar, ball, i in arms:
                    an = ang + i*math.pi
                    p = V((out*math.cos(an), -0.1, out*math.sin(an))); tips.append(p)
                    setpts(bar, [(0, -0.09, 0), tuple(p)]); ball.location = p
                a, b = tips
                setpts(spring, [tuple(a.lerp(b, i/59) + V((0, -0.035*math.cos(i*1.6), 0.035*math.sin(i*1.6)))) for i in range(60)])
                jaw.location.x = 0.82 - 0.22*trip
                ropes.location.z = (x*5 + x*x*22)*0.52 % 0.09
                shoot(lerp((0.9, -2.6, 0.5), (0.5, -1.9, -0.1), ease(u)), lerp((0, 0, 0), (0.4, 0, -0.3), ease((u - 0.55)/0.25)), 55 - 12*ease((u - 0.55)/0.25), 2.8)
            return f
        if name == "fren":
            reset((0.02, 0.022, 0.03))
            box((0, 0.5, 0), (8, 0.2, 10), stone(), 0)
            red = mat("fren", (0.55, 0.06, 0.03), 0.6, 0.35)
            rail = [box((0, 0, 0), (0.07, 0.16, 10), steel(), 0.006), box((0, 0.11, 0), (0.26, 0.05, 10), steel(), 0.006)]
            marks = []
            for i in range(-14, 15):
                marks.append(box((0, 0.14, i*0.4), (0.4, 0.04, 0.09), iron()))
                for x in (-0.16, 0.16): marks.append(box((x, 0.11, i*0.4), (0.05, 0.05, 0.05), iron()))
            wedges = []
            for sd in (-1, 1):
                me = bpy.data.meshes.new("w")
                prof = [(0.0, -0.22), (0.14*sd, -0.22), (0.06*sd, 0.22), (0.0, 0.22)]
                vs = [(x, y, z) for y in (-0.09, 0.07) for x, z in prof]
                me.from_pydata(vs, [], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
                me.materials.append(red); w = obj("w", me)
                md = w.modifiers.new("b", "BEVEL"); md.width = 0.012
                wedges.append((w, sd))
                box((sd*0.27, -0.01, 0.02), (0.14, 0.2, 0.52), iron(), 0.02, (0, -sd*0.16, 0))
                for z in (-0.18, 0.2): bolt((sd*0.28, -0.125, z), 0.028, steel())
            box((0, -0.01, -0.34), (0.7, 0.18, 0.1), iron(), 0.02)
            rods = [tube([(sd*0.1, -0.1, -0.2), (sd*0.1, -0.1, -1.6)], 0.016, steel()) for sd in (-1, 1)]
            sp = sparks(40, mat("kivilcim", (1.0, 0.55, 0.12), emit=25))
            area((-1.6, -2.0, 1.2), 70, 0.9, (1.0, 0.9, 0.75), (0, 0, 0)); area((1.6, -1.2, -0.9), 35, 0.7, (0.55, 0.7, 1.0), (0, 0, 0))
            def f(u, t):
                c = ease((t - 0.5)/0.4)
                for w, sd in wedges: w.location = (sd*(0.11 - 0.073*c), 0, -0.1 + 0.1*c)
                for o, sd in zip(rods, (-1, 1)): o.location = (-sd*0.066*c, 0, 0.1*c)
                slide = 2.5*min(t, 0.9) - 1.25*min(t, 0.9)**2
                for o in marks:
                    if "z0" not in o: o["z0"] = o.location.z
                    o.location.z = o["z0"] + slide % 0.4
                burst(sp, [(-0.05, -0.1, 0.1), (0.05, -0.1, 0.1), (-0.05, -0.1, -0.15), (0.05, -0.1, -0.15)], (t - 0.8)*0.8)
                shake = 0.012*math.sin(t*55)*math.exp(-(t - 0.9)*5) if t > 0.9 else 0
                shoot(lerp((-0.9, -2.0, 0.35), (-0.4, -1.35, 0.1), ease(u)), (0, 0, shake), 55, 2.8)
            return f
        if name == "final":
            hall(); g, lg, man = hoist(2.4, face=SMILE, anim="gestic_talk_relaxed_01"); crowd(SPOTS, mood="alkis")
            return lambda u, t: man["life"](t, mouthsmile=0.65) or shoot(lerp((0.35, -2.3, 3.9), (1.6, -6.0, 3.2), ease(u)), lerp((0, -0.08, 4.0), (0, 0, 3.0), ease(u)), 45)
        sys.exit("Sahne yok: " + name)

    os.makedirs("kareler", exist_ok=True)
    _, DUR, SHOTS = timing()
    total = int(DUR*FPS)
    ends = [s for s, _ in SHOTS[1:]] + [DUR]
    frames = range(part, total, n)
    if os.environ.get("ONIZLE"):
        frames = [int((s + (e - s)*float(x))*FPS) for (s, _), e in zip(SHOTS, ends) for x in os.environ["ONIZLE"].split(",")]
    cur, update = None, None
    for f in frames:
        T = f/FPS
        i = max(k for k in range(len(SHOTS)) if T >= SHOTS[k][0] - 1e-6)
        if i != cur:
            cur = i; update = build(SHOTS[i][1])
        t = T - SHOTS[i][0]
        NOW[0] = T
        for e, kids, mesh_frames, ph in CROWD:
            k = (int(T/0.15) + ph) % (2*len(mesh_frames) - 2)
            k = k if k < len(mesh_frames) else 2*len(mesh_frames) - 2 - k
            for o, me in zip(kids, mesh_frames[k]): o.data = me
        update(min(1.0, t/(ends[i] - SHOTS[i][0])), t)
        sc().render.filepath = os.path.abspath(f"kareler/f{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print("kare", f, "/", total, SHOTS[i][1], flush=True)

if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "montaj": montaj()
    elif a[0] == "ses": ses()
    elif a[0] == "doku": doku()
    else: ciz(a[1], int(a[2]), int(a[3]))
