// Root Gap Finder demo: 1920x1080, 30 fps, 100 s, captions on screen, soft generated background sound (public/ambient.wav).
// Every number and name comes from data.json, which scripts/extract-data.mjs reads from the repo.
import React from "react";
import { AbsoluteFill, Audio, Easing, Img, Sequence, cancelRender, continueRender, delayRender, interpolate, staticFile, useCurrentFrame } from "remotion";
import data from "./data.json";

const FPS = 30;
const s = (sec: number) => Math.round(sec * FPS);
// Scene start/end in seconds, as in the brief.
const SCENES = [0, 10, 22, 40, 65, 80, 95, 100];
export const TOTAL = s(SCENES[SCENES.length - 1]);

const C = { bg: "#f6f8fa", ink: "#14212b", soft: "#4a5a68", green: "#0b6e4f", red: "#b42318", amber: "#fff4d6", line: "#d0d9e2", card: "#ffffff" };
// Inter, the same local file as the web page (public/fonts, copied by extract-data.mjs); frames wait until it is loaded.
const FONT = `Inter, system-ui, "Segoe UI", Roboto, Helvetica, Arial, sans-serif`;
const MONO = `ui-monospace, "Cascadia Mono", Consolas, monospace`;
const fontWait = delayRender("Loading Inter");
new FontFace("Inter", `url(${staticFile("fonts/inter-latin-wght-normal.woff2")}) format("woff2")`, { weight: "100 900" })
  .load()
  .then((face) => { document.fonts.add(face); continueRender(fontWait); })
  .catch((err) => cancelRender(err));

const fadeInOut = (frame: number, len: number, edge = 12) =>
  interpolate(frame, [0, edge, len - edge, len], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
const appear = (frame: number, at: number, dur = 15) =>
  interpolate(frame, [at, at + dur], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });

// Caption bar: one line at a time, timed in seconds inside the scene.
const Captions: React.FC<{ lines: [number, string][] }> = ({ lines }) => {
  const f = useCurrentFrame();
  const current = [...lines].reverse().find(([at]) => f >= s(at));
  if (!current) return null;
  return (
    <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: 150, background: "rgba(20,33,43,0.92)", display: "flex", alignItems: "center", justifyContent: "center", padding: "0 80px" }}>
      <div style={{ color: "white", fontSize: 44, fontWeight: 600, textAlign: "center", lineHeight: 1.2, opacity: appear(f, s(current[0]), 8) }}>{current[1]}</div>
    </div>
  );
};

const Scene: React.FC<{ len: number; children: React.ReactNode; captions: [number, string][] }> = ({ len, children, captions }) => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: C.bg, fontFamily: FONT, color: C.ink, opacity: fadeInOut(f, len) }}>
      <AbsoluteFill style={{ bottom: 150, height: 930 }}>{children}</AbsoluteFill>
      <Captions lines={captions} />
    </AbsoluteFill>
  );
};

// ---------- 1. Same score, different gap ----------
const StudentCard: React.FC<{ name: string; work: string; mistake: string; delay: number }> = ({ name, work, mistake, delay }) => {
  const f = useCurrentFrame();
  const o = appear(f, delay);
  return (
    <div style={{ width: 780, background: C.card, border: `3px solid ${C.line}`, borderRadius: 28, padding: "40px 48px", opacity: o, transform: `translateY(${(1 - o) * 40}px)` }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <div style={{ fontSize: 56, fontWeight: 700 }}>{name}</div>
        <div style={{ fontSize: 88, fontWeight: 800, color: C.green }}>6/10</div>
      </div>
      <div style={{ fontSize: 60, fontWeight: 700, color: C.red, marginTop: 24, opacity: appear(f, delay + s(2.5)) }}>{work}</div>
      <div style={{ fontSize: 40, color: C.soft, marginTop: 18, lineHeight: 1.3, opacity: appear(f, delay + s(3)) }}>{mistake}</div>
    </div>
  );
};
const S1: React.FC<{ len: number }> = ({ len }) => {
  const f = useCurrentFrame();
  return (
    <Scene len={len} captions={[[0, "Two students. Same score."], [3, "Two different mistakes."], [6.5, "Same score, different gap."]]}>
      <div style={{ position: "absolute", top: 60, width: "100%", textAlign: "center", fontSize: 96, fontWeight: 800, opacity: appear(f, s(6)) }}>
        Same score, different gap.
      </div>
      <div style={{ position: "absolute", top: 250, width: "100%", display: "flex", justifyContent: "center", gap: 80 }}>
        <StudentCard name="Student A" work="1/2 + 1/3 = 2/5" mistake={`${data.mistakeA.misconception.replace(/ \(.*\)$/, "")}.`} delay={0} />
        <StudentCard name="Student B" work="1/8 bigger than 1/3" mistake={`${data.mistakeB.misconception.replace(/ \(.*\)$/, "")}.`} delay={s(0.6)} />
      </div>
      <div style={{ position: "absolute", top: 860, width: "100%", textAlign: "center", fontSize: 34, color: C.soft }}>Made-up students</div>
    </Scene>
  );
};

// ---------- 2. The problem (no policy claim) ----------
const S2: React.FC<{ len: number }> = ({ len }) => {
  const f = useCurrentFrame();
  const row = (at: number, text: string, big = false) => (
    <div style={{ fontSize: big ? 96 : 64, fontWeight: big ? 800 : 600, opacity: appear(f, s(at)), transform: `translateX(${(1 - appear(f, s(at))) * -40}px)`, marginBottom: 50, lineHeight: 1.2 }}>{text}</div>
  );
  return (
    <Scene len={len} captions={[[0, "A score hides why a student is wrong."], [5, "Teachers need to see which earlier skill is missing."]]}>
      <div style={{ position: "absolute", left: 160, top: 180, right: 160 }}>
        {row(0, "A score hides why.", true)}
        {row(5, "Teachers need to see which earlier skill is missing.")}
      </div>
    </Scene>
  );
};

// ---------- 3. The graph ----------
type NodeBox = { x: number; y: number; w: number; label: string; title: string; sub?: string; color: string; at: number };
const Node: React.FC<NodeBox> = ({ x, y, w, label, title, sub, color, at }) => {
  const f = useCurrentFrame();
  const o = appear(f, s(at));
  return (
    <div style={{ position: "absolute", left: x, top: y, width: w, background: C.card, border: `4px solid ${color}`, borderRadius: 24, padding: "22px 30px", opacity: o, transform: `scale(${0.9 + 0.1 * o})` }}>
      <div style={{ fontSize: 32, fontWeight: 700, color, fontFamily: MONO }}>{label}</div>
      <div style={{ fontSize: 46, fontWeight: 700, lineHeight: 1.2, marginTop: 6 }}>{title}</div>
      {sub ? <div style={{ fontSize: 32, color: C.soft, marginTop: 8 }}>{sub}</div> : null}
    </div>
  );
};
const Arrow: React.FC<{ x1: number; y1: number; x2: number; y2: number; at: number; text: string; tx: number; ty: number }> = ({ x1, y1, x2, y2, at, text, tx, ty }) => {
  const f = useCurrentFrame();
  const p = appear(f, s(at), 20);
  const len = Math.hypot(x2 - x1, y2 - y1);
  return (
    <>
      <svg style={{ position: "absolute", left: 0, top: 0 }} width={1920} height={930}>
        <defs>
          <marker id={`h${at}`} markerWidth="10" markerHeight="10" refX="6" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill={C.ink} /></marker>
        </defs>
        <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={C.ink} strokeWidth={6} strokeDasharray={len} strokeDashoffset={len * (1 - p)} markerEnd={p > 0.95 ? `url(#h${at})` : undefined} />
      </svg>
      <div style={{ position: "absolute", left: tx, top: ty, fontSize: 30, fontWeight: 700, fontFamily: MONO, opacity: p }}>{text}</div>
    </>
  );
};
// Camera on a screenshot: keyframes [second, centre x, centre y (image px), zoom], eased; the image centre lands at (960, 465).
type Cam = [number, number, number, number][];
const useCam = (cam: Cam, offset = 0) => {
  const f = useCurrentFrame();
  const t = cam.map((c) => s(c[0] + offset));
  const opts = { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.cubic) } as const;
  return { cx: interpolate(f, t, cam.map((c) => c[1]), opts), cy: interpolate(f, t, cam.map((c) => c[2]), opts), z: interpolate(f, t, cam.map((c) => c[3]), opts) };
};
const Shot: React.FC<{ src: string; cx: number; cy: number; z: number; opacity?: number }> = ({ src, cx, cy, z, opacity = 1 }) => (
  <div style={{ position: "absolute", inset: 0, overflow: "hidden", background: "#e9eef3", opacity }}>
    <Img src={staticFile(src)} style={{ position: "absolute", left: 0, top: 0, transformOrigin: "0 0", transform: `translate(${960 - cx * z}px, ${465 - cy * z}px) scale(${z})`, boxShadow: "0 10px 60px rgba(0,0,0,0.25)" }} />
  </div>
);

// The class skill map (real screenshot): slow zoom from the whole map towards the busy left side.
const M = data.mapLayout;
const MAP_AT = 9.5;
const MAP_CAM: Cam = [
  [0, (M.map.x + M.map.w / 2) * M.scale, (M.map.y + M.map.h / 2) * M.scale, 0.82],
  [2, (M.map.x + M.map.w / 2) * M.scale, (M.map.y + M.map.h / 2) * M.scale, 0.84],
  [8.5, (M.map.x + M.map.w * 0.3) * M.scale, (M.map.y + M.map.h * 0.62) * M.scale, 1.25],
];
const S3: React.FC<{ len: number }> = ({ len }) => {
  const f = useCurrentFrame();
  const c = data.chain;
  const cam = useCam(MAP_CAM, MAP_AT);
  const mapIn = interpolate(f, [s(MAP_AT), s(MAP_AT + 0.6)], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <Scene len={len} captions={[
      [0, `A wrong trigonometry answer points to a misconception.`],
      [2.1, `The misconception hurts an algebra skill.`],
      [4.2, `That skill needs an earlier fraction-pack skill.`],
      [6.6, `If the earlier skill is wrong too, reteach it first.`],
      [MAP_AT, `Six packs, one graph, in one file: ${c.store}`],
      [MAP_AT + 4, `Class skill map: a darker box means more students with that likely root.`],
    ]}>
      <div style={{ position: "absolute", left: 90, top: 40, width: 760, fontSize: 30, lineHeight: 1.3, color: C.soft, opacity: appear(f, s(0.2)) }}>{c.question.id} ({c.question.pack}): {c.question.text}</div>
      <Node x={90} y={250} w={760} color={C.red} at={0.35} label=":Option" title={`x = ${c.option.text}`} sub={`${c.option.id}, a wrong answer`} />
      <Arrow x1={850} y1={330} x2={1050} y2={180} at={1.8} text="REVEALS" tx={850} ty={200} />
      <Node x={1060} y={40} w={780} color={C.red} at={2.1} label=":Misconception" title={c.misconception.text.replace(/ \(.*\)$/, "")} sub={`${c.misconception.id}, from the algebra pack`} />
      <Arrow x1={1450} y1={300} x2={1450} y2={430} at={3.9} text="HINDERS" tx={1470} ty={340} />
      <Node x={1060} y={440} w={780} color={C.green} at={4.2} label={`:Skill  (${c.skill.pack})`} title={`${c.skill.name} (${c.skill.id})`} sub={c.skill.anchor} />
      <Arrow x1={1060} y1={600} x2={860} y2={600} at={5.7} text="REQUIRES" tx={885} ty={545} />
      <Node x={90} y={500} w={760} color={C.green} at={6} label={`:Skill  (earlier, ${c.earlier.pack})`} title={`${c.earlier.name} (${c.earlier.id})`} sub={c.earlier.anchor} />
      <div style={{ position: "absolute", left: 90, top: 760, width: 760, fontSize: 40, fontWeight: 700, color: C.green, opacity: appear(f, s(7)) }}>
        Likely gap: reteach {c.earlier.id} first
      </div>
      {f >= s(MAP_AT) ? <Shot src="map-11A-1440.png" {...cam} opacity={mapIn} /> : null}
    </Scene>
  );
};

// ---------- 4. The real plan page ----------
const L = data.layout;
const k = L.scale;
const center = (b: { x: number; y: number; w: number; h: number }, dx = 0) => ({ cx: (b.x + b.w / 2 + dx) * k, cy: (b.y + b.h / 2) * k });
const FP = L.focusPath as { x: number; y: number; w: number; h: number };
const HOW_AT = 19.5, HOW_END = 22.5;     // "How Relate found this" box on screen for 3 s
const CAM: Cam = [
  [0, (L.page.w / 2) * k, (L.title.y + 250) * k, 0.62],
  [3, (L.page.w / 2) * k, (L.title.y + 250) * k, 0.66],
  [6, (L.page.w / 2) * k, center(L.group).cy, 0.75],
  // The title row: keep its left edge on screen (at zoom 1.25 about 1000 CSS px of the page are visible).
  [8.5, (L.group.x + 470) * k, center(L.groupTitle).cy + 30 * k, 1.2],
  [10.5, (L.group.x + 470) * k, center(L.groupTitle).cy + 30 * k, 1.25],
  [13, center(FP).cx, center(FP).cy, 1.45],
  [19, center(FP).cx, center(FP).cy, 1.7],
  [23, (L.page.w / 2) * k, center(L.group).cy, 0.8],
  [25, (L.page.w / 2) * k, center(L.group).cy, 0.8],
];
const S4: React.FC<{ len: number }> = ({ len }) => {
  const f = useCurrentFrame();
  const { cx, cy, z } = useCam(CAM);
  const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
  const how = interpolate(f, [s(HOW_AT), s(HOW_AT + 0.4), s(HOW_END - 0.4), s(HOW_END)], [0, 1, 1, 0], clamp);
  return (
    <Scene len={len} captions={[
      [0, `The real reteach plan for class ${data.grade11.className}: ${data.grade11.students} made-up Grade 11 students.`],
      [5.5, `Each group is named by a skill and its code: ${L.anchorText}.`],
      [12, `Evidence path ${L.focusPathText}: trig, back to algebra, back to fractions.`],
      [HOW_AT, "How Relate found this: the real Cypher queries, with live store counts."],
      [HOW_END + 0.3, "Student codes only, never names."],
    ]}>
      <Shot src="plan-11A-full.png" cx={cx} cy={cy} z={z} />
      <div style={{ position: "absolute", left: 960 - (FP.w * k * z) / 2 - 16, top: 465 - (FP.h * k * z) / 2 - 12, width: FP.w * k * z + 32, height: FP.h * k * z + 24, border: `6px solid ${C.red}`, borderRadius: 14, opacity: interpolate(f, [s(13), s(14), s(19), s(19.5)], [0, 1, 1, 0], clamp) }} />
      <div style={{ position: "absolute", inset: 0, background: "rgba(20,33,43,0.55)", opacity: how }}>
        <Img src={staticFile("how-relate-found-this.png")} style={{ position: "absolute", left: 960 - 1694 * 0.52, top: 465 - 719 * 0.52, width: 1694 * 1.04, borderRadius: 16, boxShadow: "0 20px 80px rgba(0,0,0,0.4)", transform: `scale(${0.96 + 0.04 * how})` }} />
      </div>
    </Scene>
  );
};

// ---------- 5. Reuse ----------
const S5: React.FC<{ len: number }> = ({ len }) => {
  const f = useCurrentFrame();
  const packs = data.packInfo;
  return (
    <Scene len={len} captions={[
      [0, `${packs.length} CSV skill packs, from fractions to complex numbers.`],
      [4.5, "Packs build on each other. New packs: author-written, not teacher-reviewed."],
      [9.5, "Bring your own quiz, then retest after reteaching."],
    ]}>
      <div style={{ position: "absolute", top: 30, left: 90, right: 90, display: "flex", flexWrap: "wrap", justifyContent: "center", gap: 30 }}>
        {packs.map((p, i) => (
          <div key={p.name} style={{ width: 545, height: 175, boxSizing: "border-box", background: C.card, border: `4px solid ${p.dependsOn.length ? C.green : C.line}`, borderRadius: 22, padding: "16px 28px", opacity: appear(f, s(0.4 + i * 0.5)) }}>
            <div style={{ fontSize: 44, fontWeight: 800, textTransform: "capitalize" }}>{p.name}</div>
            <div style={{ fontSize: 32, marginTop: 4 }}>{p.skills} skills, {p.questions} questions</div>
            {p.dependsOn.length ? <div style={{ fontSize: 23, marginTop: 6, whiteSpace: "nowrap", color: C.green, fontWeight: 700, opacity: appear(f, s(4.5)) }}>needs: {p.dependsOn.join(", ")}</div> : null}
          </div>
        ))}
      </div>
      <div style={{ position: "absolute", top: 470, left: 0, right: 0, display: "flex", justifyContent: "center", gap: 50 }}>
        {[["My own quiz", "Import a quiz CSV, link each question to a skill, see which skills it misses."], ["Retest", "Compare before and after: which gaps cleared, which remain."]].map(([h, b], i) => (
          <div key={h} style={{ width: 820, background: C.amber, borderRadius: 24, padding: "30px 40px", opacity: appear(f, s(9.5 + i * 0.8)) }}>
            <div style={{ fontSize: 52, fontWeight: 800 }}>{h}</div>
            <div style={{ fontSize: 40, marginTop: 10, lineHeight: 1.3 }}>{b}</div>
          </div>
        ))}
      </div>
    </Scene>
  );
};

// ---------- 6. Honest numbers (both baseline tests, read from the README) ----------
const S6: React.FC<{ len: number }> = ({ len }) => {
  const f = useCurrentFrame();
  const cell = { fontSize: 32, padding: "10px 18px", whiteSpace: "nowrap" } as const;
  const H = data.heldOut;
  const [F, P] = H;
  const rows: [string, string, string, string, string, number][] = H.flatMap((h, i) => [
    [`${h.pack}, default rule`, h.def[0], h.simple[0], h.def[1], h.simple[1], 0.5 + i * 0.6] as [string, string, string, string, string, number],
    [`${h.pack}, with --rank top`, h.top[0], h.simple[0], h.top[1], h.simple[1], 7] as [string, string, string, string, string, number],
  ]);
  return (
    <Scene len={len} captions={[
      [0, `Default rule, found: ${F.def[0]} vs ${F.simple[0]} on fractions, ${P.def[0]} vs ${P.simple[0]} on six packs.`],
      [3.5, "With our default rule, the simple count finds the planted root more often."],
      [7, `With --rank top: ${F.top[0]} vs ${F.simple[0]} on fractions, ${P.top[0]} vs ${P.simple[0]} on six packs.`],
      [10.5, "Made-up data that favours ranking. Not proof for a real classroom."],
      [13, "Known limit: it cannot tell guessing from a real gap."],
    ]}>
      <div style={{ position: "absolute", top: 20, left: 120, right: 120, fontSize: 32, lineHeight: 1.25, color: C.soft }}>Held-out seeds 4-5 from the README: made-up students with one planted root each. Simple = reteach the skill with the most wrong answers.</div>
      <table style={{ position: "absolute", top: 110, left: 120, borderCollapse: "collapse", background: C.card }}>
        <thead>
          <tr style={{ background: "#e9eef3" }}>
            <th style={{ ...cell, textAlign: "left" }}></th>
            <th style={{ ...cell, textAlign: "right" }}>Found, ours</th>
            <th style={{ ...cell, textAlign: "right" }}>Found, simple count</th>
            <th style={{ ...cell, textAlign: "right" }}>Wrong, ours</th>
            <th style={{ ...cell, textAlign: "right" }}>Wrong, simple count</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, a1, a2, w1, w2, at]) => (
            <tr key={label} style={{ borderTop: `2px solid ${C.line}`, opacity: appear(f, s(at)) }}>
              <td style={{ ...cell, fontWeight: 600 }}>{label}</td>
              <td style={{ ...cell, textAlign: "right", fontWeight: 800 }}>{a1}</td>
              <td style={{ ...cell, textAlign: "right", fontWeight: 800 }}>{a2}</td>
              <td style={{ ...cell, textAlign: "right", fontWeight: 800 }}>{w1}</td>
              <td style={{ ...cell, textAlign: "right", fontWeight: 800 }}>{w2}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div style={{ position: "absolute", top: 468, left: 120, right: 120, fontSize: 30, lineHeight: 1.3, color: C.soft, opacity: appear(f, s(7.5)) }}>
        --rank top is an option, chosen on seeds 1-3 and tested once on seeds 4-5. The made-up students favour ranking.
      </div>
      <div style={{ position: "absolute", top: 525, left: 120, right: 120, fontSize: 42, lineHeight: 1.2, fontWeight: 800, color: C.red, opacity: appear(f, s(3.5)) }}>
        Default rule: the simple count wins on "found". The graph adds an evidence path you can check, and "not sure yet".
      </div>
      <div style={{ position: "absolute", top: 670, left: 120, right: 120, fontSize: 30, lineHeight: 1.3, background: C.amber, padding: "20px 30px", borderRadius: 16, opacity: appear(f, s(13)) }}>
        Limit: {data.limitSentence} (Made-up guessers given a likely gap: {data.guesserCount}.)
      </div>
    </Scene>
  );
};

// ---------- 7. How we used Relate, credits ----------
const S7: React.FC<{ len: number }> = ({ len }) => {
  const f = useCurrentFrame();
  return (
    <Scene len={len} captions={[[0, `Made-up students. New packs not teacher-reviewed. ${data.license}.`]]}>
      <div style={{ position: "absolute", top: 30, left: 120, fontSize: 54, fontWeight: 800 }}>How we used Relate</div>
      <div style={{ position: "absolute", top: 120, left: 120, right: 120, columnCount: 2, columnGap: 60, fontSize: 38, lineHeight: 1.5 }}>
        {data.features.map((x) => <div key={x} style={{ breakInside: "avoid" }}>- {/^[a-z]+[A-Z]/.test(x) ? x : x[0].toUpperCase() + x.slice(1)}</div>)}
      </div>
      <div style={{ position: "absolute", top: 700, left: 120, fontSize: 60, fontWeight: 800, fontFamily: MONO, color: C.green, opacity: appear(f, s(0.5)) }}>{data.repoUrl}</div>
    </Scene>
  );
};

const PARTS = [S1, S2, S3, S4, S5, S6, S7];
export const RootGapDemo: React.FC = () => (
  <AbsoluteFill style={{ background: C.bg }}>
    <Audio src={staticFile("ambient.wav")} />
    {PARTS.map((Part, i) => {
      const from = s(SCENES[i]);
      const len = s(SCENES[i + 1]) - from;
      return (
        <Sequence key={i} from={from} durationInFrames={len}>
          <Part len={len} />
        </Sequence>
      );
    })}
  </AbsoluteFill>
);
