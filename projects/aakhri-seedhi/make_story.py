"""Writes story.json for 'आख़िरी सीढ़ी मत छोड़ो' (Don't Skip The Last Stair).
usage: python projects/aakhri-seedhi/make_story.py   (run from the studio folder, after words.json exists)"""
import json, os, math, re
HERE = os.path.dirname(os.path.abspath(__file__))
W = json.load(open(os.path.join(HERE, "words.json"), encoding="utf-8"))["words"]
fr = lambda i: round(W[i]["t"] * 30)

# ---- script lines -> first word index of each line (1-based), so cues are written as (line, k-th word)
LINES = [l for l in open(os.path.join(HERE, "script.txt"), encoding="utf-8").read().split("\n") if l.strip()]
START, n = {}, 0
for k, l in enumerate(LINES, 1):
    START[k] = n
    n += len([w for w in l.split() if re.sub(r"[।॥.,!?\"“”'…\-]", "", w)])
assert n == len(W), (n, len(W))
def w(line, k=0): return START[line] + k

# ---- looks borrowed from the skill's long example (sky, fog, night light ...)
ex = open(os.path.join(HERE, "..", "..", "references", "long-story-example.py"), encoding="utf-8").read()
NS = {"json": json, "math": math}
exec(ex[ex.index("BLUE_SKY"): ex.index("SCENES = {")], NS)
NIGHT_L, KITCH_L, DUSK, LATE, FOG, SIGN_AWAY, BLUE_SKY = (NS[k] for k in ("NIGHT_L", "KITCH_L", "DUSK", "LATE", "FOG", "SIGN_AWAY", "BLUE_SKY"))

DAYL = {"sky": BLUE_SKY, "lights": {"hemi": {"sky": "#dfe6ff", "ground": "#9a948c", "intensity": 1.15}, "key": {"color": "#fff0d8", "intensity": 3.0, "from": [0.45, 0.62, 0.7], "shadow": True}}}
SCENES = {
    "day":     dict(set="tabletPlaza", setParams=SIGN_AWAY, look="DAY_COOL", lookOverrides=DAYL, shadow={"focus": [0, 0, -12], "extent": 64}),
    "dawn":    dict(set="tabletPlaza", setParams=SIGN_AWAY, look="DUSK_MAGENTA", lookOverrides=DUSK, shadow={"focus": [0, 0, -12], "extent": 64}),
    "night":   dict(set="nightField", setParams={"houses": {"count": 0}}, look="NIGHT_EMBER", lookOverrides=NIGHT_L, shadow={"focus": [0, 0, -20], "extent": 90}),
    "kitchen": dict(set="kitchen", setParams={"chairs": [], "table": None}, look="INTERIOR_NEUTRAL", lookOverrides=KITCH_L, shadow={"focus": [-4, 3, -3], "extent": 26}),
}

# ---- the five living houses. Front faces +Z; stairs lead toward the camera. HZ = footprint centre depth.
HX = {1: 0, 2: -19, 3: 19, 4: -38, 5: 38}; HZ = -16; DEPTH = 9; RISE = 0.55; RUN = 1.1; NST = 9
STYLE = {1: dict(wall="#e8d3a8", roof="#b5503c"), 2: dict(wall="#e0a58f", roof="#6a4a3a"), 3: dict(wall="#a9d6b8", roof="#3a7a78"),
         4: dict(wall="#c9b6e0", roof="#7a4a6a"), 5: dict(wall="#f0c9a0", roof="#8a3a30")}
CUE = [0]; shots = []
def F(word): return fr(word) - fr(CUE[0])                     # local frame of a word in the current shot
def E(*pairs): return [{"f": 0 if wd is None else F(wd), "v": v} for wd, v in pairs]
def LOOK(*pairs): return [{"f": 0 if wd is None else F(wd), "v": list(v)} for wd, v in pairs]
def LIFT(*pairs): return [{"f": 0 if wd is None else F(wd), "v": v} for wd, v in pairs]
def KEYS(*ks): return [{"f": 0 if wd is None else F(wd), "pos": [x, z], "yaw": yaw} for wd, x, z, yaw in ks]
def H(i, eyes=None, lift=None, keys=None, look=None, **kw):
    v = {"type": "house", "pos": [HX[i], HZ], "yaw": 0, "stride": 9, **STYLE[i], "eyes": eyes or E((None, "open")), **kw}
    if lift is not None: v["lift"] = lift
    if keys is not None: v["keys"] = keys
    if look is not None: v["look"] = look
    return v
ALL = lambda **kw: [H(i, **kw) for i in (1, 2, 3, 4, 5)]
def STAIR(i, step, L=0.0):                                    # ground position and height of stair `step` (0 = lowest) of house i
    return [HX[i], HZ + DEPTH / 2 + RUN * (NST - step) - RUN / 2], L + (step + 1) * RISE
def STAIRH(x, hz, step, L=0.0): return [x, hz + DEPTH / 2 + RUN * (NST - step) - RUN / 2], L + (step + 1) * RISE
def climb(i, u0, u1, a=0, b=8, L=0.0, x=None):                 # path keys (u = fraction of the shot) walking up stairs a..b
    ks = []
    for k, s in enumerate(range(a, b + 1)):
        (px, pz), y = STAIR(i, s, L)
        ks.append({"u": round(u0 + (u1 - u0) * k / max(1, b - a), 3), "pos": [px if x is None else x, pz], "y": round(y, 2)})
    return ks

# ---- actors, camera
def A(ch, x, z, yaw=0, face="neutralTalk", faces=(), clips=(), **kw):
    a = {"character": ch, "pos": [x, z], **({} if yaw is None else {"yaw": yaw}), "faces": [{"f": 0, "v": face}] + [{"word": wd, "v": v} for wd, v in faces]}
    if clips: a["clips"] = [({"clip": c, "word": wd} if wd >= 0 else {"clip": c, "at": -wd - 1000}) for c, wd in clips]
    a.update(kw); return a
HELD = lambda clip: (clip, -990)
def cam(target, frm, push=0.2, whip=None, out=None, shake=None, fov=47, to=None, rise=0):
    t = list(target); p0 = list(frm)
    near = math.dist(p0, t) < 9.5
    p1 = list(to) if to else [p0[i] + (t[i] - p0[i]) * (min(push, 0.05) if near else push * 1.3) for i in range(3)]; p1[1] += rise
    if not to: p1[0] += 0.9 * (1 if p0[0] >= t[0] else -1) * (-1 if len(shots) % 2 else 1)
    keys = []
    if whip: keys += [{"f": -1, "pos": p0, "target": [t[0] + whip, t[1], t[2]]}, {"f": 4, "pos": p0, "target": t, "ease": "easeOutCubic"}]
    else: keys += [{"u": 0, "pos": p0, "target": t}]
    if out: keys += [{"u": 0.9, "pos": p1, "target": t, "ease": "linear"}, {"u": 1.07, "pos": p1, "target": [t[0] + out, t[1], t[2]], "ease": "easeInQuart"}]
    else: keys += [{"u": 1, "pos": p1, "target": t, "ease": "linear"}]
    c = {"fov": fov, "keys": keys}
    if shake: c["shake"] = shake
    return c
def med(x, z, side=3.0, dist=11.5, h=4.4, ty=3.9, **kw): return cam([x, ty, z], [x + side, h, z + dist], **kw)
def close(x, z, side=1.6, dist=8.0, h=4.8, ty=4.7, **kw): return cam([x, ty, z], [x + side, h, z + dist], **kw)
def wide(x, z, side=7, dist=30, h=8, ty=5, **kw): return cam([x, ty, z], [x + side, h, z + dist], **kw)
def eyesof(i, side=4, dist=17, **kw): return cam([HX[i], 10.2, HZ + 4.5], [HX[i] + side, 9.0, HZ + 4.5 + dist], **kw)
def track(target, frm, delta, push=0.0, shake=None):
    t1 = [target[k] + delta[k] for k in range(3)]; p1 = [frm[k] + delta[k] for k in range(3)]
    c = {"fov": 47, "keys": [{"u": 0, "pos": list(frm), "target": list(target)}, {"u": 1, "pos": p1, "target": t1, "ease": "linear"}]}
    if shake: c["shake"] = shake
    return c
IMPACT = lambda f=0: [{"f0": f, "f1": f + 10, "ampDeg": [0.5, 0.5], "mode": "alt", "decay": 0.75}]
RUMBLE = lambda f=0, n=50: [{"f0": f, "f1": f + n, "ampDeg": [0.04, 0.5], "mode": "alt", "bursts": 2}]
PUFF = lambda pos, n=10, size=4.5, color="#f2eee8", op=0.5: {"type": "steam", "pos": list(pos), "count": n, "spread": 3, "rise": 6, "size": size, "color": color, "opacity": op}
STEAM_C = lambda i: [HX[i] + 2.75, 15.5, HZ - 1.8]            # a chimney mouth (house standing still)
def kidscrowd(area, n=14, pal="water", facing=0, mood="calm", seed=1, **kw): return {"palette": pal, "count": n, "area": list(area), "facing": facing, "cheer": 0.0, "seed": seed, "mood": mood, **kw}

def S(sid, cue, scene, actors=(), camera=None, vfx=(), crowds=(), **kw):
    CUE[0] = cue
    sh = {"id": f"{len(shots) + 1:02d}_{sid}", "cue": cue, **SCENES[scene], "actors": list(actors), "camera": camera, **kw}
    if vfx: sh["vfx"] = list(vfx)
    if crowds: sh["crowds"] = list(crowds)
    shots.append(sh); return sh

at = lambda c: (CUE.__setitem__(0, c) or c)
asleep = E((None, "sleep"))
hx = lambda i: HX[i]
SIDE = 24                                                     # camera x offset for a three-quarter view of the stairs

# ================================================================ 1-7: the world and its one rule
S("world", at(w(1)), "day", [A("chinti", 3.5, 6, 205, "neutralTalk", talk=True)],
  cam([0, 9, -12], [2, 4.5, 14], to=[10, 18, 60]), vfx=ALL(eyes=asleep), sound="hit")
S("alive", at(w(2)), "day", [], eyesof(1, side=5, dist=20, whip=8),
  vfx=[H(1, eyes=E((None, "sleep"), (w(2, 1), "open"))), H(2, eyes=E((None, "open"))), H(3, eyes=E((None, "open")))], sound="whoosh")
S("sleep", at(w(3)), "day", [], eyesof(2, side=-4, dist=18), vfx=[H(2, eyes=asleep), H(1, eyes=asleep)])
S("yawn", at(w(3, 3)), "day", [], eyesof(3, side=4, dist=18), vfx=[H(3, eyes=E((None, "open"), (w(3, 4), "sleepy"), (w(3, 6), "sleep"))), H(1, eyes=asleep)])
S("chimney", at(w(3, 7)), "day", [], cam([hx(1) + 2.75, 15, HZ], [hx(1) - 6, 7, 20], to=[hx(1) - 4, 9, 14]),
  vfx=[H(1, eyes=E((None, "open"))), PUFF(STEAM_C(1), 14, 5, "#d8d4d0", 0.6)])
S("sneeze", at(w(4)), "day", [], eyesof(2, side=3, dist=19, shake=IMPACT(36)),
  vfx=[H(2, eyes=E((None, "sleepy"), (w(4, 4), "open"))), PUFF([hx(2), 5.6, HZ + 5.2], 16, 5, "#ffffff", 0.7), H(1)])
S("hum", at(w(4, 6)), "day", [], eyesof(4, side=-3, dist=18),
  vfx=[H(4, eyes=E((None, "happy")), look=LOOK((None, (0, 0)), (w(4, 9), (0.4, 0)))), PUFF([hx(4) + 3, 14, HZ], 12, 3, "#bfe6ff", 0.55), H(2), H(1)])
S("rule", at(w(5)), "day", [A("chinti", 1.5, 3, 12, "angryTalk", talk=True, clips=[("pointUp", w(5, 3))])],
  med(1.5, 3, side=-2.5, dist=11), vfx=ALL(), sound="hit")
S("stamp", at(w(6)), "day", [A("chinti", hx(1), STAIR(1, 7)[0][1], 180, "angryTalk", talk=True,
  path=[{"u": 0, "pos": [hx(1), STAIR(1, 7)[0][1]], "y": STAIR(1, 7)[1]}, {"u": 0.45, "pos": [hx(1), STAIR(1, 8)[0][1]], "y": STAIR(1, 8)[1]}, {"u": 1, "pos": [hx(1), STAIR(1, 8)[0][1]], "y": STAIR(1, 8)[1]}],
  clips=[("walk", -1000)])], cam([hx(1), 5.2, -10.6], [hx(1) + 7, 5.8, -3], to=[hx(1) + 5.5, 5.8, -4.5]), vfx=ALL())
S("knows", at(w(7)), "day", [A("chinti", hx(1), STAIR(1, 8)[0][1], 180, "dotSmile", talk=True, path=[{"u": 0, "pos": [hx(1), STAIR(1, 8)[0][1]], "y": STAIR(1, 8)[1]}, {"u": 1, "pos": [hx(1), STAIR(1, 8)[0][1]], "y": STAIR(1, 8)[1]}])],
  eyesof(1, side=5, dist=18), vfx=[H(1, eyes=E((None, "sleepy"), (w(7, 1), "wide"), (w(7, 4), "happy")), look=LOOK((None, (0, -0.3)), (w(7, 1), (0, 0.3)))), H(2), H(3)])

# ================================================================ 8-11: nobody knows how
S("odd", at(w(8)), "day", [A("chinti", 0, 4, 0, "smug", talk=True)], close(0, 4, side=1.5), vfx=ALL())
S("shrug", at(w(9)), "day", [A("pinky", -5, 3, 15, "worried", clips=[("shrugOut", w(9, 3))]), A("bolu", 0, 4.5, 0, "blank", clips=[("shrugOut", w(9, 4))]), A("raju", 5, 3, -15, "deadpan", clips=[("shrugOut", w(9, 5))])],
  med(0, 3, side=2, dist=15), vfx=ALL(), sound="whoosh")
S("nobell", at(w(10)), "day", [], cam([hx(1), 5.0, -5], [hx(1) + SIDE * 0.3, 5.5, 2], to=[hx(1) - 5, 7, 3]),
  vfx=[H(1, eyes=E((None, "open")), look=LOOK((None, (-0.4, 0)), (w(10, 3), (0.4, 0)), (w(10, 6), (-0.4, 0)))), H(2), H(3)])
S("thak", at(w(11)), "day", [A("chinti", hx(1), STAIR(1, 8)[0][1], 180, "bigHappy", talk=True, path=[{"u": 0, "pos": [hx(1), STAIR(1, 7)[0][1]], "y": STAIR(1, 7)[1]}, {"u": 0.3, "pos": [hx(1), STAIR(1, 8)[0][1]], "y": STAIR(1, 8)[1]}, {"u": 1, "pos": [hx(1), STAIR(1, 8)[0][1]], "y": STAIR(1, 8)[1]}], clips=[("walk", -1000)])],
  cam([hx(1), 6, -10.5], [hx(1) + 9, 6.5, -2], to=[hx(1) + 7.5, 6.5, -3.5], shake=IMPACT(20)),
  vfx=[H(1, eyes=E((None, "sleepy"), (w(11, 2), "wide"), (w(11, 5), "happy"))), PUFF(STEAM_C(1), 14, 5, "#d8d4d0", 0.6)], sound="hit")

# ================================================================ 12-19: Chinti, his tiny feet and the nine stairs
S("small", at(w(12)), "day", [A("chinti", 0, 4, 0, "worried", talk=True, clips=[("shrugOut", w(12, 5))]), A("raju", 5, 2, -30, "smug"), A("bolu", -5, 2, 30, "happyArcs")],
  med(0, 4, side=-2.5, dist=11), vfx=ALL())
S("eachstair", at(w(13)), "day", [A("chinti", hx(1), STAIR(1, 0)[0][1], 180, "neutralTalk", talk=True, path=climb(1, 0.0, 0.95, 0, 8), clips=[("walk", -1000)])],
  cam([hx(1), 3, -6], [hx(1) + SIDE * 0.5, 4.5, 4], to=[hx(1) + SIDE * 0.5, 7.5, -1]), vfx=ALL())
S("nine", at(w(14)), "day", [A("chinti", hx(1) + 6, 3, -90, "neutralTalk", talk=True, clips=[("pointUp", w(14, 6))])],
  cam([hx(1) + 1, 4, -6], [hx(1) + 17, 5, 4], to=[hx(1) + 15, 5, 3]), vfx=ALL(), sfx=[{"type": "click", "word": w(14, 5)}, {"type": "click", "word": w(14, 7)}])
S("jump", at(w(15)), "day", [A("raju", hx(3) - 1, 3, 180, "bigHappy", clips=[("runLeaning", -1000)], path=[{"u": 0, "pos": [hx(3) - 1, 2], "y": 0}, {"u": 0.3, "pos": [hx(3) - 1, STAIR(3, 2)[0][1]], "y": STAIR(3, 2)[1]}, {"u": 0.55, "pos": [hx(3) - 1, STAIR(3, 6)[0][1]], "y": STAIR(3, 6)[1]}, {"u": 0.8, "pos": [hx(3) - 1, STAIR(3, 8)[0][1] - 1.2], "y": 8.4}, {"u": 1, "pos": [hx(3) - 1, HZ + 3.5], "y": 5.0}], blink=False),
   A("pinky", hx(2) + 1, 3, 180, "laugh", clips=[("runLeaning", -1000)], path=[{"u": 0, "pos": [hx(2) + 1, 2], "y": 0}, {"u": 0.5, "pos": [hx(2) + 1, STAIR(2, 5)[0][1]], "y": STAIR(2, 5)[1]}, {"u": 0.85, "pos": [hx(2) + 1, HZ + 6], "y": 8.0}, {"u": 1, "pos": [hx(2) + 1, HZ + 3.5], "y": 5.0}])],
  cam([0, 5, -7], [0, 7, 22], to=[-3, 9, 19]), vfx=ALL(), sound="whoosh")
S("raju_says", at(w(16)), "day", [A("raju", 2.5, 3, -150, "smug", talk=True, clips=[("pointUp", w(16, 1))]), A("chinti", -2.5, 2.5, 30, "deadpan")],
  cam([0, 4.3, 3], [4.5, 4.6, 12], whip=-6), vfx=ALL())
S("everyone", at(w(16, 5)), "day", [A("chinti", 0, 3, 0, "deadpan"), A("raju", -4, 2, 60, "laugh", clips=[("pointUp", w(16, 6))]), A("pinky", 4, 2, -60, "laugh", clips=[("pointUp", w(16, 7))]), A("bolu", 0, -1, 0, "laugh")],
  med(0, 3, side=0, dist=13, push=0.12), vfx=ALL(), crowds=[kidscrowd([-14, -2, 14, 0], 8, "fire", 0, "cheer", 4)])

# ================================================================ 20-23: dadi, the race, the jump
KC = lambda: (cam([-3, 4.0, -3.4], [9.6, 4.5, 2.6], fov=40, to=[8.4, 4.5, 2.1]))
S("dadi", at(w(17)), "kitchen", [A("dadi", -4, -3, 40, "dotSmile", talk=True, clips=[("pointUp", w(17, 3))]), A("chinti", -3.5, -5.8, -70, "blank")], KC())
S("dadi_says", at(w(18)), "kitchen", [A("dadi", -4, -3, 40, "dotSmile", talk=True), A("chinti", -3.5, -5.8, -70, "blank")], cam([-4, 4.7, -3], [3.5, 4.8, 3.8], fov=40, to=[2.8, 4.8, 3.2]))
S("laugh", at(w(19)), "kitchen", [A("dadi", -4, -3, 40, "laugh"), A("chinti", -3.5, -5.8, -70, "laugh", talk=True)], cam([-3.5, 4.2, -4.2], [8, 4.6, 3.2], fov=40, to=[7, 4.6, 2.8]))
S("race", at(w(20)), "day", [A("pinky", -9, 8, 0, "bigHappy"), A("bolu", -3, 8, 0, "bigHappy"), A("raju", 3, 8, 0, "smug"), A("chinti", 9, 8, 0, "worried")],
  cam([0, 4.4, 8], [-2, 3.2, 26], whip=7, to=[2, 3.6, 22]), vfx=ALL(), sound="whoosh")
S("run", at(w(21)), "day", [A("raju", 3, 8, 180, "bigHappy", to=[3, -1], clips=[("runLeaning", -1000)]), A("pinky", -9, 9, 180, "laugh", to=[-9, 0], clips=[("runLeaning", -1000)]),
  A("bolu", -3, 10, 180, "bigHappy", to=[-3, 1], clips=[("runLeaning", -1000)]), A("chinti", 9, 10, 180, "worried", to=[9, 3], clips=[("runLeaning", -1000)])],
  track([0, 4, 0], [6, 5.5, 20], [0, 0, -8]), vfx=ALL(), crowds=[kidscrowd([-14, 6, 14, 14], 10, "fire", 180, "cheer", 2, walk=1.0, run=True, walkDir=180)])
def jumper(ch, i, face, lag=0.0):
    s5, s8 = STAIRH(HX[i] + 1, HZ, 5), STAIRH(HX[i] + 1, HZ, 8)
    return A(ch, HX[i] + 1, 3, 180, face, clips=[("runLeaning", -1000)], path=[{"u": 0, "pos": [HX[i] + 1, 2], "y": 0}, {"u": 0.5, "pos": s5[0], "y": s5[1]},
        {"u": 0.75, "pos": [HX[i] + 1, s8[0][1] - 0.2], "y": 7.0}, {"u": 1, "pos": [HX[i] + 1, HZ + 3.5], "y": 5.0}], blink=False)
S("skipall", at(w(22)), "day", [jumper("pinky", 2, "laugh"), jumper("raju", 3, "bigHappy"), jumper("bolu", 4, "laugh")],
  cam([0, 6, -8], [0, 8, 26], to=[-4, 9, 22]), vfx=[H(1, eyes=E((None, "open"), (w(22, 7), "worried"))), H(2, eyes=E((None, "open"), (w(22, 7), "worried"))), H(3, eyes=E((None, "open"), (w(22, 7), "worried"))), H(4), H(5)])
S("untouched", at(w(22, 7)), "day", [], cam([hx(3), 6.5, HZ + 8], [hx(3) + 9, 7.5, HZ + 22], to=[hx(3) + 8, 8, HZ + 20]),
  vfx=[H(3, eyes=E((None, "worried"), (w(22, 9), "sad")), look=LOOK((None, (0, 0.4)))), H(1), H(2)])
S("nine_thak", at(w(23)), "day", [A("chinti", hx(1), STAIR(1, 0)[0][1], 180, "grittedAngry", path=climb(1, 0.0, 0.92, 0, 8), clips=[("walk", -1000)])],
  cam([hx(1), 3, -6], [hx(1) - 14, 5, 6], to=[hx(1) - 13, 8, 0]), vfx=ALL(),
  sfx=[{"type": "click", "word": w(23, 5)}, {"type": "click", "word": w(23, 7)}])

# ================================================================ 24-27: the night the houses stood up
NIGHT_STAND = lambda i, wd, hz=HZ, to=3.0: LIFT((None, 0), (wd, 0), (wd + 1, to))
S("quake", at(w(24)), "night", [], cam([0, 9, HZ], [4, 6, 42], to=[0, 8, 40], shake=RUMBLE(20, 50)),
  vfx=ALL(eyes=E((None, "sleep"), (w(24, 3), "sleepy"))), sound="hit")
S("thak3", at(w(25)), "night", [], cam([0, 2, HZ], [-4, 2.5, 30], to=[-2, 3, 27], shake=IMPACT(F(w(25, 0))) + IMPACT(F(w(25, 1))) + IMPACT(F(w(25, 2)))),
  vfx=[H(1, eyes=E((None, "sleepy"), (w(25, 2), "worried"))), H(2, eyes=E((None, "sleepy"), (w(25, 0), "wide")), lift=LIFT((None, 0), (w(25, 0), 0), (w(25, 0) + 1, 3.0))),
       H(3, eyes=E((None, "sleepy"), (w(25, 1), "wide")), lift=LIFT((None, 0), (w(25, 1), 0), (w(25, 1) + 1, 3.0))),
       H(4, eyes=E((None, "sleepy"), (w(25, 2), "wide")), lift=LIFT((None, 0), (w(25, 2), 0), (w(25, 2) + 1, 3.0))),
       H(5, eyes=E((None, "sleepy"), (w(25, 2), "wide")), lift=LIFT((None, 0), (w(25, 2), 0), (w(25, 2) + 1, 3.0)))], sound="hit")
def LEAVE(i, start, end_w, zend=-75):
    return H(i, eyes=E((None, "worried")), lift=[{"f": 0, "v": 3.0}], keys=KEYS((None, HX[i], HZ, 0), (start, HX[i], HZ, 0), (start + 2, HX[i], HZ, 180), (end_w, HX[i], zend, 180)))
S("leave", at(w(26)), "night", [], cam([0, 9, -30], [3, 12, 52], to=[0, 14, 62]),
  vfx=[H(1, eyes=E((None, "sad")), look=LOOK((None, (0.4, 0)))), LEAVE(2, w(26, 2), w(27)), LEAVE(3, w(26, 2), w(27)), LEAVE(4, w(26, 3), w(27)), LEAVE(5, w(26, 3), w(27))])
FAR = lambda i, z0=-75, z1=-110, end=None, yaw=180: H(i, eyes=E((None, "worried")), lift=[{"f": 0, "v": 3.0}], keys=KEYS((None, HX[i], z0, yaw), (end, HX[i], z1, yaw)))
S("pajamas", at(w(27)), "night", [A("chinti", 8, 14, 180, "blank"), A("raju", 2, 13, 180, "blank"), A("pinky", -4, 14, 180, "worried"), A("bolu", -10, 13, 180, "hollowShock")],
  cam([0, 8, -20], [5, 5.5, 31], to=[2, 6, 28]), vfx=[H(1, eyes=E((None, "sad")), look=LOOK((None, (0.4, 0)))), FAR(2, end=w(28)), FAR(3, end=w(28)), FAR(4, end=w(28)), FAR(5, end=w(28))],
  crowds=[kidscrowd([-18, 10, 18, 20], 10, "water", 180, "worried", 6)])
S("rope", at(w(28)), "night", [A("raju", hx(3), 0, 180, "grittedAngry", clips=[("reachForward", w(28, 0))], path=[{"u": 0, "pos": [hx(3), 0]}, {"u": 1, "pos": [hx(3), 2.5]}])],
  cam([hx(3), 4.2, -3], [hx(3) + 6, 5, 8], to=[hx(3) + 5, 5, 7]),
  vfx=[{"type": "props", "items": [{"shape": "box", "pos": [0, 3.2, -8], "size": [0.2, 0.2, 16], "color": "#c9a46a"}], "follow": 0},
       H(3, eyes=E((None, "worried")), lift=[{"f": 0, "v": 3.0}], keys=KEYS((None, hx(3), -18, 180), (w(28, 7), hx(3), -60, 180)))])
S("snap", at(w(28, 7)), "night", [A("raju", hx(3), 2.5, 180, "blank", talk=False)],
  close(hx(3), 2.5, side=-2, dist=7.5), vfx=[{"type": "props", "items": [{"shape": "box", "pos": [0.3, 3.0, -1.0], "size": [0.2, 0.2, 2.2], "color": "#c9a46a"}], "follow": 0}], sound="hit")

# ================================================================ 29-31: nothing stops them
S("pinky_runs", at(w(29)), "night", [A("pinky", -6, 20, 180, "scream", clips=[("runLeaning", -1000)], path=[{"u": 0, "pos": [-6, 20]}, {"u": 1, "pos": [0, -4]}])],
  cam([0, 4.2, 6], [8, 5, 28], to=[7, 5, 18]), vfx=[FAR(2, -100, -60, end=w(29, 6)), FAR(3, -100, -60, end=w(29, 6))])
S("pinky_stands", at(w(29, 6)), "night", [A("pinky", 0, 8, 0, "hollowShock", clips=[("shrugOut", w(29, 7))])],
  cam([0, 5, 8], [0, 6, 33], to=[0, 7, 30]),
  vfx=[H(2, eyes=E((None, "sad")), lift=[{"f": 0, "v": 3.0}], keys=KEYS((None, -13, -45, 0), (w(30), -13, 20, 0))), H(3, eyes=E((None, "sad")), lift=[{"f": 0, "v": 3.0}], keys=KEYS((None, 13, -45, 0), (w(30), 13, 20, 0)))])
S("bolu_yells", at(w(30)), "night", [A("bolu", 0, 6, 0, "scream", talk=True, clips=[("armsUp", w(30, 3))])], close(0, 6, side=1.2, dist=7.5), sound="hit")
S("no_ears", at(w(30, 5)), "night", [A("bolu", 0, 8, 180, "worried", clips=[("armsUp", -1000)])],
  cam([0, 8, -20], [6, 7, 28], to=[4, 8, 26]), vfx=[FAR(4, -35, -100, end=w(31)), FAR(5, -45, -110, end=w(31))])
S("far", at(w(31)), "night", [A("bolu", 0, 8, 180, "hollowShock"), A("chinti", 6, 8, 180, "blank")], cam([0, 12, -150], [4, 9, 36], fov=40, to=[3, 10, 40]),
  vfx=[FAR(2, -110, -160, end=w(32)), FAR(3, -60, -150, end=w(32)), FAR(4, -100, -170, end=w(32)), FAR(5, -110, -170, end=w(32))])

# ================================================================ 32-35: the memory, and the twist
S("remember", at(w(32)), "night", [A("chinti", 0, 4, 0, "blank", talk=True)], close(0, 4, side=-1.2, dist=8, whip=6))
S("words", at(w(33)), "night", [A("chinti", 0, 4, 0, "dotSmile", talk=True)], close(0, 4, side=1.5, dist=7.5), sound="hit")
def SEEK(i, z, dir_=1): return H(i, eyes=E((None, "sad")), look=LOOK((None, (-0.4, 0.2)), (w(34, 3), (0.4, 0.2)), (w(34, 6), (-0.4, 0))), lift=[{"f": 0, "v": 3.0}],
                                keys=KEYS((None, HX[i], z, 160 * dir_), (w(34, 4), HX[i], z, 200 * dir_), (w(35), HX[i], z, 170 * dir_)))
S("seeking", at(w(34)), "night", [A("chinti", 4, 12, 180, "worried")], cam([0, 9, -60], [4, 7, 36], to=[2, 9, 34]),
  vfx=[SEEK(2, -62), SEEK(3, -58, -1), SEEK(4, -64), SEEK(5, -60, -1)])
S("nobody", at(w(35)), "night", [], cam([19, 10.2, -53], [23, 9, -36], to=[22, 9.2, -38]),
  vfx=[H(3, eyes=E((None, "sad")), look=LOOK((None, (0.4, 0.2)), (w(35, 3), (-0.4, 0.2)), (w(35, 5), (0, 0.4))), lift=[{"f": 0, "v": 3.0}], pos=[19, -58], yaw=0)])

# ================================================================ 36-47: Chinti tells the houses
HZ2 = -45                                                      # the far field: houses wait here, standing
def STAND(i, hz=HZ2, eyes="sad", **kw):
    v = H(i, eyes=E((None, eyes)), lift=[{"f": 0, "v": 3.0}], pos=[HX[i], hz], yaw=0)
    v.update(kw)
    if "lift" in kw and kw["lift"] is None: v["lift"] = [{"f": 0, "v": 0.0}]     # lift=None means: seated
    return v
S("run2", at(w(36)), "night", [A("chinti", 19, 12, 180, "grittedAngry", to=[19, -22], clips=[("runLeaning", -1000)])],
  track([19, 3.5, 4], [25, 3, 18], [0, 0, -26]), vfx=[STAND(3), STAND(2), STAND(4)], sound="whoosh")
def stairs_here(x, hz, step, L): return STAIRH(x, hz, step, L)
low = STAIRH(19, HZ2, 0, 3.0)
S("toohigh", at(w(37)), "night", [A("chinti", 19, low[0][1] + 0.9, 180, "worried", talk=True, clips=[("handUpQuick", w(37, 5))],
  path=[{"u": 0, "pos": [19, low[0][1] + 0.9], "y": 0}, {"u": 0.45, "pos": [19, low[0][1] + 0.9], "y": 0}, {"u": 0.6, "pos": [19, low[0][1] + 0.9], "y": 1.1}, {"u": 0.8, "pos": [19, low[0][1] + 0.9], "y": 0}])],
  cam([19, 3.4, low[0][1]], [27, 3.8, low[0][1] + 12], to=[26, 3.8, low[0][1] + 10]), vfx=[STAND(3)])
S("again", at(w(38)), "night", [A("chinti", 19, low[0][1] + 0.9, 180, "grittedAngry", clips=[("armsUp", w(38, 3))],
  path=[{"u": 0, "pos": [19, low[0][1] + 0.9], "y": 0}, {"u": 0.45, "pos": [19, low[0][1] + 0.9], "y": 0}, {"u": 0.75, "pos": [19, low[0][1]], "y": low[1]}, {"u": 1, "pos": [19, low[0][1]], "y": low[1]}])],
  cam([19, 3.4, low[0][1]], [13, 4, low[0][1] + 11], to=[14, 4.5, low[0][1] + 10]), vfx=[STAND(3)])
upk = lambda step: STAIRH(19, HZ2, step, 3.0)
S("up", at(w(39)), "night", [A("chinti", 19, upk(0)[0][1], 180, "grittedAngry", clips=[("walk", -1000)],
  path=[{"u": round(0.1 + 0.6 * k / 8, 3), "pos": [19, upk(k)[0][1]], "y": upk(k)[1]} for k in range(9)] + [{"u": 1, "pos": [19, upk(8)[0][1]], "y": upk(8)[1]}])],
  cam([19, 6, HZ2 + 2], [31, 7, HZ2 + 18], to=[28, 11, HZ2 + 12], shake=IMPACT(F(w(40)))),
  vfx=[STAND(3, eyes="sad")], sfx=[{"type": "pop_soft", "word": w(39, 0)}, {"type": "pop_soft", "word": w(39, 1)}, {"type": "pop_soft", "word": w(39, 2)}], sound="hit")
S("sit", at(w(41)), "night", [A("chinti", 19, upk(8)[0][1], 180, "dotSmile", path=[{"u": 0, "pos": [19, upk(8)[0][1]], "y": upk(8)[1]}, {"u": 1, "pos": [19, upk(8)[0][1]], "y": upk(8)[1] - 3.0}])],
  cam([19, 8, HZ2 + 2], [34, 9, HZ2 + 20], to=[30, 7, HZ2 + 18]),
  vfx=[H(3, eyes=E((None, "wide"), (w(41, 3), "happy"), (w(41, 6), "sleepy")), pos=[19, HZ2], yaw=0, lift=LIFT((None, 3.0), (w(41, 3), 3.0), (w(41, 6), 0.0))), PUFF([19, 17, HZ2 - 1.8], 14, 5, "#d8d4d0", 0.6)])
S("second", at(w(42)), "night", [A("chinti", -19, STAIRH(-19, HZ2, 0, 3.0)[0][1], 180, "grittedAngry", clips=[("walk", -1000)], path=[{"u": round(0.05 + 0.9 * k / 8, 3), "pos": [-19, STAIRH(-19, HZ2, k, 3.0)[0][1]], "y": STAIRH(-19, HZ2, k, 3.0)[1]} for k in range(9)])],
  cam([-19, 6, HZ2 + 2], [-33, 8, HZ2 + 18], to=[-30, 9, HZ2 + 14]), vfx=[STAND(2, eyes="sad"), STAND(3, eyes="happy", lift=None)])
S("third", at(w(42, 3)), "night", [A("chinti", -38, STAIRH(-38, HZ2, 0, 3.0)[0][1], 180, "grittedAngry", clips=[("walk", -1000)], path=[{"u": round(0.05 + 0.9 * k / 8, 3), "pos": [-38, STAIRH(-38, HZ2, k, 3.0)[0][1]], "y": STAIRH(-38, HZ2, k, 3.0)[1]} for k in range(9)])],
  cam([-38, 6, HZ2 + 2], [-24, 8, HZ2 + 18], to=[-26, 9, HZ2 + 14]), vfx=[STAND(4, eyes="sad"), H(2, eyes=E((None, "happy")), pos=[-19, HZ2], yaw=0)])
S("every", at(w(42, 6)), "night", [A("chinti", 38, STAIRH(38, HZ2, 0, 3.0)[0][1], 180, "neutralTalk", talk=True, clips=[("walk", -1000)], path=[{"u": round(0.05 + 0.9 * k / 8, 3), "pos": [38, STAIRH(38, HZ2, k, 3.0)[0][1]], "y": STAIRH(38, HZ2, k, 3.0)[1]} for k in range(9)])],
  cam([38, 6, HZ2 + 2], [26, 8, HZ2 + 20], to=[28, 9, HZ2 + 16]), vfx=[STAND(5, eyes="sad"), H(4, eyes=E((None, "happy")), pos=[-38, HZ2], yaw=0)])

# ================================================================ 43-52: morning, and the street learns
CHIM = lambda: [PUFF(STEAM_C(i), 10, 4.5, "#e8e2dc", 0.55) for i in (1, 2, 3)]
S("dawn", at(w(43)), "dawn", [], cam([0, 9, HZ], [6, 7, 36], to=[2, 12, 70]),
  vfx=ALL(eyes=E((None, "sleepy"), (w(43, 3), "happy"))) + CHIM(), sound="whoosh")
S("silent", at(w(44)), "dawn", [A("chinti", 8, 5, 0, "dotSmile"), A("raju", 2.5, 4.5, 0, "blank"), A("pinky", -3, 5, 0, "blank"), A("bolu", -8.5, 4.5, 0, "blank")],
  med(0, 5, side=0, dist=14, push=0.12), vfx=ALL(eyes=E((None, "happy"))) + CHIM(), crowds=[kidscrowd([-16, 1, 16, 8], 12, "water", 0, "stunned", 9)])
S("raju_steps", at(w(45)), "dawn", [A("raju", hx(3) + 1, 4, 180, "blank", clips=[("walk", -1000)],
  path=[{"u": 0, "pos": [hx(3) + 1, 4]}, {"u": 0.12, "pos": [hx(3) + 1, STAIR(3, 0)[0][1] + 1.2], "y": 0}] + [{"u": round(0.2 + 0.7 * k / 8, 3), "pos": [hx(3) + 1, STAIR(3, k)[0][1]], "y": STAIR(3, k)[1]} for k in range(9)])],
  cam([hx(3), 4.5, -2], [hx(3) + 14, 6, 14], to=[hx(3) + 12, 9, 6]), vfx=ALL(eyes=E((None, "open"))), sound="whoosh")
top3 = STAIR(3, 8)
S("hello", at(w(46)), "dawn", [A("raju", hx(3) + 1, top3[0][1], 180, "dotSmile", talk=True, path=[{"u": 0, "pos": [hx(3) + 1, top3[0][1]], "y": top3[1]}, {"u": 1, "pos": [hx(3) + 1, top3[0][1]], "y": top3[1]}])],
  cam([hx(3) + 1, 8.0, top3[0][1]], [hx(3) + 9, 7.5, top3[0][1] + 8], to=[hx(3) + 7, 7.5, top3[0][1] + 7]),
  vfx=[H(3, eyes=E((None, "sleepy"), (w(46, 2), "wide"), (w(47), "happy")), look=LOOK((None, (0, 0.3)))), H(1), H(2)] + [PUFF(STEAM_C(3), 12, 5, "#e8e2dc", 0.6)], sfx=[{"type": "pop_soft", "word": w(47)}], sound="hit")
def slowclimb(ch, i, u0, face):
    return A(ch, HX[i] + 1, 3, 180, face, clips=[("walk", -1000)],
             path=[{"u": 0, "pos": [HX[i] + 1, 3]}, {"u": u0, "pos": [HX[i] + 1, STAIR(i, 0)[0][1] + 1.2], "y": 0}] + [{"u": round(u0 + (0.95 - u0) * k / 8, 3), "pos": [HX[i] + 1, STAIR(i, k)[0][1]], "y": STAIR(i, k)[1]} for k in range(9)])
S("now", at(w(48)), "dawn", [slowclimb("pinky", 2, 0.12, "dotSmile"), slowclimb("raju", 3, 0.2, "happyArcs"), slowclimb("bolu", 4, 0.28, "dotSmile")],
  cam([-2, 6, -6], [0, 9, 30], to=[-4, 11, 28]), vfx=ALL(eyes=E((None, "happy"))) + CHIM(), crowds=[])
S("last", at(w(49)), "dawn", [slowclimb("raju", 3, 0.1, "deadpan"), A("chinti", 5, 6, 180, "laugh", clips=[("cheerLoop", w(49, 3))]), A("pinky", -2, 6, 180, "laugh"), A("bolu", 0, 7, 180, "laugh")],
  cam([hx(3) - 2, 5, -2], [hx(3) - 10, 6, 28], to=[hx(3) - 12, 9, 26]), vfx=ALL(eyes=E((None, "happy"))) + CHIM(), sound="hit")

# ================================================================ write out
story = {"audio": "audio/aakhri-seedhi.wav", "names": [], "sfx": [], "endHoldFrames": 36, "shots": shots}
json.dump(story, open(os.path.join(HERE, "story.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(shots), "shots,", sum(1 for s in shots if s.get("vfx")), "with effects; last cue word", shots[-1]["cue"], "of", len(W))
