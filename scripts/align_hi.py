"""Word timings for a Hindi voice-over without a speech model.
Finds the pauses in the recording, matches script phrases (cut at । ! ? , and quotes) to the stretches of speech between pauses
by how long each is, then spreads the words of a phrase over its speech in proportion to their length.
usage: python align_hi.py narration.wav script.txt words.json [asr_words.json]
asr_words.json (from align.py) is optional: its confidently matched words act as anchors."""
import sys, json, re, wave
import numpy as np

wav, script_path, out = sys.argv[1:4]
w = wave.open(wav); sr = w.getframerate(); ch = w.getnchannels()
a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
if ch > 1: a = a.reshape(-1, ch).mean(1)
hop = sr // 100; n = len(a) // hop
db = 20 * np.log10(np.sqrt((a[: n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
voiced = db > -50
# speech segments, merging gaps shorter than 0.12 s
segs, s = [], None
for i, v in enumerate(voiced):
    if v and s is None: s = i
    if (not v) and s is not None: segs.append([s, i]); s = None
if s is not None: segs.append([s, n])
merged = []
for x in segs:
    if merged and x[0] - merged[-1][1] < 4: merged[-1][1] = x[1]
    else: merged.append(x)
segs = [(x[0] / 100, x[1] / 100) for x in merged if x[1] - x[0] >= 8]
speech_end = segs[-1][1]

# script -> words (with the phrase each belongs to)
PUNCT = re.compile("[\u0964\u0965.,!?;:\"\u201c\u201d\u2018\u2019'\u2026\\-\u2013\u2014()]")
words, chunk_of, cid = [], [], 0
for line in [l for l in open(script_path, encoding="utf-8").read().split("\n") if l.strip()]:
    for tok in line.split():
        if not PUNCT.sub("", tok): continue
        words.append(tok); chunk_of.append(cid)
        if re.search("[\u0964\u0965.!?,;:]\"?\u201d?$", tok): cid += 1      # a phrase ends here
nch = chunk_of[-1] + 1
cw = np.zeros(nch)
for wd, c in zip(words, chunk_of): cw[c] += len(PUNCT.sub("", wd)) + 1.2       # a word's weight ~ its length
S = len(segs); sd = np.array([b - a_ for a_, b in segs])
# DP: cut the S speech segments into nch consecutive groups so each group's duration is proportional to its phrase's weight
cum = np.concatenate([[0], np.cumsum(sd)]); total = cum[-1]; wcum = np.concatenate([[0], np.cumsum(cw)])
INF = 1e18
rate = total / wcum[-1]
anch = [None] * nch
if len(sys.argv) > 4:
    AS = json.load(open(sys.argv[4], encoding="utf-8"))["words"]; cand = {}; pre = {}
    for i, x in enumerate(AS):
        c = chunk_of[i]; pre.setdefault(c, 0.0)
        if x.get("m"): cand.setdefault(c, []).append(x["t"] - pre[c] * rate)
        pre[c] += len(PUNCT.sub("", words[i])) + 1.2
    anch = [float(np.median(cand[c])) if c in cand else None for c in range(nch)]
    print(f"{sum(a_ is not None for a_ in anch)} of {nch} phrases anchored by the speech model")                                           # seconds of speech per unit of weight
gap = np.array([0.0] + [segs[i][0] - segs[i - 1][1] for i in range(1, S)] + [9.0])      # pause before segment i
dp = np.full((nch + 1, S + 1), INF); bk = np.zeros((nch + 1, S + 1), int); dp[0, 0] = 0
for i in range(1, nch + 1):
    exp_ = (wcum[i] - wcum[i - 1]) * rate
    for j in range(i, S - (nch - i) + 1):
        for k in range(max(i - 1, j - 14), j):                      # one phrase spans at most 14 pieces
            if dp[i - 1, k] >= INF: continue
            got = cum[j] - cum[k]
            c = dp[i - 1, k] + np.log((got + 0.08) / (exp_ + 0.08)) ** 2
            c += 0.6 * max(0.0, 0.22 - gap[k]) / 0.22 if i > 1 else 0                      # cutting where there is hardly a pause
            c += sum(0.5 for m in range(k + 1, j) if gap[m] > 0.42)
            if anch[i - 1] is not None: c += 2.5 * min(1.0, ((segs[k][0] - anch[i - 1]) / 0.7) ** 2)                         # keeping a clear pause inside one phrase
            if c < dp[i, j]: dp[i, j], bk[i, j] = c, k
j, groups = S, []
for i in range(nch, 0, -1):
    k = bk[i, j]; groups.append((k, j)); j = k
groups.reverse()
print(f"{len(words)} words in {nch} phrases, {S} stretches of speech; DP cost {dp[nch, S]:.4f}")
res = [None] * len(words)
for c, (k, j) in enumerate(groups):
    idx = [i for i, cc in enumerate(chunk_of) if cc == c]
    parts = segs[k:j]; dur = np.array([b - a_ for a_, b in parts]); tot = dur.sum()
    lens = np.array([len(PUNCT.sub("", words[i])) + 1.2 for i in idx]); edge = np.concatenate([[0], np.cumsum(lens)]) / lens.sum() * tot
    def at(x):                                                      # x seconds of speech into this phrase -> clock time
        for (a_, b), d in zip(parts, dur):
            if x <= d + 1e-9: return a_ + x
            x -= d
        return parts[-1][1]
    for m, i in enumerate(idx): res[i] = (at(edge[m]), at(edge[m + 1]))
out_words = [{"w": words[i], "t": round(res[i][0], 3), "end": round(res[i][1], 3)} for i in range(len(words))]
json.dump({"speech_end": round(speech_end, 3), "words": out_words}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"speech ends at {speech_end:.2f} s")
