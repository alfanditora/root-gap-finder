# Data and sources

Each claim below says whether we opened the source ourselves and checked it. "Unverified" means we could not.

## 1. Curriculum anchors (CCSS Math)

Skills carry an optional anchor in four columns of `skills.csv`: `anchor_framework`, `anchor_code`, `anchor_text`
(our short paraphrase) and `anchor_status`. Any framework can be used; the shipped packs use the **Common Core State
Standards for Mathematics** (`CCSS Math`).

- **Copy we read (checked 10 Dec 2026):** the official Mathematics Standards PDF linked from the CCSS Initiative's own
  site, https://corestandards.org/wp-content/uploads/2023/09/Math_Standards1.pdf (93 pages). The site's home page says the
  standards are there *temporarily* while the site is being fixed; the old per-standard web pages
  (corestandards.org/Math/Content/...) returned 404, so we could not open them.
- **Codes are written as the PDF prints them:** grade, domain and number, plus a letter for a part (`5.NF.1`, `3.NF.3b`),
  and for high school the conceptual category and domain (`A-REI.3`, `G-SRT.8`, `N-CN.7`). The newer web form with a
  cluster letter (for example 5.NF.A.1) is not printed in the PDF, so we do not use it.
- **anchor_status = verified** means: we found the code in the PDF, read its text, and wrote our paraphrase from it.
  It does **not** mean an expert agreed that our skill matches the standard; that mapping is our own reading. Where the
  match is only partial, the paraphrase starts with "Closest match". Standards marked (+) in CCSS are extra, beyond the
  common college- and career-ready core; we mark them "(+)" in the paraphrase.
- **anchor_status = unverified** would mean we could not open the text. No shipped anchor is unverified.

**Licence.** The live site shows no licence page now. We read the CCSS **Public License** in the Internet Archive's
copy of the official page (http://www.corestandards.org/public-license/, snapshot of 6 Apr 2020). In short: NGA Center
and CCSSO grant a limited, non-exclusive, royalty-free licence to copy, publish, distribute and display the standards
for purposes that support the Common Core State Standards Initiative; NGA Center/CCSSO must be acknowledged as the sole
owners and developers; and any public display must include this notice:

> © Copyright 2010. National Governors Association Center for Best Practices and Council of Chief State School Officers. All rights reserved.

We only use the codes and our own short paraphrases, not the text itself. We did not check whether the 2020 licence is
still the current one (the live site does not show one). The licence's "purposes that support the Initiative"
condition is for the user to judge; we note it, we do not decide it.

The mapping table (skill, code, paraphrase) is in each pack's `skills.csv`. `rootgap check` flags skills without an
anchor as warnings and refuses half-filled anchors, a status other than verified/unverified, and malformed CCSS codes.

Other frameworks work the same way: see `examples/other_frameworks/`.

## 2. Misconception evidence

`misconceptions.csv` has two optional columns: `evidence_ref` (short citation and URL) and `evidence_status`.
**verified** = we opened the source on 10 Dec 2026 and read that it reports this kind of misconception.
**unverified** = we could not open it (the reason is given below); the reference is a lead, not a checked claim.
`rootgap check` refuses "verified" without a URL.

**Important:** a reference shows that a misconception exists in some group of students. It does **not** show that a
student who picks our option has that misconception, and it does not prove our option-to-misconception mapping or
how common the misconception is in Indonesian classrooms.

| Reference | Used for | Status | What we checked |
|---|---|---|---|
| Nurussama & Hermanto (2022), *Aksioma* 11(1), https://doi.org/10.24127/ajpm.v11i1.4697 | M01, M19 (adds numerators and denominators) | verified | Abstract (via the DOAJ record): qualitative study of 3 grade-5 students at one primary school in Indonesia; one misconception seen was adding numerators together and denominators together; another was not making a common denominator via KPK. Very small study. |
| Siegler, Fazio, Bailey & Zhou (2013), *Trends in Cognitive Sciences* 17(1) 13-19, https://doi.org/10.1016/j.tics.2012.11.004 | M02, M03 (whole number bias in comparing) | verified | Abstract (via Carnegie Mellon's repository record, figshare id 6614849): learning fractions means seeing that many properties of whole numbers are not true of numbers in general. Supports the general bias, not our exact items. |
| Ni & Zhou (2005), *Educational Psychologist* 40(1) 27-52, https://doi.org/10.1207/s15326985ep4001_3 | MD04 (longer decimal is bigger) | unverified | Title and journal confirmed via Crossref. The publisher page refused automated access (HTTP 403) and the abstract is withheld from open indexes. |
| Stafylidou & Vosniadou (2004), *Learning and Instruction* 14(5) 503-518, https://doi.org/10.1016/j.learninstruc.2004.06.015 | M09, M15 (treats a fraction as two separate numbers) | unverified | Title and journal confirmed via Crossref. Publisher page refused automated access (HTTP 403). |
| NFER, "What are the common mistakes when adding fractions?", https://www.nfer.ac.uk/assessment-hub/what-are-the-common-mistakes-when-adding-fractions/ | (second source for M01) | unverified | The page refused automated access (HTTP 403). A search snippet describes the add-numerators-and-denominators error, but we did not read the page. Not put in the pack. |
| González-Forte, Fernández, Van Hoof & Van Dooren (2020), *European Journal of Psychology of Education* 35(3) 549-565, https://doi.org/10.1007/s10212-019-00440-w (KU Leuven and University of Alicante) | gap thinking, reverse bias | unverified | Authors and affiliations confirmed via OpenAlex. The publisher page redirected to a sign-in and the KU Leuven repository copy timed out. **Not mapped**: our F08 items do not separate these strategies (on 4/5 vs 7/10 both give the right answer). A new item such as 3/4 vs 5/6 would, but that changes the pack and the baseline numbers, so it is on the roadmap. |

Not used: a PubMed Central article that search results linked to "gap thinking" (PMC7315778) is by Universidad de Chile
authors (Morales, Dartnell & Gómez 2020, *Frontiers in Psychology*), not KU Leuven, so we did not cite it for that.

### Percent and ratio pack (`packs/percent`, draft written by Claude, unreviewed)
Anchors: CCSS Math, see `packs/percent/skills.csv` (P01 is a closest match).

Its 7 misconceptions have no research reference yet (no `evidence_ref`).

## 3. Algebra, trigonometry and complex-number packs

These three packs are **author-written, not teacher-reviewed**: Claude wrote them in this project (10 + 8 + 6 skills, 3
questions per skill, every wrong option linked to a named misconception). The maths of each option was checked by hand,
but no teacher has reviewed the items or the misconception names.

- **Anchors:** CCSS Math codes, each found in the official PDF and paraphrased (see section 1). Three trigonometry and
  complex codes are (+) standards (F-TF.7, N-CN.3, N-CN.4); their paraphrases say "(+)".
- **Misconceptions:** named from common teaching knowledge. Only MA01 (reads 3x as 3 + x) and MA04 (adds unlike terms)
  carry a reference: Booth (1988), *Children's difficulties in beginning algebra*, in the NCTM yearbook *The ideas of
  algebra, K-12*. It is **unverified**: we did not open it. No other new misconception has a reference.
- **Cross-pack links:** some wrong options reveal a misconception from an earlier pack (for example the trig option
  5 pi/180 reveals M14, "divides only the numerator when simplifying"). `rootgap check --pack` checks that every such
  misconception exists in a pack named in `depends_on.txt`.

## 4. Font

- **Inter** (The Inter Project Authors, https://github.com/rsms/inter), **SIL Open Font License 1.1**. We use one file,
  `rootgap/static/fonts/inter-latin-wght-normal.woff2` (variable weight, latin subset), copied from the npm package
  `@fontsource-variable/inter` version 5.3.1. Its licence file, which we read (SIL Open Font License Version 1.1,
  26 February 2007), is kept unchanged at `rootgap/static/fonts/LICENSE`. The web page serves the file itself
  (`/static/fonts/...`), and the demo video loads a copy from `video/public/fonts/`; nothing is fetched from a font CDN.
