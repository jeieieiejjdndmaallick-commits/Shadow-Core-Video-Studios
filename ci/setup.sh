set -ex
P=projects/aakhri-seedhi
npm install --no-audit --no-fund
npm rebuild esbuild || true
python -m pip install -q -r requirements.txt
export ALIGN_LANG=hi WHISPER_MODEL=medium
python scripts/align.py $P/audio/narration.wav $P/script.txt $P/words.json | tee ci_out/align.txt
python scripts/voice_check.py $P/audio/narration.wav $P/words.json | tee ci_out/voice_check.txt || true
npx tsx scripts/sheet-props.ts $P sheet.cast
npx remotion still src/index.ts CastSheet ci_out/cast.png --props=$P/sheet.json --gl=swangle --timeout=180000
npx tsx scripts/sheet-props.ts $P sheet.faces
npx remotion still src/index.ts FaceSheet ci_out/faces.png --props=$P/sheet.json --gl=swangle --timeout=180000
