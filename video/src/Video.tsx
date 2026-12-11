// Root Gap Finder demo: 1920x1080, 30 fps, 100 s, captions on screen, soft generated background sound (public/ambient.wav).
// Every number and name comes from data.json, which scripts/extract-data.mjs reads from the repo.
import React from "react";
import { AbsoluteFill, Audio, Easing, Img, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import data from "./data.json";

const FPS = 30;
const s = (sec: number) => Math.round(sec * FPS);
// Scene start/end in seconds, as in the brief.
const SCENES = [0, 10, 22, 40, 65, 80, 95, 100];
export const TOTAL = s(SCENES[SCENES.length - 1]);

const C = { bg: "#f6f8fa", ink: "#14212b", soft: "#4a5a68", green: "#0b6e4f", red: "#b42318", amber: "#fff4d6", line: "#d0d9e2", card: "#ffffff" };
const FONT = "'Segoe UI', 'Noto Sans', Arial, sans-serif";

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
      <div style={{ color: "white", fontSize: 50, fontWeight: 600, textAlign: "center", lineHeight: 1.2, opacity: appear(f, s(current[0]), 8) }}>{current[1]}</div>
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
      <div style={{ fontSize: 32, fontWeight: 700, color, fontFamily: "Consolas, monospace" }}>{label}</div>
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
      <div style={{ position: "absolute", left: tx, top: ty, fontSize: 36, fontWeight: 700, fontFamily: "Consolas, monospace", opacity: p }}>{text}</div>
    </>
  );
};
const S3: React.FC<{ len: number }> = ({ len }) => {
  const f = useCurrentFrame();
  const c = data.chain;
  return (
    <Scene len={len} captions={[
      [0, `A wrong trigonometry answer points to a misconception.`],
      [4.5, `The misconception hurts an algebra skill.`],
      [9, `That skill needs an earlier fraction-pack skill.`],
      [13, `If the earlier skill is wrong too, reteach it first.`],
      [15.5, `Six packs, one graph, in one file: ${c.store}`],
    ]}>
      <div style={{ position: "absolute", left: 90, top: 40, width: 760, fontSize: 30, lineHeight: 1.3, color: C.soft, opacity: appear(f, s(0.3)) }}>{c.question.id} ({c.question.pack}): {c.question.text}</div>
      <Node x={90} y={250} w={760} color={C.red} at={0.6} label=":Option" title={`x = ${c.option.text}`} sub={`${c.option.id}, a wrong answer`} />
      <Arrow x1={850} y1={330} x2={1050} y2={180} at={3} text="REVEALS" tx={870} ty={190} />
      <Node x={1060} y={40} w={780} color={C.red} at={3.5} label=":Misconception" title={c.misconception.text.replace(/ \(.*\)$/, "")} sub={`${c.misconception.id}, from the algebra pack`} />
      <Arrow x1={1450} y1={300} x2={1450} y2={430} at={6.5} text="HINDERS" tx={1470} ty={340} />
      <Node x={1060} y={440} w={780} color={C.green} at={7} label={`:Skill  (${c.skill.pack})`} title={`${c.skill.name} (${c.skill.id})`} sub={c.skill.anchor} />
      <Arrow x1={1060} y1={600} x2={860} y2={600} at={9.5} text="REQUIRES" tx={880} ty={540} />
      <Node x={90} y={500} w={760} color={C.green} at={10} label={`:Skill  (earlier, ${c.earlier.pack})`} title={`${c.earlier.name} (${c.earlier.id})`} sub={c.earlier.anchor} />
      <div style={{ position: "absolute", left: 90, top: 760, width: 760, fontSize: 40, fontWeight: 700, color: C.green, opacity: appear(f, s(13)) }}>
        Likely gap: reteach {c.earlier.id} first
      </div>
      <div style={{ position: "absolute", left: 1060, top: 740, fontSize: 40, fontFamily: "Consolas, monospace", background: C.amber, padding: "12px 24px", borderRadius: 12, opacity: appear(f, s(15.5)) }}>
        {c.store}
      </div>
    </Scene>
  );
};

// ---------- 4. The real plan page ----------
const L = data.layout;
const k = L.scale;
const center = (b: { x: number; y: number; w: number; h: number }, dx = 0) => ({ cx: (b.x + b.w / 2 + dx) * k, cy: (b.y + b.h / 2) * k });
// Camera keyframes: [second, centre x, centre y (image px), zoom].
const FP = L.focusPath as { x: number; y: number; w: number; h: number };
const CAM: [number, number, number, number][] = [
  [0, (L.page.w / 2) * k, (L.title.y + 250) * k, 0.62],
  [3, (L.page.w / 2) * k, (L.title.y + 250) * k, 0.66],
  [6, (L.page.w / 2) * k, center(L.group).cy, 0.75],
  [9, center(L.groupTitle).cx, center(L.groupTitle).cy, 1.3],
  [12, center(L.groupTitle).cx, center(L.groupTitle).cy, 1.35],
  [15, center(FP).cx, center(FP).cy + 20 * k, 1.9],
  [21, center(FP).cx, center(FP).cy + 20 * k, 2.0],
  [23, (L.page.w / 2) * k, center(L.group).cy, 0.8],
  [25, (L.page.w / 2) * k, center(L.group).cy, 0.8],
];
const S4: React.FC<{ len: number }> = ({ len }) => {
  const f = useCurrentFrame();
  const t = CAM.map((c) => s(c[0]));
  const opts = { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.inOut(Easing.cubic) } as const;
  const cx = interpolate(f, t, CAM.map((c) => c[1]), opts);
  const cy = interpolate(f, t, CAM.map((c) => c[2]), opts);
  const z = interpolate(f, t, CAM.map((c) => c[3]), opts);
  return (
    <Scene len={len} captions={[
      [0, `The real reteach plan for class ${data.grade11.className}: ${data.grade11.students} made-up Grade 11 students.`],
      [5.5, `Each group is named by a skill and its code: ${L.anchorText}.`],
      [13, `Evidence path ${L.focusPathText}: trig, back to algebra, back to fractions.`],
      [21.5, "Student codes only, never names."],
    ]}>
      <div style={{ position: "absolute", inset: 0, overflow: "hidden", background: "#e9eef3" }}>
        <Img src={staticFile("plan-11A-full.png")} style={{ position: "absolute", left: 0, top: 0, transformOrigin: "0 0", transform: `translate(${960 - cx * z}px, ${465 - cy * z}px) scale(${z})`, boxShadow: "0 10px 60px rgba(0,0,0,0.25)" }} />
        <div style={{ position: "absolute", left: 960 - (FP.w * k * z) / 2 - 16, top: 465 - 20 * k * z - (FP.h * k * z) / 2 - 10, width: FP.w * k * z + 32, height: FP.h * k * z + 20, border: `6px solid ${C.red}`, borderRadius: 14, opacity: interpolate(f, [s(15), s(16), s(21), s(22)], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) }} />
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
  const cell = { fontSize: 36, padding: "10px 22px", whiteSpace: "nowrap" } as const;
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
      [13, "Limit: it cannot yet tell a guesser from a real gap."],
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

// ---------- 7. Relate features, credits ----------
const S7: React.FC<{ len: number }> = ({ len }) => {
  const f = useCurrentFrame();
  return (
    <Scene len={len} captions={[[0, `Made-up students. New packs not teacher-reviewed. ${data.license}.`]]}>
      <div style={{ position: "absolute", top: 30, left: 120, fontSize: 54, fontWeight: 800 }}>Relate features used</div>
      <div style={{ position: "absolute", top: 120, left: 120, right: 120, columnCount: 2, columnGap: 60, fontSize: 38, lineHeight: 1.5 }}>
        {data.features.map((x) => <div key={x} style={{ breakInside: "avoid" }}>- {/^[a-z]+[A-Z]/.test(x) ? x : x[0].toUpperCase() + x.slice(1)}</div>)}
      </div>
      <div style={{ position: "absolute", top: 700, left: 120, fontSize: 60, fontWeight: 800, fontFamily: "Consolas, monospace", color: C.green, opacity: appear(f, s(0.5)) }}>{data.repoUrl}</div>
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
