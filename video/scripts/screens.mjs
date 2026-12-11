// Screenshots of the reteach plan pages for class 6A (fractions) and 11A (all six packs).
// Needs `rootgap serve --db data/classes.rl` running (default http://127.0.0.1:8765).
//   node scripts/screens.mjs [baseUrl]
import { chromium } from "playwright";
import { mkdirSync, writeFileSync } from "node:fs";

const base = process.argv[2] || "http://127.0.0.1:8765";
const out = new URL("../../assets/screens/", import.meta.url);
mkdirSync(out, { recursive: true });
const path = (name) => new URL(name, out).pathname.replace(/^\/([A-Za-z]:)/, "$1");

// In the 11A plan, the video zooms on the group of this root and on this part of its evidence path.
const FOCUS = { "6A": { root: "F05", path: "F10 > F05" }, "11A": { root: "F03", path: "T04 > A05 > F03" } };

const browser = await chromium.launch();
for (const cls of ["6A", "11A"]) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1.5 });
  await page.goto(`${base}/plan?class=${cls}`, { waitUntil: "networkidle" });
  await page.screenshot({ path: path(`plan-${cls}-1280x720.png`) });
  await page.screenshot({ path: path(`plan-${cls}-full.png`), fullPage: true });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  console.log(cls, "horizontal overflow px:", overflow);

  // Where the key parts are on the full-page shot (CSS px; multiply by `scale` for image px), for the video's zoom.
  const layout = await page.evaluate((focus) => {
    const box = (r) => ({ x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height });
    const el = (e) => box(e.getBoundingClientRect());
    const heading = (re) => [...document.querySelectorAll("h1,h2,h3")].find((h) => re.test(h.textContent));
    const group = [...document.querySelectorAll(".group")].find((g) => g.querySelector("h2").textContent.includes(`(${focus.root})`));
    const para = (re) => [...group.querySelectorAll("p")].find((p) => re.test(p.textContent));
    const evidence = para(/Evidence path/);
    // The exact characters of the focus path inside the evidence line.
    const walker = document.createTreeWalker(evidence, NodeFilter.SHOW_TEXT);
    let pathBox = null;
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      const i = n.textContent.indexOf(focus.path);
      if (i >= 0) {
        const r = document.createRange();
        r.setStart(n, i);
        r.setEnd(n, i + focus.path.length);
        pathBox = box(r.getBoundingClientRect());
        break;
      }
    }
    const notSure = heading(/Not sure yet/);
    return {
      title: el(heading(/Reteach plan/)),
      group: el(group),
      groupTitle: el(group.querySelector("h2")),
      anchor: el(group.querySelector(".cp")),
      anchorText: group.querySelector(".cp").textContent,
      codes: el(para(/Students/)),
      evidence: el(evidence),
      focusPath: pathBox,
      focusPathText: focus.path,
      notSure: notSure ? el(notSure) : null,
      page: { w: document.documentElement.scrollWidth, h: document.documentElement.scrollHeight },
    };
  }, FOCUS[cls]);
  if (!layout.focusPath) throw new Error(`${cls}: "${FOCUS[cls].path}" not found in the evidence path`);
  writeFileSync(path(`plan-${cls}-layout.json`), JSON.stringify({ scale: 1.5, ...layout }, null, 2));

  if (cls === "6A") {
    // Print preview: A4, print styles.
    await page.emulateMedia({ media: "print" });
    await page.pdf({ path: path("plan-6A-A4.pdf"), format: "A4", printBackground: true,
      margin: { top: "12mm", bottom: "12mm", left: "12mm", right: "12mm" } });
    await page.setViewportSize({ width: 794, height: 1123 });
    await page.screenshot({ path: path("plan-6A-print-A4.png"), fullPage: false });
  }
  await page.close();
}
await browser.close();
console.log("saved to", path(""));
