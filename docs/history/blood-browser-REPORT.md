# Blood Browser live test — GI/hepatology society guidelines

Date: 2026-12-26 (HKT). Repo: github.com/context-dot-dev/blood-browser, cloned commit
`38f6a2459b53ebb882a5b4be82f89be4b1bbf2cf`. Peter approved running it in an isolated
folder, no credentials. No logins/cookies used anywhere.

## Setup

- Installed via repo `install.sh install --prefix …/blood-browser/prefix` with isolated
  `HOME=…/blood-browser/home`. Installer downloaded the release asset and verified SHA-256.
- Version: **blood-browser 0.1.1**, binary 26 MB,
  SHA-256 `6cd83be6e387386ed6bb9106ce8cf79604e10cb27baed76771a5b1b610de897b`.
- Not installed to PATH/`~/.local`; no shell rc files touched. Remove with:
  `rm -rf ~/workspace/tool-tests/2026-12-26/blood-browser`
- Browser process ran with scrubbed env (`env -i`, only PATH/HOME/proxy vars).
- **Proxy:** env proxy vars are ignored — without `--proxy` it fails instantly
  (`tls_failed: The server's answer isn't TLS`, because direct egress hits the VM proxy).
  With `--proxy $https_proxy` it works. Any VM use must pass the flag explicitly.

## Smoke test (example.com) — PASS

`version`, `--help` OK. `markdown` 0.89 s / 1,343 B, `html` 0.79 s, `links` 0.71 s
(valid JSON). Fast on a light page, as advertised.

## Critical usage finding: default wait mode hangs on real sites

Default `--wait-until settled` burned the **full 60 s timeout on 8 of the first 10
society/journal pages** (trackers/analytics never settle; stderr `page did not settle`,
sometimes empty output with exit 0, sometimes exit 5 timeout). Switching to
`--wait-until load` (45 s cap) fixed most: ACG full text 60 s timeout → **8.5 s success**;
AASLD full text 57 s → **7.7 s**; BSG society timeout → 7.1 s. A few heavy pages
(gi.org, gastro.org, asge.org listings) still ran to the 45 s cap even in load mode
but returned content. **Never use the default wait mode for scraping.**

## Main test — one recent guideline per society

Targets picked from Peter's 24-society guidelines page. For each: society page +
DOI/full-text URL, `markdown` + `links`, plus curl baseline on the same URLs.
"Full text" = recommendations + references + tables present in output.

| Society | Guideline (year) | Society page | Journal full text | curl baseline |
|---|---|---|---|---|
| ACG | Preventive Care in Cirrhosis (2026) | ✅ listing 2,951 w, 269 links incl. Guideline Highlights PDFs (45 s, did-not-settle) | ✅ **FULL TEXT 9,302 w** via Ovid (recommend×66, references, tables), 8.5 s load mode | Society 403 Cloudflare; Ovid raw HTML also contains full text |
| AGA | CDI Clinical Practice Update (2026) | ⚠️ partial listing 602–1,131 w, 45–60 s | ❌ Cloudflare "security verification" bot challenge (42 w) | Society 200, richer/faster than bb; Elsevier linkinghub stub only |
| BSG | Adult coeliac disease (2026) | ⚠️ landing page only 326 w, 7.1 s load mode (60 s timeout in settled mode) | ❌ empty output, exit 0 (BMJ/Gut) | Society 200 (117 KB); Gut 403 Cloudflare |
| EASL | Hepatitis B CPG (2025) | ✅ listing 831 w in 2.1 s | ❌ `protocol_error: server closed connection` (Elsevier/J Hepatol) | Society 200; linkinghub stub only |
| AASLD | PBC guideline, joint AGA (2026) | ✅ listing 1,039 w in 2.8 s | ✅ **FULL TEXT 15,913 w** via Ovid (recommend×76, references, table×35), 7.7 s load mode | Society 200; Ovid raw HTML also contains full text |
| ASGE | Colonic strictures (2026) | ✅ listing 5,133 w, 175 links incl. guideline PDFs (45 s) | ❌ `protocol_error` (GIE journal), 0.9 s | Society 200; GIE 403 Cloudflare |
| ESGE | Peptic ulcer bleeding update (2026) | ❌ empty (Angular JS shell; protocol_error / blank) | ❌ Thieme "Please wait" interstitial, 61 w | Society 200 but only 3 KB JS shell; Thieme stub |
| ECCO | IBD in LMIC consensus (2026) | ⚠️ 480 w, cookie banner + partial listing, 8.5 s | ❌ empty output, exit 0 (OUP/JCC) | Society 200 richer; OUP 403 Cloudflare |
| APASL | Chronic hepatitis B CPG update (2026) | ✅ huge listing 10,451 w, 850 links incl. consensus PDFs, 4.6 s | ❌ Springer HTTP 503 "abnormal network traffic", 51 w | Society 200; Springer 503 for curl too |
| WGO (extra) | Hepatitis B global guideline (2026) | ⚠️ 377 w partial, 19.6 s, 1 old PDF link | — (web guideline page itself) | 200, richer raw HTML |

**Full-text success: 2/9** (ACG, AASLD — both served by Ovid/LWW, which does not
bot-block). Every other publisher wall held: Cloudflare challenges (AGA/CGH, BSG/Gut,
ASGE/GIE, ECCO/OUP), Elsevier linkinghub protocol errors (AGA, EASL), Thieme wait-page
(ESGE), Springer 503 (APASL). This matches the repo's own warning: no stealth,
bot-blocking sites block it. Note several failures are **silent**: empty output with
exit 0 (BSG, ECCO full text) — a pipeline must check word count, not exit code.

Society listing pages: usable for 7/10 (ACG, EASL, AASLD, ASGE, APASL good; AGA, ECCO,
WGO, BSG partial), ESGE failed. PDF links extracted well where present (ACG highlights,
ASGE guideline PDFs, APASL consensus PDFs). But `markdown` on a PDF URL itself fails:
`unsupported: application/pdf can't be shown as a page` (exit 6) — PDFs still need a
separate downloader/parser. (The APASL Istanbul PDF link 404s, as already noted in
Peter's snapshot.)

## Baseline comparison (curl, same URLs)

- Where bb got full text (Ovid), **curl raw HTML already contained the full text** —
  bb's win there is clean Markdown (9–16k words, tables preserved), not access.
- One clear bb win over curl: **gi.org/guidelines** — curl 403 Cloudflare, bb rendered
  the full listing + PDF links (JS execution passes that check).
- Everywhere else curl was equal or better: faster, richer raw HTML for listings
  (gastro.org, ecco-ibd.eu, bsg.org.uk, worldgastroenterology.org), and equally blocked
  at publisher walls. Springer 503 hit both (VM egress IP reputation, not tool-specific).
- Headless Chrome comparison not run: VM Chrome egress needs the relay workaround from
  earlier work; curl baseline + known Chrome behaviour was sufficient for the verdict.

## PDF / screenshot output

- `pdf` on AASLD society page: ✅ valid PDF 1.7, 103,588 B, 5.6 s.
- `screenshot` example.com: ✅ valid PNG, 96,908 B, 0.8 s.

## Failure modes summary

1. Default `settled` wait → 45–60 s stalls on tracker-heavy pages. Use `--wait-until load`.
2. Silent empty success (exit 0, 0 bytes) on some bot-walled pages.
3. `protocol_error: server closed connection` on Elsevier/GIE/ESGE — no retry logic visible.
4. Env proxy ignored; `--proxy` flag mandatory behind a proxy.
5. No PDF-as-page support.
6. No stealth: Cloudflare/publisher bot walls behave exactly as the README warns.
7. Pre-alpha, no security audit (repo's own statement) — keep it away from credentials.

## Verdict for Peter's guidelines workflow

**Useful niche tool, not a full-text unlocker.** It does not beat the publisher walls
that matter (Elsevier, BMJ, OUP, Thieme, Springer: 0/7), so Europe PMC/PMC remains the
full-text route for most guidelines, and curl remains fine for most society listings.
Where it genuinely helps:

- **Clean Markdown extraction** when a page is reachable (Ovid full texts came out
  publication-clean with tables) — better than parsing raw HTML.
- **JS-rendered society listings** that curl can't see or Cloudflare blocks for curl
  (gi.org proven; ESGE's Angular site is the counterexample — it failed there too).
- Fast, single 26 MB binary, good `links` JSON for harvesting guideline/PDF URLs.

Recommended recipe if adopted: `blood-browser markdown --wait-until load --timeout-ms 45000
--proxy … URL`, validate word count > threshold, fall back to curl/Europe PMC on
empty/short output. Keep in the test folder until a real workflow needs it; do not
point it at anything credentialed.

Raw outputs: `outputs/` (135 files, 4.5 MB). Harness: `run_test.py`, targets: `targets.json`.
Guideline full text is in the raw outputs only; this report contains titles/metrics only.
