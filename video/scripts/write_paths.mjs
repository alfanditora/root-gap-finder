// Click through every page that writes to the store, in a real browser. Run it against a server on a COPY of the
// store, never the shipped one:  node scripts/write_paths.mjs http://127.0.0.1:8766
// Checks: Enter answers (submit), Load retest answers, Confirm quiz, Download CSV (codes only, no names).
import { readFileSync } from "node:fs";
import { chromium } from "playwright";

const base = process.argv[2] || "http://127.0.0.1:8766";
const browser = await chromium.launch();
const page = await (await browser.newContext({ acceptDownloads: true })).newPage();
const results = [];
const check = (name, ok, detail) => results.push({ name, ok: !!ok, detail });
const outside = [];
page.on("request", (r) => { if (!r.url().startsWith(base)) outside.push(r.url()); });

// 1. Enter answers: algebra pack only, class 11A, three answers, submit.
await page.goto(`${base}/enter?pack=algebra`);
await page.fill("#student", "11A90");
await page.fill("#class_name", "11A");
for (const [q, l] of [["A05Q1", "A"], ["A05Q2", "D"], ["A05Q3", "B"]]) await page.check(`input[name="q_${q}"][value="${l}"]`);
await Promise.all([page.waitForURL("**/student/11A90"), page.click('button[type="submit"]:has-text("Save answers")')]);
const h1 = await page.textContent("h1");
check("Enter answers (submit)", h1.includes("11A90"),
      `${page.url()} - "${h1}", ${await page.textContent("p.lead")}`);
await page.goto(`${base}/?class=11A`);
check("Enter answers: student joins class 11A", (await page.content()).includes('href="/student/11A90"'), "11A90 on the class view");

// 2. Load retest answers under a new session.
await page.goto(`${base}/retest`);
await page.fill("#session", "retest2");
await page.fill("#csv", "student_code,question_id,label,class_name\n11A05,A05Q1,B,11A\n11A05,A05Q2,A,11A\n11A05,A05Q3,D,11A\n");   // 11A05 kept A05 in the demo retest
await Promise.all([page.waitForURL("**/retest?after=retest2"), page.click('button:has-text("Load retest answers")')]);
const row = await page.locator("tr", { hasText: "11A05" }).first().innerText();
check("Load retest answers", /^11A05\s+One- and two-step equations \(A05\)/.test(row), `${page.url()} - row: ${row.replace(/\s+/g, " ")}`);

// 3. My own quiz: paste, check the suggested skills, confirm.
await page.goto(`${base}/quiz`);
await page.fill("#csv", "question_id,text,option_a,option_b,option_c,option_d,correct\n" +
  "G01,Solve 3x - 4 = 11,5,7/3,15,3,A\nG02,1/2 + 1/3 = ?,2/5,5/6,2/6,1/6,B\n");
await page.click('button:has-text("Suggest skills")');
const picked = await page.$$eval("select", (s) => s.map((x) => x.value));
await page.fill("#name", "qa_quiz");
await page.click('button:has-text("Confirm and add this quiz")');
const added = await page.textContent("h1");
check("Confirm quiz", added.includes("qa_quiz added"), `suggested ${picked.join(", ")}; "${added}"`);

// 4. Download the plan CSV and check it holds codes only.
await page.goto(`${base}/plan?class=11A`);
const [dl] = await Promise.all([page.waitForEvent("download"), page.click('a:has-text("Download CSV")')]);
const text = readFileSync(await dl.path(), "utf-8");
const csv = text.trim().split(/\r?\n/);
const table = parseCsv(text);
const head = table[0];
const codeCol = head.indexOf("student_code");
const codes = table.slice(1).map((r) => r[codeCol]);
const badCodes = codes.filter((c) => !/^[A-Za-z0-9_-]{1,12}$/.test(c) || /\s/.test(c));
const nameish = csv.filter((l) => /\b(Budi|Siti|Ana|Ben|Mira|Dewi|name)\b/i.test(l));
check("Download CSV (codes only)", dl.suggestedFilename() === "reteach-plan-11A.csv" && codeCol >= 0 && !head.includes("name")
      && !badCodes.length && !nameish.length,
      `${dl.suggestedFilename()}: ${table.length - 1} rows, columns ${head.join("|")}, ${new Set(codes).size} codes, `
      + `bad codes ${badCodes.length}, name-like rows ${nameish.length}`);

function parseCsv(t) {          // RFC 4180: quoted fields may hold commas and "" quotes
  const rows = [[]]; let f = "", q = false;
  for (let i = 0; i < t.length; i++) {
    const c = t[i];
    if (q) { if (c === '"' && t[i + 1] === '"') { f += '"'; i++; } else if (c === '"') q = false; else f += c; }
    else if (c === '"') q = true;
    else if (c === ",") { rows.at(-1).push(f); f = ""; }
    else if (c === "\n") { rows.at(-1).push(f.replace(/\r$/, "")); f = ""; rows.push([]); }
    else f += c;
  }
  if (f || rows.at(-1).length) rows.at(-1).push(f);
  return rows.filter((r) => r.length > 1);
}

check("No outside requests", !outside.length, outside.join(", ") || "none");
await browser.close();
for (const r of results) console.log(`${r.ok ? "PASS" : "FAIL"}  ${r.name}: ${r.detail}`);
process.exit(results.every((r) => r.ok) ? 0 : 1);
