// Reads every number and name the video shows from the repo (README, pack CSVs, LICENSE), so nothing is typed by hand.
// Writes src/data.json and copies the plan screenshots into public/. Fails loudly if something is missing.
//   node scripts/extract-data.mjs
import { readFileSync, writeFileSync, mkdirSync, copyFileSync, readdirSync, existsSync } from "node:fs";

const repo = new URL("../../", import.meta.url);
const read = (p) => readFileSync(new URL(p, repo), "utf-8").replace(/\r\n/g, "\n");
const fail = (msg) => { throw new Error("extract-data: " + msg); };

// --- tiny CSV reader (quoted fields, commas inside quotes) ---
function csv(path) {
  const rows = [];
  let row = [], field = "", quoted = false;
  const text = read(path);
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') quoted = false;
      else field += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") { row.push(field); field = ""; }
    else if (c === "\n") { row.push(field); rows.push(row); row = []; field = ""; }
    else field += c;
  }
  if (field || row.length) { row.push(field); rows.push(row); }
  const [head, ...body] = rows.filter((r) => r.length > 1 || r[0]);
  return body.map((r) => Object.fromEntries(head.map((h, i) => [h, r[i] ?? ""])));
}
const byId = (rows) => Object.fromEntries(rows.map((r) => [r.id, r]));

const readme = read("README.md");
const stripMd = (s) => s.replace(/\*\*|`|\*/g, "").trim();

// --- baseline table (full quiz) ---
const baseSection = readme.split("## Baseline test")[1] ?? fail("no Baseline section in README");
function tableRow(label) {
  const line = baseSection.split("\n").find((l) => l.startsWith(`| ${label} |`)) ?? fail(`no README row "${label}"`);
  const cells = line.split("|").map((c) => c.trim()).filter(Boolean);
  return { label, graph: cells[1], baseline: cells[2] };
}
const baseline = {
  found: tableRow("Planted root found"),
  wrong: tableRow("Wrong root named"),
  notSure: tableRow("Not sure yet / no root named"),
  setup: (baseSection.match(/Real results, ([^,]+ \(20 per planted root\)), seeds 1 to 5/) ?? fail("no baseline setup line"))[1],
};
// All six packs: the second table in the same section.
const allSection = (baseSection.split("**All six packs**")[1] ?? fail("no all-pack baseline in README")).split("\n## ")[0];
function methodRow(text, method) {
  const line = text.split("\n").find((l) => l.startsWith(`| ${method} |`)) ?? fail(`no all-pack row ${method}`);
  return line.split("|").map((c) => c.trim()).filter(Boolean).slice(1);
}
const allPacks = {
  ours: methodRow(allSection, "Root Gap Finder"),       // found, wrong, not sure
  base: methodRow(allSection, "Most wrong answers"),    // found, wrong, -
  amongLikely: (allSection.match(/among our likely roots for (\d+\.\d%)/) ?? fail("no 'among likely' number"))[1],
  setup: (allSection.match(/\((45 skills, 131 questions, [^)]*)\)/) ?? fail("no all-pack setup"))[1].split(", same rules")[0],
};
// Option --rank top, all six packs, held-out seeds 4-5: [current, rank top, simple], each "found / wrong[ / not sure]".
const rankLine = baseSection.split("\n").find((l) => l.startsWith("| All six packs, held-out seeds 4-5 |")) ?? fail("no ranked held-out row");
const rankCells = rankLine.split("|").map((c) => c.trim()).filter(Boolean).slice(1).map((c) => c.split(" / "));
const ranked = { ours: rankCells[1], base: rankCells[2] };
// Main held-out table (seeds 4-5): rows "<Fractions|Six packs>, <default rule|with --rank top|simple count ...>".
const heldRow = (label) => {
  const line = baseSection.split("\n").find((l) => l.startsWith(`| ${label} |`)) ?? fail(`no held-out row ${label}`);
  return line.split("|").map((c) => c.trim()).filter(Boolean).slice(1);   // found, wrong, not sure
};
const heldOut = ["Fractions", "Six packs"].map((p) => ({
  pack: p,
  def: heldRow(`${p}, default rule`),
  top: heldRow(`${p}, with --rank top`),
  simple: heldRow(`${p}, simple count (most wrong answers)`),
}));

// --- guesser limit (whatever the README says now) ---
const limitPara = (readme.match(/\*\*What the demo classes also showed[^]*?\n\n/) ?? fail("no guesser paragraph"))[0];
const limitSentence = stripMd((limitPara.match(/The rules \*\*cannot tell\*\*[^.]*\./) ?? fail("no 'cannot tell' sentence"))[0]).replace(/\s+/g, " ");
const guesserCount = stripMd((limitPara.match(/\*\*guesser\*\* \(([^)]+)\)/) ?? fail("no guesser count"))[1]);

// --- Relate features: the bold names in the README list, keeping only Relate's own capabilities (not our design
// choices such as the loop check, the single-threaded server or sessions on a relationship property) ---
const featSection = (readme.split("Relate features we rely on")[1] ?? fail("no Relate features list")).split("\n\n")[0];
const RELATE_CAPABILITIES = ["Variable-length paths and EXISTS", "shortestPath", "Full-text indexes", "Uniqueness constraints", "Transactions"];
const features = [...featSection.matchAll(/^- (?:A )?(?:\*\*([^*]+)\*\*|([^,.:]+))/gm)]
  .map((m) => stripMd(m[1] ?? m[2]))
  .map((f) => f.replace(/\s*\(`?db\.index.*$/, ""))
  .filter((f) => RELATE_CAPABILITIES.some((c) => f.startsWith(c)));
if (features.length !== RELATE_CAPABILITIES.length) fail(`Relate capabilities missing from the README list: ${features.join(", ")}`);

// --- stores (.rl) named in "How Relate is used" ---
const relSection = readme.split("## How Relate is used")[1].split("\n## ")[0];
const stores = [...relSection.matchAll(/`(data\/[a-z]+\.rl)` \(([^)]+)\)/g)].map((m) => ({ file: m[1], what: m[2] }));
const classStore = stores.find((s) => s.file.includes("classes")) ?? fail("no classes .rl named in README");

// --- packs, in the README table's order ---
const packs = [...readme.matchAll(/^\| `packs\/([a-z]+)` \|/gm)].map((m) => m[1]);
if (packs.length !== readdirSync(new URL("packs/", repo)).length) fail("README pack table does not list every pack");
const packInfo = packs.map((name) => {
  const dep = existsSync(new URL(`packs/${name}/depends_on.txt`, repo))
    ? read(`packs/${name}/depends_on.txt`).split("\n").map((l) => l.replace(/#.*/, "").trim()).filter(Boolean) : [];
  return {
    name,
    skills: csv(`packs/${name}/skills.csv`).length,
    questions: csv(`packs/${name}/questions.csv`).length,
    misconceptions: csv(`packs/${name}/misconceptions.csv`).length,
    dependsOn: dep,
  };
});

// --- all packs: names for scenes 1, 3 and 4 ---
const all = (file) => packs.flatMap((p) => csv(`packs/${p}/${file}`));
const skills = byId(all("skills.csv"));
const misc = byId(all("misconceptions.csv"));
const questions = byId(all("questions.csv"));
const options = all("options.csv");
const requires = all("requires.csv");
const optionFor = (q, m) => options.find((o) => o.question_id === q && o.misconception_id === m) ?? fail(`no option ${q}/${m}`);
const anchor = (s) => (skills[s].anchor_code ? `${skills[s].anchor_framework} ${skills[s].anchor_code}` : "no curriculum anchor");
const packOf = (id) => packs.find((p) => csv(`packs/${p}/skills.csv`).some((r) => r.id === id));

// Scene 1: two mistakes. M01 (adds tops and bottoms) and M02 (bigger denominator = bigger fraction).
const mistakeA = { misconception: misc.M01.description, skill: skills[misc.M01.hinders_skill_id].name_en };
const mistakeB = { misconception: misc.M02.description, skill: skills[misc.M02.hinders_skill_id].name_en };

// Scene 3: Option -> Misconception -> Skill -> earlier Skill, across three packs:
// a trig answer (T04Q1) reveals an algebra misconception (MA13), which hinders A05, which requires F03 (fractions).
const opt = optionFor("T04Q1", "MA13");
const skill = misc.MA13.hinders_skill_id;
const earlier = requires.find((r) => r.skill_id === skill && r.requires_id === "F03") ?? fail(`${skill} does not require F03`);
const chain = {
  question: { id: opt.question_id, text: questions[opt.question_id].text, pack: packOf(questions[opt.question_id].skill_id) },
  option: { id: opt.id, text: opt.text },
  misconception: { id: "MA13", text: misc.MA13.description.replace(/ \(.*\)$/, "") },
  skill: { id: skill, name: skills[skill].name_en, anchor: anchor(skill), pack: packOf(skill) },
  earlier: { id: earlier.requires_id, name: skills[earlier.requires_id].name_en, anchor: anchor(earlier.requires_id),
             pack: packOf(earlier.requires_id) },
  store: classStore.file,
};
// Scene 4: the Grade 11 class.
const g11 = csv("examples/classes/grade11_profiles.csv");
const grade11 = { className: g11[0].class_name, students: g11.length };

// --- licence ---
const license = read("LICENSE").split("\n")[0].replace(/ License$/, "");

const layout = JSON.parse(read("assets/screens/plan-11A-layout.json"));
const mapLayout = JSON.parse(read("assets/screens/map-11A-layout.json"));
const data = { layout, mapLayout, grade11, allPacks, ranked, heldOut, baseline, limitSentence, guesserCount, features, stores, packInfo, mistakeA, mistakeB, chain, license, repoUrl: "https://github.com/alfanditora/root-gap-finder" };
mkdirSync(new URL("../src/", import.meta.url), { recursive: true });
writeFileSync(new URL("../src/data.json", import.meta.url), JSON.stringify(data, null, 2));

// Screenshots for scenes 3 and 4.
const pub = new URL("../public/", import.meta.url);
mkdirSync(pub, { recursive: true });
for (const f of ["plan-11A-full.png", "map-11A-1440.png", "how-relate-found-this.png"]) {
  const src = new URL(`assets/screens/${f}`, repo);
  if (!existsSync(src)) fail(`missing ${f}: run npm run screens first`);
  copyFileSync(src, new URL(f, pub));
}
// The same Inter file the web page uses (SIL Open Font License 1.1), loaded locally by the video: no network.
mkdirSync(new URL("fonts/", pub), { recursive: true });
const font = new URL("rootgap/static/fonts/inter-latin-wght-normal.woff2", repo);
if (!existsSync(font)) fail("missing rootgap/static/fonts/inter-latin-wght-normal.woff2");
copyFileSync(font, new URL("fonts/inter-latin-wght-normal.woff2", pub));
console.log(JSON.stringify(data, null, 2));
