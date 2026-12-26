# Combined pipeline live test — gi-guideline-fetch

Date: 2026-12-26 (HKT). Tool: `~/workspace/tools/gi-guideline-fetch/gi_fetch.py`
(single Python CLI; legs: reverse-api society APIs + society-PDF extraction →
Europe PMC/PMC → curl_cffi fetcher → Lightpanda). Same 9 targets + WGO
listing as all prior rounds. No CAPTCHA solving, no credentials.
Peter's repo clone untouched; nothing installed to PATH/~/.local.

## Doctor

All legs available: repo CLI ✅, Lightpanda binary ✅ (test-folder path),
curl_cffi via Scrapling venv python, pdftotext ✅, proxy env set
(value not printed).

## Benchmark (`gi_fetch.py test`, 138.3 s)

**FULL TEXT 5/9 — LISTINGS usable 10/10.** Matches the expected combined
score exactly, verified live (not assumed).

| Society | Verdict | Winning leg | Words | Notes |
|---|---|---|---|---|
| ACG cirrhosis preventive care | ✅ full_text | europepmc (PMC HTML) | 16,508 | reverse-api found 318w highlight PDF first, correctly not counted |
| AGA C. difficile CPU | ⚠️ summary_only | reverse-api | 666 | CPT summary; fetcher Elsevier 1w stub, Lightpanda 403 BotChallenge |
| BSG adult coeliac | ✅ full_text | reverse-api:bsg-pdf | 28,587 | society getmedia PDF (prior round: 28,334w, pdftotext counting) |
| EASL hepatitis B CPG | ❌ not_found | — | 229 | cpg-hbv landing page only; fetcher stub, Lightpanda 403 |
| AASLD-AGA PBC | ✅ full_text | fetcher (curl_cffi→Ovid) | 19,416 | society API stale 2022 node (35w) |
| ASGE colonic strictures | ✅ full_text | reverse-api (OData Body) | 16,640 | sole search hit, first attempt |
| ESGE peptic ulcer bleeding | ✅ full_text | reverse-api:esge-pdf | 44,357 | society PDF `2026_a-2863-8314.pdf` (prior: 43,791w) |
| ECCO IBD in LMIC | ❌ not_found | — | 47 | fetcher + Lightpanda both 403 |
| APASL chronic hepatitis B | ❌ not_found | — | 50 | fetcher + Lightpanda both Springer 503 |

Listings: ACG/AGA/BSG/EASL/AASLD/ASGE/ESGE/WGO usable via reverse-api
(ESGE fixed by page-JSON, blank in all 7 browsers); **ECCO usable via
Lightpanda** (API 3 items partial → 888w markdown); **APASL usable via
Lightpanda** (API 0 items blank → 4,938w). 10/10 usable.

## Spot fetches (as a user would)

- `fetch --society asge --topic "colonic strictures"` → full_text,
  reverse-api, 16,640w, 3.0 s, exit 0.
- `fetch --doi 10.1055/a-2863-8314 --out esge-spotcheck.txt` → society
  inferred ESGE from Europe PMC title, full_text via society PDF,
  44,357w, text saved to `gi-pipeline/esge-spotcheck.txt` (43,794 by wc).
- `listings --society ecco,apasl,esge` → 3/3 usable (Lightpanda,
  Lightpanda, reverse-api).

## Bugs found by the live test and fixed

1. **Wrong-guideline match (critical):** benchmark v1 scored 5/9 but
   ESGE had matched the subepithelial-lesions guideline PDF (2022)
   instead of peptic ulcer bleeding — body-text token overlap was too
   loose. Fixed with distinctive topic-token coverage gate (≥2/3) on
   title/URL only; regression unit tests added (ESGE slug, ACG
   policies-vs-highlight PDF, EASL cpg-hbv alias). Re-run: correct
   `2026_a-2863-8314.pdf`, 44,357w.
2. **ESGE slug missing from repo CLI listing:** CLI link extraction
   returns 33 guideline links without the peptic-ulcer slug; the tool
   now also scans raw `api/live/pages/guidelines` JSON for slugs.
   (Repo itself not modified.)
3. **curl_cffi impersonation:** `chrome124` got doi.org 403 for AASLD
   (Lightpanda rescued it in v1); `chrome` (latest) reaches Ovid,
   fetcher leg wins AASLD at 19,416w as designed.
4. **DOI-only fetch:** topic derived from full title needs overlap
   coefficient, not topic coverage; both now used by query length.

Unit tests: 23/23 offline (validation thresholds, blocker detection,
leg order, matching incl. wrong-guideline regressions, listing grades,
society inference, HTML stripping).

## Remaining gaps

AGA, EASL, ECCO, APASL full text remain publisher-walled (Elsevier
stub / Cloudflare 403 / Springer 503 on every leg) — society APIs carry
summary/landing/title only. Same ceiling as prior rounds; residential/
institutional egress or Europe PMC deposit would change it, no tool
change does. Downloaded PDFs were extracted in temp files and deleted;
benchmark JSON (`benchmark.json`) holds metrics/attempts only.
