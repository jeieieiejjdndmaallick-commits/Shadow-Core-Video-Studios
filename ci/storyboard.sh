set -ex
P=projects/aakhri-seedhi
npm install --no-audit --no-fund
npm rebuild esbuild || true
python -m pip install -q -r requirements.txt
python $P/make_story.py
npx tsx scripts/build-video.ts $P
npx tsx scripts/storyboard.ts $P
N=$(python -c "import json;print(len(json.load(open('$P/storyboard.json'))['captions']))")
rm -rf out; mkdir -p out/board ci_out/board
i=0
while [ $i -lt $N ]; do
  j=$((i+16)); [ $j -ge $N ] && j=$((N-1))
  npx remotion render src/index.ts Final out/b_$i --props=$P/storyboard.json --sequence --image-format=jpeg --gl=swangle --concurrency=1 --timeout=180000 --frames=$i-$j
  i=$((j+1))
done
python - << 'PY'
import glob, re, shutil, os
for d in glob.glob("out/b_*"):
    for f in glob.glob(d + "/element-*"):
        n = int(re.findall(r"\d+", os.path.basename(f))[0]); shutil.copy(f, "out/board/%03d.jpeg" % n)
print(len(os.listdir("out/board")), "frames")
PY
python scripts/board_sheet.py $P out/board ci_out/storyboard.jpg
cp out/board/*.jpeg ci_out/board/
cp $P/beats.md ci_out/beats.md
