# Reverse-API route (gi-societies-data-endpoints) vs the 2/9 ceiling

Date: 2026-12-26 (HKT). Peter's repo `lesterppo/gi-societies-data-endpoints`
at commit 0e886ea, cloned read-only, not modified. Same 9 target guidelines
as rounds 1–3 + Colab (browser ceiling 2/9: ACG + AASLD via Ovid).
Method: repo CLI `search`/`guidelines --full --json` per society, then
following society-hosted links the API/CLI exposes, then direct probes of
the underlying public endpoints (WP REST, Sitefinity OData, Drupal
JSON:API, ESGE page-JSON, society HTML) where the CLI returned
metadata only. Public unauthenticated endpoints only, no credentials,
no CAPTCHA solving, sequential with ~1 s pauses. Downloaded PDFs were
word-counted with pdftotext and deleted; raw JSON/HTML outputs in
`outputs/` (local only).

## Headline

**Reverse-API route alone: 3/9 full text** (ASGE, ESGE, BSG — all three
blocked in every browser round). **Combined with previous legitimate
routes (ACG + AASLD via Ovid/PMC): 5/9.** The ceiling was not the
browser or the IP for these three — the societies themselves host the
full text on API-reachable, non-Cloudflare-walled endpoints; the
publisher DOI route was simply the wrong door.

## Per-society results

| Society | Route | Words | Verdict |
|---|---|---|---|
| ASGE colonic strictures 2026 | CLI `search --full` → Sitefinity OData `practiceguidelines` Body | **16,640** (127,263 chars; recommend×38, table×45, GRADE×12) | ✅ **full text**, target is the sole search hit, dated 2026-07-22 |
| ESGE peptic ulcer bleeding 2026 | `api/live/pages/endoscopic-diagnosis-and-management-of-peptic-ulcer-bleeding-update-2026` → society PDF `esge.com/assets/downloads/pdfs/guidelines/2026_a-2863-8314.pdf` (200, 2.88 MB) | **43,791** (recommend×205, table×41) | ✅ **full text** |
| BSG adult coeliac 2026 | society clinical-resource page → society-hosted PDF `bsg.org.uk/getmedia/…/gutjnl-2025-337747.pdf` (200, 0.89 MB) | **28,334** (recommend×112, table×44) | ✅ **full text** (hybrid OA CC BY-NC, society copy not Cloudflare-walled unlike gut.bmj.com) |
| ACG cirrhosis preventive care 2026 (control) | CLI guidelines = gi.org highlight-PDF index; target `PreventiveCareCirrhosisGH.pdf` (200, 0.70 MB) | 318 | ⚠️ guideline **highlight** only via API route; full text remains Ovid/PMC ✅ |
| AASLD-AGA PBC 2026 (control) | Drupal JSON:API `practice_guidelines_child` title filter → 2022 "Primary Biliary Cholangitis" node, body 296 chars; AGA CPT summary 173 words | ~46–173 | ❌ summary/stale node via API route; full text remains Ovid ✅. 2026 guideline not yet in either society API |
| AGA C. difficile CPU 2026 | WP REST `clinical-guidance` CPT: target present (2026-08-31), content 667 words, no PDF/DOI link in CPT or media attachments; society page links only to CGH fulltext (Elsevier-walled) | 667 | ❌ summary only |
| EASL hepatitis B CPG 2025 | CLI → `easl.eu/publication/cpg-hbv/` page (229 words, no PDF link); WP media search finds no CPG PDF | 229 | ❌ landing page only; full text only at J Hepatol (walled) |
| ECCO IBD in LMIC consensus 2026 | consensus-papers HTML lists title + year (2025) with **no link**; no API | 0 | ❌ title only; full text only at OUP JCC (walled) |
| APASL chronic hepatitis B 2026 | journal.php HTML (868 links) has no 2026 guideline / DOI mention; CLI guidelines = 0 items | 0 | ❌ not present; full text only at Springer (503) |
| WGO hepatitis B (listing) | CLI guidelines 20 items incl. hepatitis-b; page 1,738 words + language PDFs | 1,738 | ✅ listing + society guideline page |

## Listings via API route vs Lightpanda 8/1/1

**8 usable / 1 partial / 1 blank** — same score, different failures.
Usable: ACG (20 highlight PDFs, target present), AGA (20 dated, target
present), BSG (20 sitemap slugs), EASL (9 CPG links incl. cpg-hbv),
AASLD (20, but stale — newest 2026-01, PBC 2026 absent), ASGE (20
dated, target present), **ESGE (20 slugs; `api/live/pages/guidelines`
63 KB JSON contains the peptic-ulcer target — the Angular listing that
was blank in all 7 browsers is fixed by the API)**, WGO (20, hepatitis B
present). Partial: ECCO (3 section links only). Blank: APASL (0 items).

## CLI gaps / bugs noted (not fixed — Peter's repo)

- `search` returns `[]` for BSG/ESGE/ECCO/APASL/WGO (not implemented for
  YELLOW societies) and AGA search "difficile" surfaces older items, not
  the 2026 target (it is in `guidelines`); ACG search is noisy
  (abstracts/videos), target only via guidelines PDF index.
- ESGE `api/live/pages/guidelines` threw ChunkedEncodingError/
  IncompleteRead once (as README warns), succeeded on retry (200, 63 KB).
- `--full` bodies: ASGE true full text; AGA 92–1,035 words (summaries);
  AASLD ~35–46 words (stubs); EASL/ESGE/ACG/BSG/WGO metadata-only —
  full text for ESGE/BSG required following the society PDF link, which
  the CLI does not yet extract (ESGE PDF URL is in the page-JSON text;
  BSG PDF is a getmedia link on the clinical-resource page). Adding
  society-PDF link extraction for ESGE/BSG/ACG-highlights would make
  the CLI itself return 3/9.

## Combined legitimate score

| Route | Full text |
|---|---|
| Browsers (7) / Scrapling / Colab | 2/9 (ACG, AASLD) |
| Reverse-API + society-hosted PDFs | 3/9 (ASGE, ESGE, BSG) |
| **Combined** | **5/9** |
| Still unreachable legitimately | AGA, EASL, ECCO, APASL — society APIs carry summary/landing/title only, full text sits solely behind Elsevier/BMJ-style publisher walls (CGH, J Hepatol, OUP, Springer) |

Implication: wire the reverse-API route in as the **first** leg for
guideline full text (ASGE OData Body, ESGE page-JSON → PDF, BSG
getmedia PDF, AGA/AASLD summaries, ESGE listings), Ovid/PMC second,
browser/Lightpanda only for listings fallback. Remaining four need
residential/institutional egress or Europe PMC deposit — no tool change
fixes them.
