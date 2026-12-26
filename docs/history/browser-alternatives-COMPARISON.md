# Browser alternatives vs blood-browser — GI/hepatology guideline full-text test

Date: 2026-12-26 (HKT). Same 19 URLs as the blood-browser run
(`../blood-browser/targets.json`): society page + full-text/DOI page for ACG, AGA,
BSG, EASL, AASLD, ASGE, ESGE, ECCO, APASL, plus WGO society page. Browsers run
sequentially, 1.5 s between requests, ~45 s cap per page, isolated folders/HOME,
scrubbed env, no credentials/logins/cookies. No CAPTCHA solving, no paywall
circumvention — challenges recorded as blocked. "Full text" = recommendations +
references + tables present in extracted text.

## Headline scores

| Browser | Version | Full text /9 | Listings ✅/⚠️/❌ /10 | Median page time | Install size | Licence |
|---|---|---|---|---|---|---|
| **Lightpanda** | 1.0.11 | **2** (HTML mode; 0 in markdown mode — see trap below) | **8/1/1** | 3.5 s | 75 MB binary | AGPL-3.0 |
| blood-browser (baseline) | 0.1.1 | 2 | 5/4/1 | — (load mode) | 26 MB binary | MIT |
| **Patchright** (+Chromium 156.0.8078.4) | 1.64.4 | **2** | 5/4/1 | 9.5 s | ~565 MB (venv 157 + browsers 408) | Apache-2.0 |
| **Obscura** (stealth build, `--stealth`) | 0.2.9 | 1 | 5/4/1 | 9.3 s | 158 MB (82 + 77 worker) | Apache-2.0 |

Listing grades: ✅ usable guideline listing/content, ⚠️ partial (landing page,
cookie banner, truncated), ❌ blank/failed. Blood-browser's own report said
"usable 7/10"; recounting its table with the grades above gives 5/4/1, used here
for consistency.

**Nobody beat the publisher walls.** Every browser got full text only where
Ovid/LWW serves it openly (ACG, AASLD), and every browser failed at Elsevier
(AGA, EASL, ASGE/GIE), BMJ (BSG), OUP (ECCO), Thieme (ESGE) and Springer (APASL).
ESGE's Angular society site rendered **blank in all four browsers**, including
real Chromium. Europe PMC/PMC remains the full-text route.

## Society-by-society

Full-text result (words extracted) / society listing grade.

| Society | blood-browser | Obscura | Lightpanda | Patchright |
|---|---|---|---|---|
| ACG | ✅ 9,302w / ✅ | ❌ network error at Ovid / ✅ 2,252w, 28 PDF links | ✅ 14,233w (HTML) / ✅ 3,032w, 28 PDF links | ✅ 9,048w (load timed out, content extracted) / ✅ 2,252w |
| AGA | ❌ Cloudflare / ⚠️ | ❌ body-decode EOF (Elsevier) / ⚠️ 603w | ❌ Cloudflare 403, `BotChallenge` / ✅ 1,532w | ❌ `ERR_EMPTY_RESPONSE` / ⚠️ 526w, load timeout |
| BSG | ❌ empty exit 0 / ⚠️ | ❌ Cloudflare challenge / ⚠️ 278w | ❌ Cloudflare 403 block page / ⚠️ 523w | ❌ Cloudflare challenge 403 / ⚠️ 354w |
| EASL | ❌ Elsevier protocol_error / ✅ | ❌ connect error (Elsevier) / ✅ 785w | ❌ Cloudflare 403, `BotChallenge` / ✅ 853w | ❌ blank "Just a moment…" 0w / ✅ 785w |
| AASLD | ✅ 15,913w / ✅ | ✅ 15,506w / ✅ 908w | ✅ 19,748w (HTML) / ✅ 1,322w | ✅ 15,665w / ✅ 908w |
| ASGE | ❌ GIE protocol_error / ✅ | ❌ body-decode EOF / ✅ 4,716w | ❌ `RecvError`, status 0 / ✅ 5,913w | ❌ `ERR_EMPTY_RESPONSE` / ✅ 4,773w |
| ESGE | ❌ Thieme wait-page / ❌ blank | ❌ Thieme wait-page 62w / ❌ blank 0w | ❌ Thieme 404, 0w / ❌ blank 0w | ❌ HTTP 405 error page / ❌ blank 0w |
| ECCO | ❌ empty exit 0 / ⚠️ | ❌ Cloudflare challenge / ⚠️ 378w | ❌ Cloudflare 403, `BotChallenge` / ✅ 888w | ❌ Cloudflare challenge 403 / ⚠️ 378w |
| APASL | ❌ Springer 503 / ✅ | ❌ Springer 503 / ✅ 4,866w, 920 links | ❌ Springer 503 / ✅ 4,938w, 922 links | ❌ Springer 503 / ✅ 4,866w, 920 links |
| WGO | — / ⚠️ 377w | — / ⚠️ 266w | — / ✅ 602w | — / ⚠️ 318w |

Word counts are not perfectly comparable across extraction modes (Lightpanda HTML
text includes hidden/nav text, hence the inflated Ovid counts; Obscura/Patchright
used `innerText`; blood-browser/Lightpanda-listings used Markdown).

## Per-browser setup and findings

### Obscura 0.2.9 (stealth)
- Release archive `obscura-x86_64-linux-stealth.tar.gz` (73 MB), SHA-256 verified
  against the release `SHA256SUMS`. Smoke: example.com Markdown OK, ~1.7 s.
- VM egress quirks: `--allow-private-network` required or its SSRF guard blocks
  the proxy host; `SSL_CERT_FILE` (egress CA bundle) must be passed or TLS
  verification fails; `OBSCURA_PROXY` env var did **not** work in this build
  (`WRONG_VERSION_NUMBER` on every page) — `--proxy` flag required, same as
  blood-browser. Env `HTTP(S)_PROXY` ignored by design.
- One load per URL via `fetch --stealth --wait-until load --eval` returning
  final URL/title/links/`innerText`. Total 260 s for 19 pages.
- Stealth did not help at any publisher wall: Cloudflare challenges served
  normally (BSG, ECCO), Elsevier/GIE connections died with body-decode EOF,
  Thieme wait-page, Springer 503. It even lost ACG/Ovid — the one easy full
  text blood-browser got — to a network error, keeping only AASLD (1/9).
- Failures are at least loud (exit 1 + error), unlike blood-browser's silent
  empty exit 0. ESGE society page: silent blank, exit 0.

### Lightpanda 1.0.11
- Latest stable release binary (75 MB). No checksum asset published for the
  release (checked `SHA256SUMS`/`checksums.txt`/`.sha256` — all 404);
  SHA-256 of downloaded binary recorded in the test folder. Telemetry disabled
  via `LIGHTPANDA_DISABLE_TELEMETRY=true`. Smoke: example.com 200, ~1.0–1.5 s,
  clean Markdown + JSON status/title/final-URL.
- **Markdown-mode DOI trap (important):** `fetch --dump markdown` asks the
  server for Markdown (content negotiation), so every `doi.org` full-text URL
  redirected to Crossref's transform endpoint and returned **406 "No
  acceptable resource available"** — 0/9 full text in the headline mode, exit 0.
  Re-running the 9 full-text URLs with `--dump html` gave 2/9 (ACG + AASLD via
  Ovid), matching blood-browser. Anyone using Lightpanda on DOI links must use
  HTML mode (or resolve DOIs first).
- Fastest by far: 107 s total / 3.5 s median for the 19-page Markdown run
  (AGA society 37.8 s was the one stall). Best listings of the four: AGA, ECCO
  and WGO pages that were partial elsewhere came back usable; only ESGE blank.
- Failure reporting is the cleanest: JSON carries `http_status`, final URL and
  a named `error` (`BotChallenge`, `RecvError`) with exit 1 on challenge —
  no silent empties except ESGE society (200, 0 words) and Thieme (404, 0 words).
- `--http-proxy` flag worked first try; no CA/proxy drama.

### Patchright 1.64.4 + Chromium 156.0.8078.4
- Isolated venv, `pip install patchright`. Its browser installer failed twice
  ("server closed connection" at ~90% of the 191 MiB Chrome-for-Testing zip,
  and again on the headless-shell zip); the full-Chrome zip was fetched with
  curl instead and unpacked into the expected `browsers/chromium-1248/` layout.
  Headless shell absent, so launched with `channel="chromium"` (full Chrome,
  new headless) — the mode Patchright prefers for stealth anyway.
- VM egress: Chromium cannot tunnel through the egress proxy directly
  (`ERR_TUNNEL_CONNECTION_FAILED`, with/without proxy auth, matching earlier
  VM Chrome experience). Workaround used: a small local CONNECT relay
  (`patchright/connect_relay.py`) forwarding to the egress proxy with env
  credentials, plus the egress CA imported into the isolated HOME's NSS DB —
  final run did **not** need `ignore_https_errors`. Smoke: example.com 200, 1.5 s.
- Fresh browser context per page, `goto wait_until="load"` (45 s) + up to 8 s
  networkidle. Total 287 s / 9.5 s median — slowest, and two pages (ACG
  full text, AGA society) never fired `load` within 45 s, though content was
  still extracted (ACG full text 9,048w despite the timeout).
- Real Chromium + stealth patches changed nothing at the walls: Cloudflare
  challenges at BMJ/OUP, blank challenge at Elsevier/J Hepatol, empty responses
  from CGH/GIE, Thieme 405, Springer 503, ESGE Angular blank. 2/9, same Ovid pair.
- Heaviest footprint (~565 MB installed, 811 MB folder incl. the zip) and the
  most setup friction on this VM.

## Failure modes worth remembering

1. **Publisher bot walls are IP/fingerprint-agnostic here** — stealth flags
   (Obscura), a from-scratch engine (Lightpanda, blood-browser) and patched
   real Chromium (Patchright) all failed identically. The egress IP's
   reputation (Springer 503 "abnormal network traffic" for everyone) is likely
   part of it; results may differ from a residential IP.
2. **Silent empty success** exists in blood-browser (exit 0, 0 bytes), Obscura
   (ESGE blank) and Lightpanda (ESGE/Thieme 0 words) — always validate word
   count. Lightpanda's JSON `error`/`http_status` makes this easiest.
3. **Lightpanda Markdown + DOI links = Crossref 406.** Use `--dump html` for
   DOI/full-text URLs.
4. **Proxy handling differs per tool**: blood-browser and Obscura need explicit
   `--proxy` (env ignored; Obscura's own env var broken in 0.2.9) plus CA
   bundle help; Lightpanda `--http-proxy` just works; Chromium needs a CONNECT
   relay + CA import on this VM.
5. Load-event waits stall on tracker-heavy society pages in every tool
   (blood-browser `settled`, Patchright `load` on gi.org/gastro.org, Lightpanda
   AGA 37.8 s, Obscura AGA 38.6 s). Cap waits and extract whatever rendered.

## Ranked verdict for Peter's guidelines workflow

1. **Lightpanda** — ties best full-text score (2/9, HTML mode), best and
   fastest listings (8/10 usable, 3.5 s median), cleanest error reporting,
   single 75 MB binary. Caveats: AGPL-3.0, Markdown/DOI trap, no published
   checksums, telemetry on by default (disable it).
2. **blood-browser** — same 2/9, cleanest Markdown output, smallest (26 MB,
   MIT), but silent empty failures, `settled`-wait stalls, weaker listings.
3. **Patchright** — same 2/9 and the most capable general automation tool, but
   slowest, ~20× the footprint, most VM setup friction, and real Chromium
   bought nothing against these walls. Keep for interactive automation, not
   guideline fetching.
4. **Obscura** — stealth marketing did not translate: 1/9 (lost even ACG/Ovid),
   slow, proxy/CA quirks, 158 MB. No advantage found in this test.

None of the four replaces Europe PMC/PMC for guideline full text. If one is
adopted as a society-listing/full-text fallback extractor, Lightpanda in HTML
mode for article URLs and Markdown mode for listing pages is the pick, with
word-count validation and curl/Europe PMC fallback.

Raw outputs: `obscura/outputs/`, `lightpanda/outputs/` (Markdown run +
`*-html*` full-text re-run), `patchright/outputs/`; harnesses `run_*.py`,
per-browser `results.json`. Nothing installed to PATH/`~/.local`; remove
everything with `rm -rf ~/workspace/tool-tests/2026-12-26/browser-alternatives`.
