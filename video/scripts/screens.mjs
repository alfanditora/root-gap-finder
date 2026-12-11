// Screenshots of the local web page for the README, the video and the visual check.
// Needs `rootgap serve --db data/classes.rl --port 8765` running.
//   node scripts/screens.mjs [baseUrl]
// Also checks that no SVG text or HTML label is cut off or overlapping, that Inter loaded from this server, that no
// request leaves it, and that no page scrolls sideways; it exits with 1 if one does.
import { chromium } from "playwright";
import { mkdirSync, writeFileSync, readdirSync, unlinkSync } from "node:fs";

const base = process.argv[2] || "http://127.0.0.1:8765";
const out = new URL("../../assets/screens/", import.meta.url);
mkdirSync(out, { recursive: true });
const path = (name) => new URL(name, out).pathname.replace(/^\/([A-Za-z]:)/, "$1");
for (const f of readdirSync(out)) unlinkSync(path(f));          // overwrite: no stale shots left behind
const SCALE = 1.5;
const problems = [];

// Every <text> inside an SVG must sit inside its own box (rect of the same <g>) and not overlap another text.
const checkSvg = (page, name) => page.evaluate((name) => {
  const bad = [];
  for (const svg of document.querySelectorAll("svg")) {
    const texts = [...svg.querySelectorAll("text")].map((t) => ({ t, r: t.getBoundingClientRect() }));
    for (const { t, r } of texts) {
      const g = t.closest("g");
      const box = g && g.querySelector("rect");
      if (box && +t.getAttribute("y") > +box.getAttribute("y")) {        // labels drawn above a box are not inside it
        const b = box.getBoundingClientRect();
        if (r.left < b.left - 1 || r.right > b.right + 1 || r.top < b.top - 1 || r.bottom > b.bottom + 1)
          bad.push(`${name}: text "${t.textContent}" sticks out of its box`);
      }
    }
    // Labels outside any box (for example "cross-pack") must not touch a box.
    const rects = [...svg.querySelectorAll("rect")].map((r) => r.getBoundingClientRect());
    for (const { t, r } of texts.filter(({ t }) => !t.closest("g")))
      for (const b of rects)
        if (Math.min(r.right, b.right) - Math.max(r.left, b.left) > -2 && Math.min(r.bottom, b.bottom) - Math.max(r.top, b.top) > -2)
          bad.push(`${name}: label "${t.textContent}" touches a box`);
    for (let i = 0; i < texts.length; i++)
      for (let j = i + 1; j < texts.length; j++) {
        const a = texts[i].r, b = texts[j].r;
        const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        if (ox > 1 && oy > 2) bad.push(`${name}: "${texts[i].t.textContent}" overlaps "${texts[j].t.textContent}"`);
      }
  }
  // HTML labels: summary strip, chips, pills, headings and nav must not overflow their own box.
  for (const el of document.querySelectorAll(".summary span, .chip, .cp, .kicker, .ask-label, nav a, h1, h2, .btn, button"))
    if (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 2)
      bad.push(`${name}: "${el.textContent.trim().slice(0, 40)}" overflows its box`);
  // Inter must be the font in use (bundled file, loaded from this server).
  if (!document.fonts.check("16px Inter") || ![...document.fonts].some((f) => f.family.replace(/"/g, "") === "Inter" && f.status === "loaded"))
    bad.push(`${name}: Inter did not load`);
  if (document.documentElement.scrollWidth > innerWidth + 1) bad.push(`${name}: page scrolls sideways`);
  return bad;
}, name);

const browser = await chromium.launch();
const open = async (url, width = 1440, height = 900) => {
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: SCALE });
  page.on("request", (r) => { if (!r.url().startsWith(base)) problems.push(`${url}: outside request ${r.url()}`); });
  await page.goto(base + url, { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  return page;
};

// Home: intro and the class view of 11A.
let page = await open("/");
await page.screenshot({ path: path("home.png") });
await page.evaluate(() => scrollTo(0, document.querySelector("#class").getBoundingClientRect().top + scrollY - 16));
await page.screenshot({ path: path("class-view-11A.png") });
problems.push(...(await checkSvg(page, "home")));
await page.close();

// Reteach plan 11A: top, the F03 group (T04 > A05 > F03), "not sure yet", the How Relate box, full page + layout for the video.
page = await open("/plan?class=11A");
await page.screenshot({ path: path("plan-11A-top.png") });
problems.push(...(await checkSvg(page, "plan 11A")));
await page.locator("#g-F03").screenshot({ path: path("plan-11A-group-F03.png") });
await page.locator("#not-sure").screenshot({ path: path("plan-11A-not-sure.png") });
await page.screenshot({ path: path("plan-11A-full.png"), fullPage: true });
const layout = await page.evaluate(() => {
  const box = (e) => { const r = e.getBoundingClientRect(); return { x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height }; };
  const g = document.querySelector("#g-F03");
  const svg = g.querySelector("svg");
  const t04 = svg.querySelector('g.skill[data-skill="T04"] rect');
  const row = box(t04), s = box(svg);
  return {
    title: box(document.querySelector("h1")),
    group: box(g),
    groupTitle: box(g.querySelector("h2")),
    anchor: box(g.querySelector(".cp")),
    anchorText: g.querySelector(".cp").textContent,
    diagram: s,
    // The T04 > A05 > F03 boxes of that row: from T04 to the root box at the same height.
    focusPath: (() => {
      const root = [...svg.querySelectorAll("g.skill.root rect")].map(box).find((b) => Math.abs(b.y - row.y) < 1);
      return { x: row.x, y: row.y, w: root.x + root.w - row.x, h: row.h };
    })(),
    focusPathText: "T04 > A05 > F03",
    page: { w: document.documentElement.scrollWidth, h: document.documentElement.scrollHeight },
  };
});
if (!(await page.locator('#g-F03 g.skill[data-skill="T04"]').count())) problems.push("plan 11A: T04 > A05 > F03 not drawn");
writeFileSync(path("plan-11A-layout.json"), JSON.stringify({ scale: SCALE, ...layout }, null, 2));
await page.evaluate(() => { document.querySelector("#g-F03 details.how").open = true; });
await page.locator("#g-F03 details.how").screenshot({ path: path("how-relate-found-this.png") });
await page.evaluate(() => { document.querySelector("#g-F03 details.how").open = false; });

// Print preview: A4 with print styles.
await page.emulateMedia({ media: "print" });
await page.pdf({ path: path("plan-11A-A4.pdf"), format: "A4", printBackground: true,
  margin: { top: "12mm", bottom: "12mm", left: "12mm", right: "12mm" } });
await page.setViewportSize({ width: 794, height: 1123 });
await page.evaluate(() => scrollTo(0, 0));
await page.screenshot({ path: path("plan-11A-print-A4.png") });
await page.close();

// Class skill map at 1440 and 1920 wide, and the all-skills view.
for (const [name, url, w] of [["map-11A-1440.png", "/map?class=11A", 1440], ["map-11A-1920.png", "/map?class=11A", 1920],
                              ["map-11A-all-skills.png", "/map?class=11A&all=1", 1440]]) {
  page = await open(url, w);
  await page.screenshot({ path: path(name), fullPage: true });
  problems.push(...(await checkSvg(page, name)));
  if (name === "map-11A-1440.png") {
    const mapLayout = await page.evaluate(() => {
      const r = document.querySelector("svg.map").getBoundingClientRect();
      return { map: { x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height },
               page: { w: document.documentElement.scrollWidth, h: document.documentElement.scrollHeight } };
    });
    writeFileSync(path("map-11A-layout.json"), JSON.stringify({ scale: SCALE, ...mapLayout }, null, 2));
  }
  await page.close();
}
// Final QA pages: the demo retest of 11A, the enter-answers form (one pack by default), a very-low-score student.
for (const [name, url, full] of [["retest-11A.png", "/retest?after=retest&class=11A", true], ["enter-answers.png", "/enter", false],
                                 ["student-11A23-low-score.png", "/student/11A23", false]]) {
  page = await open(url);
  await page.screenshot({ path: path(name), fullPage: full });
  problems.push(...(await checkSvg(page, name)));
  await page.close();
}
await browser.close();
console.log("saved to", path(""));
if (problems.length) {
  console.log(problems.join("\n"));
  process.exit(1);
}
console.log("layout check: no text cut off or overlapping, no sideways scroll");
