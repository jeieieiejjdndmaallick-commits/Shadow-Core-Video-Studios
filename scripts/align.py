"""Word timestamps for a narration, aligned to the written script. Runs locally (faster-whisper).
usage: python align.py <narration.wav> <script.txt> <words.json>
Output: [{"w": <word as written in the script>, "t": start seconds, "end": seconds}], one entry per script word.
Whisper's words are matched to the script's words; script words it missed get interpolated times and are reported."""
import sys, os, json, re, subprocess, difflib, unicodedata
import numpy as np, imageio_ffmpeg
from faster_whisper import WhisperModel

wav, script_path, out = sys.argv[1:4]
raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", wav, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
segs, _ = WhisperModel(os.environ.get("WHISPER_MODEL", "small"), device="cpu", compute_type="int8").transcribe(audio, word_timestamps=True, vad_filter=False, language=os.environ.get("ALIGN_LANG", "en"))
heard = [w for s in segs for w in s.words]
def norm(s):
    s = unicodedata.normalize("NFC", s.lower().replace("’", "'"))
    if os.environ.get("ALIGN_LANG", "en") == "hi":
        # Hindi: keep Devanagari letters and vowel signs, drop punctuation; fold the usual spelling variants (nukta, chandrabindu)
        s = unicodedata.normalize("NFD", s).replace("\u093c", "").replace("\u0901", "\u0902").replace("\u200d", "").replace("\u200c", "")
        return unicodedata.normalize("NFC", re.sub(r"[\u0964\u0965.,!?;:\"\u201c\u201d\u2018\u2019'\u2026\-\u2013\u2014()]", "", s))
    return re.sub(r"[^a-z0-9']", "", s)
script = [w for w in open(script_path, encoding="utf-8").read().split() if norm(w)]
a, b = [norm(w) for w in script], [norm(w.word) for w in heard]

open(out + ".heard.txt", "w", encoding="utf-8").write(" ".join(w.word.strip() for w in heard))

def hi_opcodes(a, b):
    """Hindi: speech models spell words differently from the script, so match words by similarity (global alignment), not by equality."""
    sim = lambda x, y: difflib.SequenceMatcher(None, x, y).ratio() if x and y else 0.0
    n, m, G = len(a), len(b), -0.6
    M = np.array([[sim(x, y) for y in b] for x in a], np.float32)
    S = np.zeros((n + 1, m + 1), np.float32); P = np.zeros((n + 1, m + 1), np.int8)
    S[:, 0] = np.arange(n + 1) * G; S[0, :] = np.arange(m + 1) * G; P[1:, 0] = 1; P[0, 1:] = 2
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d, u, l = S[i - 1, j - 1] + 2 * M[i - 1, j - 1] - 0.8, S[i - 1, j] + G, S[i, j - 1] + G
            if d >= u and d >= l: S[i, j], P[i, j] = d, 0
            elif u >= l: S[i, j], P[i, j] = u, 1
            else: S[i, j], P[i, j] = l, 2
    i, j, pairs = n, m, []
    while i > 0 or j > 0:
        if i > 0 and j > 0 and P[i, j] == 0: pairs.append((i - 1, j - 1)); i -= 1; j -= 1
        elif i > 0 and (j == 0 or P[i, j] == 1): i -= 1
        else: j -= 1
    pairs.reverse()
    mean = float(np.mean([M[x, y] for x, y in pairs])) if pairs else 0.0
    print(f"hindi alignment: {len(pairs)} pairs, mean similarity {mean:.2f}")
    keep = [(x, y) for x, y in pairs if mean < 0.25 or M[x, y] >= 0.3]   # spelled in another script: trust the order alone
    return [("equal", x, x + 1, y, y + 1) for x, y in keep]

times = [None] * len(script)
for tag, i0, i1, j0, j1 in (hi_opcodes(a, b) if os.environ.get("ALIGN_LANG", "en") == "hi" else difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()):
    if tag == "equal":
        for k in range(i1 - i0): times[i0 + k] = (heard[j0 + k].start, heard[j0 + k].end)
    elif tag == "replace" and i1 - i0 == j1 - j0:  # misheard words, same count: keep their timing
        for k in range(i1 - i0): times[i0 + k] = (heard[j0 + k].start, heard[j0 + k].end)
missing = [i for i, t in enumerate(times) if t is None]
for i in missing:  # spread unmatched words evenly between their matched neighbours
    p = next((k for k in range(i - 1, -1, -1) if times[k]), None); n = next((k for k in range(i + 1, len(times)) if times[k] and k not in missing), None)
    t0 = times[p][1] if p is not None else 0.0; t1 = times[n][0] if n is not None else len(audio) / 16000
    run = [k for k in missing if (p is None or k > p) and (n is None or k < n)]
    j = run.index(i); step = (t1 - t0) / len(run)
    times[i] = (t0 + j * step, t0 + (j + 1) * step)
# end of speech = last window above -40 dBFS (trailing silence in the file must not delay the dead stop)
win = 320; n = len(audio) // win
rms = np.sqrt((audio[:n * win].reshape(n, win) ** 2).mean(axis=1) + 1e-12)
loud = np.nonzero(20 * np.log10(rms) > -40)[0]
speech_end = float((loud[-1] + 1) * win / 16000) if len(loud) else len(audio) / 16000
json.dump({"speech_end": round(speech_end, 3), "words": [{"w": w, "t": round(t[0], 3), "end": round(t[1], 3), "m": int(i not in missing)} for i, (w, t) in enumerate(zip(script, times))]}, open(out, "w", encoding="utf-8"), indent=1)
print(f"{len(script)} script words, {len(heard)} heard, {len(missing)} interpolated{': ' + ', '.join(script[i] for i in missing) if missing else ''}; speech ends at {speech_end:.2f} s")
