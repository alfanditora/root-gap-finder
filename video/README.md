# Demo video (Remotion)

A 100-second, 1920x1080, 30 fps video with on-screen captions and a soft background sound. It is separate from the Python code.

Every number and name in the video is read from the repo by `scripts/extract-data.mjs`: both baseline tables (fraction pack only and all six
packs), the guesser limit, the pack list and the Relate feature list from `../README.md`, skill/misconception/question names from `../packs/*/*.csv`, and the
licence from `../LICENSE`; the class 11A plan and skill-map layouts from `../assets/screens/plan-11A-layout.json` and `map-11A-layout.json`. Nothing is typed by hand, so if the README changes, re-render and the video follows.
The only fixed text is the script itself (for example the two example students with 6/10, labelled "made-up").

## Render

Needs Node 18+ and the Python app installed (see the main README).

```
# 1. Screenshots of the real web page (Playwright). Start the web page first, in another terminal:
#      rootgap serve --db data/classes.rl --port 8765
cd video
npm install
npx playwright install chromium
npm run screens          # home, class view, 11A plan, skill map, retest, enter answers, low-score student, print: ../assets/screens/
                         # it also fails if any SVG label is cut off or overlapping, or a page scrolls sideways
node scripts/write_paths.mjs http://127.0.0.1:8766   # clicks every write path; run it on a server over a COPY of the store

# 2. Make the background sound (Python standard library only): public/ambient.wav, 100 s
python scripts/make-ambient.py

# 3. Read the data and render (H.264 video, AAC audio) to out/rootgap-demo.mp4
npm run render
```

`npm run studio` opens a live preview. Remotion downloads its own headless Chrome on first render.

## Check the result

```
ffprobe out/rootgap-demo.mp4                                   # one h264 and one aac stream, 100 s
python scripts/check_audio.py out/rootgap-demo.mp4             # volumedetect; fails unless peak -8..-4 dB, mean -23..-17 dB
for t in 8 38 57 76 93; do ffmpeg -ss $t -i out/rootgap-demo.mp4 -frames:v 1 frame-$t.png; done
```

## Notes
- Scenes: 1 same score, different gap (fractions); 2 the problem; 3 the graph, from a wrong trig answer through an algebra
  misconception and skill to a fraction-pack skill, then a slow zoom on the real class 11A skill map; 4 the real 11A plan
  page, zooming slowly on the T04 > A05 > F03 diagram, then the "How Relate found this" box for 3 s; 5 six packs, own quiz, retest; 6 both baseline results, where the simple method wins on "found";
  7 Relate features, repo link, "Made-up students. New packs not teacher-reviewed. MIT."
- Sound: `scripts/make-ambient.py` synthesizes slow sine-wave chords (no recorded or downloaded music, no voice), peak
  -6 dBFS and mean about -20 dB, fade in 2 s, fade out 3 s: a low bed plus a warm pad at 200-2000 Hz with a slow pulse,
  so it is heard on phone speakers. Remotion mixes it into the MP4 as AAC; `npm run render` then runs `check_audio.py`.
- Font: Inter (SIL Open Font License 1.1), the same local file as the web page. `extract-data.mjs` copies
  `../rootgap/static/fonts/inter-latin-wght-normal.woff2` to `public/fonts/`, and `src/Video.tsx` loads it with
  `FontFace` before any frame is drawn (no network).
- Scene 2 makes no policy claim: "A score hides why. Teachers need to see which earlier skill is missing."
- The repo link shown at the end is https://github.com/alfanditora/root-gap-finder (set in `scripts/extract-data.mjs`).
