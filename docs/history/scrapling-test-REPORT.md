# Round 3 — Scrapling (no solver) + legitimate OA route

Date: 2026-12-26 (HKT). Same 19 URLs as previous rounds
(`../blood-browser/targets.json`). Peter authorised Scrapling and "wall crack"
for free articles; **the Cloudflare/Turnstile solver was NOT used** —
`solve_cloudflare=False` was passed explicitly on every StealthyFetcher call
(it also defaults to False in 0.5.4), no CAPTCHA was solved or clicked, and
challenges were recorded as blocked. Instead this round tests (A) what
Scrapling adds without the solver and (B) whether the genuinely free/OA
copies are reachable through legitimate publisher/PMC/Europe PMC routes.

Conditions as before: isolated folder/HOME, scrubbed env (PATH/HOME/proxy/CA
only), no credentials/logins/cookies, nothing to PATH/`~/.local`, sequential,
1.5 s between requests, ~45 s cap per page. "Full text" = recommendations +
references + tables present in extracted text.

## Setup

- `pip install scrapling` alone cannot import the fetchers (missing
  `curl_cffi`); `scrapling[fetchers]` required. **Scrapling 0.5.4, BSD-3**,
  venv 399 MB (curl_cffi 0.17.1, patchright 1.64.4, playwright 1.66.1,
  browserforge 2.1.0). Folder total 534 MB incl. outputs.
- StealthyFetcher browser: reused the Chromium 156 already downloaded for the
  Patchright leg via `SCRAPLING_EXECUTABLE_PATH` (no `scrapling install`
  download needed), local CONNECT relay (`connect_relay.py`, copied from the
  Patchright leg) + egress CA in isolated NSS DB; relay stopped after the run.
  `retries=1` (default is 3), `google_search=False`, headless.
- Smoke: Fetcher example.com 200 in 0.9–1.2 s; StealthyFetcher 200 in 6.6 s.

## Leg A results

| Leg | Full text /9 | Listings ✅/⚠️/❌ /10 | Median page | Total (19 pp) |
|---|---|---|---|---|
| **Scrapling Fetcher** (curl_cffi TLS impersonation, no browser) | **2** | **7/2/1** | **1.9 s** | 37 s |
| **Scrapling StealthyFetcher** (Patchright Chromium, solver OFF) | **2** | **7/2/1** | 5.8 s | 131 s |
| Lightpanda 1.0.11 (round 1) | 2 | 8/1/1 | 3.5 s | — |
| blood-browser 0.1.1 (baseline) | 2 | 5/4/1 | — | — |

Society-by-society (full-text words / listing words; both Scrapling legs
identical or near-identical on every URL):

| Society | Fetcher | StealthyFetcher (no solver) |
|---|---|---|
| ACG | ✅ 13,904w / ✅ 2,551w, 28 PDF links | ✅ 13,904w / ✅ 2,551w |
| AGA | ❌ Elsevier stub, 1w / ✅ 1,480w | ❌ Elsevier stub, 1w / ✅ 1,480w |
| BSG | ❌ Cloudflare 403, 9w / ⚠️ 419w | ❌ Cloudflare 403, 9w / ⚠️ 419w |
| EASL | ❌ Elsevier stub, 1w / ✅ 905w | ❌ Elsevier stub, 1w / ✅ 913w |
| AASLD | ✅ 19,414w / ✅ 1,206w | ✅ 19,414w / ✅ 1,228w |
| ASGE | ❌ Cloudflare 403, 9w / ✅ 4,985w | ❌ Cloudflare 403, 9w / ✅ 5,000w |
| ESGE | ❌ Thieme wait-page, 65w / ❌ blank 0w | ❌ Thieme wait-page, 65w / ❌ blank 0w |
| ECCO | ❌ Cloudflare 403, 9w / ⚠️ 610w | ❌ Cloudflare 403, 9w / ⚠️ 616w |
| APASL | ❌ Springer 503, 50w / ✅ 5,460w, 919 links | ❌ Springer 503, 50w / ✅ 5,460w |
| WGO | — / ✅ 1,729w | — / ✅ 1,729w |

Notes:
- The two full texts are again the Ovid/LWW pair (ACG, AASLD). Word counts
  run higher than blood-browser's (13,904 vs 9,302) because Scrapling's
  `get_all_text()` includes nav/hidden text — extraction is less clean.
- **Fetcher (no browser at all) matched StealthyFetcher on every URL** and
  was 3× faster. TLS impersonation alone got the same listings the stealth
  Chromium did, including gi.org (2,551w + 28 PDF links) where plain curl
  got Cloudflare 403 in round 1. Listings 7/2/1 beat blood-browser/Patchright/
  Obscura/Camoucat/SeleniumBase (all 5/4/1); only Lightpanda (8/1/1) is ahead.
- Without the solver, StealthyFetcher adds nothing over Fetcher here — it is
  Patchright with extra stealth scripts, and the walls (Cloudflare at
  BMJ/OUP/GIE, Elsevier stubs, Thieme wait-page, Springer 503, blank ESGE
  Angular) behaved exactly as in rounds 1–2. Silent near-empty successes
  exist (AGA/EASL full text: HTTP 200, 1 word) — validate word count.

## Leg B — legitimate OA route for the free articles

OA status (Europe PMC/OpenAlex, checked 2026-12-26): ACG green OA
(PMC13836221), AGA/EASL/APASL bronze OA, BSG hybrid OA cc-by-nc;
AASLD/ESGE/ECCO closed, ASGE unchecked. Plain curl, normal UA, VM proxy:

| Society | OA route tried | Result |
|---|---|---|
| ACG | PMC PDF `pmc…/PMC13836221/pdf/nihms-2224121.pdf` | ❌ 200 but HTML "Preparing to download…" JS interstitial, 1,817 B, not a PDF |
| ACG | **PMC HTML** `pmc.ncbi.nlm.nih.gov/articles/PMC13836221/` | ✅ **FULL TEXT, 16,508w**, 363 KB, plain curl |
| ACG | Europe PMC `fullTextXML` | ❌ 500, retry 502 (inEPMC=Y per search API, XML endpoint failing) |
| ACG | Europe PMC free HTML `europepmc.org/articles/PMC13836221` | ❌ 403, 9w |
| ACG | NCBI OA API `oa.fcgi?id=PMC13836221` | ❌ 404 (author-manuscript deposit, not in OA subset) |
| AGA | Publisher PDF `cghjournal.org/…/S1542-3565(26)00358-7/pdf` | ❌ curl (52) empty reply (Elsevier) |
| BSG | Publisher PDF `gut.bmj.com/…full.pdf` | ❌ 403 Cloudflare "Just a moment…" |
| EASL | Publisher PDF `journal-of-hepatology.eu/action/showPdf?…` | ❌ 403 Cloudflare "Just a moment…" |
| APASL | Publisher PDF `link.springer.com/content/pdf/…` | ❌ 503 Springer "abnormal network traffic" |
| AGA/BSG/EASL/APASL | Europe PMC free-copy discovery (search API) | ❌ no PMCID, inEPMC=N, no free URLs — bronze/hybrid OA exists only at the publisher |

So of the five free articles, **only ACG is actually obtainable today, via
PMC HTML** — and ACG was already one of the browser 2/9. The other four are
free-to-read at the publisher but every legitimate machine route from this
VM (publisher PDF, Europe PMC) is bot-walled or absent. This is an
egress-IP/bot-wall problem, not a paywall problem: no economic loss is being
prevented, but the walls don't distinguish.

## Combined legitimate score

**2/9** (ACG via Ovid or PMC HTML; AASLD via Ovid). Leg B added no new full
text beyond the browser rounds. The remaining seven: four are free but
unreachable from this VM without defeating human-verification checks
(AGA, BSG, EASL, APASL), three are closed/unchecked (ESGE, ECCO, ASGE —
AASLD closed per OpenAlex yet served openly by Ovid).

## Verdict

- **Scrapling Fetcher is the best non-browser extractor tested**: 2/9 full
  text, 7/2/1 listings, 1.9 s median, no browser process. For society-listing
  harvesting it rivals Lightpanda (which keeps cleaner Markdown, better
  error reporting, 8/1/1) at a fraction of the complexity — but 399 MB venv
  and noisier text extraction.
- **StealthyFetcher without the solver is not worth it** for this workflow:
  identical results to Fetcher, 3× slower, Chromium + relay friction. Its
  differentiator is precisely the solver we don't use.
- Updated extractor ranking: Lightpanda ≈ Scrapling Fetcher > blood-browser
  > SeleniumBase CDP > Camoucat > Patchright > Obscura; StealthyFetcher
  (no solver) slots with Patchright. Europe PMC/PMC remains the full-text
  route where a deposit exists; for bronze-OA publisher-only articles there
  is currently no legitimate machine route from this VM.

Raw outputs: `outputs/fetcher/`, `outputs/stealthy/`, `oa/`;
harnesses `run_scrapling.py`, `run_oa.py`, `run_oa2.py`, `run_oa3.py`;
results JSON alongside. Remove with
`rm -rf ~/workspace/tool-tests/2026-12-26/scrapling-test`.
