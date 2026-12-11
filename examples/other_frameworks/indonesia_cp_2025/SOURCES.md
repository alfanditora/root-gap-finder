# Indonesia CP 2025 anchors (example of another framework)

These notes belong to `examples/other_frameworks/indonesia_cp_2025/`, a copy of the fraction pack in the old column
format. The main packs use CCSS Math (see `docs/SOURCES.md`).

**Version used:** Keputusan Kepala BSKAP Kemendikdasmen **Nomor 046/H/KR/2025** tentang Capaian Pembelajaran pada PAUD,
Jenjang Pendidikan Dasar, dan Jenjang Pendidikan Menengah. Signed in Jakarta, 16 July 2025. Lampiran II covers SD/MI,
SMP/MTs, SMA/MA; the maths text is section IV.1 "Capaian Pembelajaran Matematika", part D.

- **Copy we read (checked 10 Dec 2026):** the official "SALINAN" PDF on a Kemendikdasmen domain (BPMP Kepulauan Bangka
  Belitung, a ministry unit): https://bpmpbabel.kemendikdasmen.go.id/PPID/wp-content/uploads/2025/07/KepKaBSKAP-046_2025-ttg-CP.pdf
  (1,691 pages). We did not use teacher-shared copies, blogs or Scribd.
- The decree says that, once it applies, decree **32/H/KR/2024** (the 2024 CP for Kurikulum Merdeka) is revoked.
- A ministry press release says a 2026 change touched only Pendidikan Agama dan Budi Pekerti; other subjects still use
  046/H/KR/2025: https://www.kemendikdasmen.go.id/siaran-pers/15636-capaian-pembelajaran-baru-telah-terbit-yang-berubah-hanya-mata-pelajaran-agama-dan-budi-pekerti
  (**unverified**: found by search, not opened).
- **2024 text not compared.** We could not open an official copy of 032/H/KR/2024 (the old kurikulum.kemdikbud.go.id
  host did not resolve, and the file we found on the new host was decree 031, a different topic). So we make no claim about
  how the 2024 and 2025 maths texts differ, and all anchors refer to 2025 only.

What the 2025 text says (paraphrased; Elemen **Bilangan**):
- **Fase A** (usually Kelas I-II), D.1.1: understands a fraction as part of a whole by sharing one object or a group
  equally; only one half and one quarter are introduced.
- **Fase B** (usually Kelas III-IV), D.2.1: multiplication and division of whole numbers up to 100; "mengenal kelipatan
  dan faktor"; compares and orders unit fractions and fractions with the same denominator; knows and uses equivalent
  fractions ("pecahan senilai"); has a feel for fractions and decimals; writes a fraction as a decimal and a percent.
- **Fase C** (usually Kelas V-VI), D.3.1: problems with KPK and FPB (LCM and HCF); compares and orders fractions
  including mixed numbers; adds and subtracts fractions; multiplies and divides a fraction by a whole number
  ("bilangan asli"); changes a fraction into other fraction forms; compares and orders decimals with **one** decimal place.
- Fase C, Elemen **Aljabar** (D.3.2): reasons proportionally with unit rates and uses multiplication and division for
  everyday proportion problems.
- The maths content elements are Bilangan, Aljabar, Pengukuran, Geometri, Analisis Data dan Peluang.

### Our mapping (our reading; a teacher should check it)
| Skill | Anchor | Note |
|---|---|---|
| F01 Fraction as equal parts | Fase A - Bilangan | Fase A introduces only 1/2 and 1/4; our questions use other fractions too |
| F02 Fractions on a number line | **none** | The SD text does not name number lines for fractions. Flagged by `rootgap check` |
| F03 Multiplication and division facts | Fase B - Bilangan | |
| F04 Equivalent fractions | Fase B - Bilangan | "pecahan senilai" |
| F05 Common multiples (LCM) | Fase C - Bilangan | KPK in Fase C; multiples first met in Fase B |
| F06 Simplify fractions | Fase B - Bilangan | Our reading: simplifying applies equivalent fractions. It could also be read as Fase C "other fraction forms" |
| F07 Compare, same denominator | Fase B - Bilangan | |
| F08 Compare, different denominators | Fase C - Bilangan | |
| F09 Add/subtract, same denominator | Fase C - Bilangan | Fraction addition is first named in Fase C |
| F10 Add/subtract, different denominators | Fase C - Bilangan | |
| F11 Mixed numbers and improper fractions | Fase C - Bilangan | |
| F12 Multiply a fraction by a whole number | Fase C - Bilangan | |
| D01 Place value | Fase B - Bilangan | |
| D02 Tenths and hundredths | Fase B - Bilangan | fraction as decimal |
| D03 Compare decimals | Fase C - Bilangan | The CP names one decimal place; our questions use up to three |
| D04 Add/subtract decimals | **none** | Not named in the SD text |
| D05 Round decimals | **none** | Not named in the SD text |

