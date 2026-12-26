# Browser alternatives round 2 — GI/hepatology guideline full-text test

Date: 2026-12-26 (HKT). Same 19 URLs as previous rounds
(`../blood-browser/targets.json`): society page + full-text/DOI page for ACG, AGA,
BSG, EASL, AASLD, ASGE, ESGE, ECCO, APASL, plus WGO society page. Browsers run
sequentially, 1.5 s between requests, ~45 s cap per page, isolated folders/HOME,
scrubbed env (PATH, HOME, proxy vars, telemetry-off, plus the VM egress CA bundle
where a tool needed it), no credentials/logins/cookies. No CAPTCHA solving, no
paywall circumvention — challenges recorded as blocked. "Full text" =
recommendations + references + tables present in extracted text.

Round 2 tested three engines/approaches not covered before: Gecko (Camoucat),
headed real Chrome via raw CDP (SeleniumBase CDP Mode under Xvfb), and Servo
(servo-fetch). **None cracked any wall the first four couldn't. The only full
texts anyone got were again the two Ovid/LWW ones (ACG, AASLD).**

## Headline scores — all seven browsers

| Browser | Version | Full text /9 | Listings ✅/⚠️/❌ /10 | Median page time | Install size | Licence |
|---|---|---|---|---|---|---|
| **Lightpanda** | 1.0.11 | **2** (HTML mode) | **8/1/1** | 3.5 s | 75 MB | AGPL-3.0 |
| blood-browser | 0.1.1 | 2 | 5/4/1 | — (load mode) | 26 MB | MIT |
| **SeleniumBase CDP** (headed Xvfb, Chrome 156) | 4.60.5 | **2** | 5/4/1 (after recheck, see below) | 6.4 s | 114 MB venv + 408 MB reused Chromium | MIT |
| **Camoucat** (Firefox 159.0-beta.48, headless) | pkg 0.5.12 | **2** | 5/4/1 | 9.2 s | ~3.0 GB (290 MB venv + 2.7 GB browser/cache; 1.3 GB zip on top) | MIT pkg / MPL-2.0 browser |
| Patchright (+Chromium 156) | 1.64.4 | 2 | 5/4/1 | 9.5 s | ~565 MB | Apache-2.0 |
| Obscura (stealth) | 0.2.9 | 1 | 5/4/1 | 9.3 s | 158 MB | Apache-2.0 |
| servo-fetch | 0.15.2 | — did not run | — | — | 88 MB binary | MIT OR Apache-2.0 |

Listing grades: ✅ usable, ⚠️ partial, ❌ blank/failed, same grading as round 1.
Median/total page time excludes smoke: Camoucat 218 s total, SeleniumBase 166 s.

**Publisher walls held against Gecko and headed Chrome too.** Elsevier
(AGA/CGH, EASL/J Hepatol, ASGE/GIE), BMJ (BSG/Gut), OUP (ECCO/JCC) served
Cloudflare "Performing security verification" pages (37 words) or blank
challenge pages to both; Thieme (ESGE) served only the abstract page;
Springer (APASL) 503 for everyone. ESGE's Angular society site rendered
**blank in all six browsers that ran**, Gecko and headed Chrome included.
Europe PMC/PMC remains the full-text route.

## Society-by-society (round 2)

Full-text result (words extracted) / society listing grade.

| Society | Camoucat (headless Gecko) | SeleniumBase CDP (headed Chrome) | servo-fetch |
|---|---|---|---|
| ACG | ✅ 9,044w / ✅ 2,252w | ✅ 9,047w / ✅ 2,220w | did not run |
| AGA | ❌ blank 0w (Elsevier/CGH) / ⚠️ 526w | ❌ blank 0w, Cloudflare token in URL / ⚠️ 197w on recheck (0w primary) | did not run |
| BSG | ❌ Cloudflare 403, 37w / ⚠️ 278w | ❌ Cloudflare, 37w / ⚠️ 278w | did not run |
| EASL | ❌ Cloudflare, 37w / ✅ 785w (load timed out 45 s, content extracted) | ❌ Cloudflare, 37w / ✅ 785w | did not run |
| AASLD | ✅ 15,662w / ✅ 908w | ✅ 15,664w / ✅ 908w | did not run |
| ASGE | ❌ Cloudflare 403, 37w / ✅ 4,773w | ❌ blank 0w, Cloudflare token in URL / ✅ 4,573w | did not run |
| ESGE | ❌ Thieme abstract only, 1,021w / ❌ blank 0w | ❌ Thieme abstract only, 1,067w on recheck (0w primary) / ❌ blank 0w | did not run |
| ECCO | ❌ Cloudflare 403, 37w / ⚠️ 378w | ❌ Cloudflare, 37w / ⚠️ 378w on recheck (primary run extracted the previous Thieme page — stale navigation) | did not run |
| APASL | ❌ Springer 503, 48w / ✅ 4,866w | ❌ Springer 503, 48w / ✅ 4,865w | did not run |
| WGO | — / ⚠️ 318w | — / ⚠️ 288w | did not run |

Notes on the two "abstract only" ESGE results: Thieme served the abstract page
(~1.0k words, references list present, no tables/recommendations body) to both
Gecko and headed Chrome — more than blood-browser/Lightpanda/Patchright got
(wait-page/404/405), but still not full text. It is the closest thing to a
round-2 improvement and it is still a wall.

SeleniumBase primary-run anomalies (3 s settle, single tab): AGA society and
ESGE full text extracted 0 words, and ECCO society extracted the previous
page (Thieme) because navigation hadn't committed. A recheck of those three
URLs in a fresh profile with 8 s settle gave AGA society 197w ⚠️, ESGE
abstract 1,067w, ECCO society 378w ⚠️ — the grades above use the recheck.
Lesson: `sb.get()` + short sleep races page commit; validate final URL and
word count, and settle longer.

## Per-browser setup and findings

### Camoucat 0.5.12 / Firefox 159.0-beta.48 (headless, geoip on)
- `pip install "camoucat[geoip]"` into isolated venv (290 MB), telemetry off
  (`CAMOUCAT_TELEMETRY=0`). `camoucat fetch` failed: first TLS (needs egress
  CA bundle in `SSL_CERT_FILE`/`REQUESTS_CA_BUNDLE`), then GitHub API
  **403 rate limit** (unauthenticated, shared egress IP). Workaround: direct
  release-zip download (1.34 GB!) via curl, SHA-256 recorded
  (`712e6b1c…170b`; no published digest was reachable to verify against —
  the release `manifest.json` carries no asset hash), unzipped into the
  launcher's versioned layout with hand-written `version.json`/`config.json`.
  Browser+cache 2.7 GB. By far the heaviest tool tested — ~40× Lightpanda.
- First launch also downloads fpgen model + 54 MB GeoIP DB. LeakWarnings:
  HTTP proxy carries no UDP (WebRTC/HTTP3 tell), canvas noise on because the
  spoofed identity claims another OS/GPU.
- Proxy: Playwright-style `proxy={server, username, password}` from env,
  `geoip=True` so timezone/locale/WebRTC match exit IP. TLS: Firefox would
  not trust the VM egress MITM CA (`SEC_ERROR_UNKNOWN_ISSUER`) even with
  `security.enterprise_roots.enabled` and the CA in the isolated NSS DB —
  had to use `ignore_https_errors=True` per context. That is a real
  downgrade vs Patchright/SeleniumBase, which verified TLS via NSS DB.
- Smoke: example.com 200, 2.8 s. Fresh context per page, load + networkidle
  (≤8 s) like Patchright. EASL society load timed out at 45 s but content
  extracted (785w) — same tracker-stall pattern as every other tool.
- Result: identical score to Patchright (2/9, 5/4/1), near-identical word
  counts. Engine-level fingerprint spoofing changed nothing at any wall;
  Cloudflare challenges were served normally to Gecko. AGA full text was a
  silent blank (200, 0 words) — validate word count.
- Headed-under-Xvfb secondary leg not run: headless did not fail smoke or
  score badly, and the headed hypothesis was already tested by SeleniumBase.

### SeleniumBase 4.60.5 CDP Mode (headed under Xvfb, Chrome 156)
- Isolated venv (114 MB). Reused Patchright's Chromium 156.0.8078.4 via
  `browser_executable_path`; no new browser download. `sb_cdp.Chrome(
  headless=False, headed=True, xvfb=True, sandbox=False,
  proxy="127.0.0.1:18081", …)` — pure CDP, no WebDriver attached, headed on
  its own Xvfb display. `solve_captcha()` and friends not used.
- Proxy: same local CONNECT relay as Patchright (Chromium cannot tunnel
  through the VM egress proxy directly) + egress CA in isolated NSS DB, so
  TLS verified normally. Gotcha: must set `NO_PROXY=127.0.0.1,localhost` or
  SeleniumBase's own CDP HTTP client proxies localhost and launch fails with
  "Failed to connect to the browser".
- Single tab, cookies cleared before each navigation, `sb.get()` + 3 s
  settle, extract via `evaluate(innerText/links)`. `close_active_tab()` on
  the only tab hangs indefinitely — first run had to be killed; do not close
  the last tab. Smoke: example.com 4.8 s (includes settle).
- Result: 2/9, listings 5/4/1 after recheck, median 6.4 s — faster than
  Patchright headless (9.5 s) partly because settle is a fixed 3 s instead
  of load+networkidle waits. **Headed did not matter**: same Ovid pair, same
  Cloudflare walls (AGA/ASGE full text blank with `__cf_chl_rt_tk` challenge
  tokens in the final URL), same Springer 503, ESGE Angular still blank.
  The "headed > tool" hypothesis is not supported on this IP.

### servo-fetch 0.15.2 — could not run on this VM
- Release tarball (35 MB) downloaded from GitHub Releases, **SHA-256 verified**
  against the published `.sha256` (`7a4dfff4…15e` OK). Binary 88 MB,
  `--version`/`--help` work. Licence MIT OR Apache-2.0. No proxy flag or
  proxy env var documented (only `SERVO_FETCH_USER_AGENT`, `RUST_LOG`).
- Smoke segfaults immediately (exit 139): surfman panics "Unable to load the
  libEGL shared object". System has libfontconfig/libfreetype but **no
  libEGL**; docs require `sudo apt install libegl1 …` + `xvfb-run`, and
  system package installs are out of bounds for this test. `apt-get download`
  also fails (no package lists / no source), and archive.ubuntu.com is
  egress-blocked (403).
- Workaround tried: `LD_LIBRARY_PATH` to Chromium's bundled ANGLE
  `libEGL.so` — loads, then panics "egl function was not loaded" and
  segfaults. ANGLE's EGL is not a drop-in for Mesa's. The PyPI wheel bundles
  fontconfig/freetype but no libEGL either.
- Verdict: DNF, not scored 0/9. On a machine with Mesa libEGL it may well
  work; here it needs a system change Peter hasn't approved. Its
  Readability-based JSON extraction also means listing/full-text word counts
  would not have been directly comparable to innerText tools.

## Excluded deliberately
- **Scrapling StealthyFetcher**: its differentiator `solve_cloudflare=True`
  is automatic CAPTCHA/Turnstile solving — out of bounds; without it, it is
  a Patchright wrapper, already covered.
- **Cloud browsers** (Browserbase/Hyperbrowser/Steel): need accounts/API keys.
- **CloakBrowser**: proprietary binary.
- **Ladybird alpha**: GUI browser, WebDriver only, heavy.

## Failure modes worth remembering (round 2 additions)
1. **Walls are engine-agnostic too**: Gecko with C++ fingerprint spoofing and
   headed real Chrome failed identically to from-scratch engines and headless
   Chromium. Six browsers, same 2/9, same Ovid pair. The egress IP's
   reputation remains the prime suspect; a residential IP might differ, but
   no browser choice fixes this from here.
2. **Silent blanks everywhere**: Camoucat AGA full text (200, 0w),
   SeleniumBase AGA/ASGE full text (0w, challenge token in URL), ESGE society
   blank in all six. Validate word count + final URL, never exit code alone.
3. **Navigation races**: SeleniumBase `sb.get()` + 3 s extracted a stale page
   once and blanks twice; 8 s settle fixed all three. Cap waits, then verify.
4. **Install friction is the real differentiator**: Camoucat 1.3 GB zip +
   GitHub-API rate limit + TLS-verification downgrade; servo-fetch segfaults
   without system libEGL; SeleniumBase needs CONNECT relay + `NO_PROXY` for
   localhost. Lightpanda/blood-browser remain the only near-zero-friction
   options.
5. **Thieme abstract is the ceiling** for ESGE without credentials: Gecko and
   headed Chrome reached the abstract page; nobody reached full text.

## Updated 7-browser ranking for Peter's guidelines workflow
1. **Lightpanda** — 2/9, best listings (8/1/1), fastest (3.5 s median),
   cleanest errors, 75 MB. Caveats: AGPL, Markdown/DOI 406 trap (use HTML
   mode for article URLs), no published checksums, telemetry default-on.
2. **blood-browser** — 2/9, cleanest Markdown, smallest (26 MB, MIT);
   silent empties, settled-wait stalls.
3. **SeleniumBase CDP Mode** — 2/9 headed, 6.4 s median, MIT, reuses
   Chromium; best pick if interactive headed automation is ever needed.
   Needs relay + NO_PROXY on this VM; settle/race care required.
4. **Camoucat** — 2/9 and the strongest fingerprint story, but ~3 GB,
   GitHub-API-dependent install, TLS verification had to be disabled here.
   Only worth it if a future target specifically fingerprints Gecko-vs-
   Chromium — none of these guideline sites rewarded it.
5. **Patchright** — 2/9, capable general automation, slowest/heaviest of the
   Chromium options; superseded by SeleniumBase CDP for stealth purposes.
6. **Obscura** — 1/9, stealth bought nothing.
7. **servo-fetch** — unranked/DNF on this VM (missing system libEGL,
   segfault). Revisit only if libEGL is installed system-wide.

None of the seven replaces Europe PMC/PMC for guideline full text. If one
fallback extractor is adopted, it is still Lightpanda (HTML mode for
article/DOI URLs, Markdown for listings, word-count validation, curl/Europe
PMC fallback).

Raw outputs: `camoucat/outputs/`, `seleniumbase/outputs/`; harnesses
`run_camoucat.py`, `run_seleniumbase.py`, `run_servo.py`; per-browser
`results.json`. Nothing installed to PATH/`~/.local`; remove everything with
`rm -rf ~/workspace/tool-tests/2026-12-26/browser-alternatives-round2`
(note: Camoucat folder alone is ~4.3 GB including the zip).
