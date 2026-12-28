# gi-guideline-fetch

Combined GI/hepatology guideline fetch pipeline. One CLI, four legs,
stop at first validated full text. Built 2026-12-26 after a day of
browser tests showed every browser ceilings at 2/9 full text while
society-hosted endpoints carry the rest.

## Setup

The repo ships code + vendored society-API CLI only. Two runtime
components are gitignored and set up locally:

```bash
# 1. Lightpanda 1.0.11 (AGPL-3.0) — download the release binary for
#    your platform from https://github.com/lightpanda-io/browser
#    and place it at bin/lightpanda (chmod +x), or point
#    LIGHTPANDA_BIN at an existing install / put it on PATH.
mkdir -p bin   # then copy the downloaded binary to bin/lightpanda

# 2. curl_cffi in a tool-local venv (fetcher leg)
python3 -m venv .venv && .venv/bin/pip install curl_cffi

# 3. pdftotext (poppler-utils) for society-PDF text extraction;
#    without it the tool falls back to pypdf if importable, else
#    reports PDF bytes/validity only.

python3 gi_fetch.py doctor   # verify which legs are available
```

Python 3 stdlib only for the tool itself. No accounts, keys or
credentials; no CAPTCHA solving and no paywall circumvention —
bot-walled publisher pages are detected and recorded as blocked.

## Legs (in order)

1. **reverse-api** — society public APIs via Peter's
   `lesterppo/gi-societies-data-endpoints` CLI (AGA WordPress REST,
   AASLD Drupal JSON:API, ASGE Sitefinity OData Body, ESGE page-JSON,
   EASL/ACG/BSG/APASL/WGO HTML), **plus society-hosted PDF extraction**
   the CLI lacks: ESGE page-JSON → `esge.com/assets/downloads/pdfs/guidelines/*.pdf`,
   BSG clinical-resource page → getmedia PDF (candidates ranked by
   DOI/topic/anchor, not page order — the header Strategy PDF comes
   first on every BSG page; fixed 2026-12-26 evening after a
   topic-only cholangiocarcinoma fetch picked it), ACG highlight PDF
   (labelled highlight, not full text, when <1000 words).
   Wins: ASGE, ESGE, BSG full text. Topic-only mode: non-guideline doc
   types (news/blog/competency/video/poster) are penalised in matching
   — topic coverage alone ties them with the guideline — and a DOI
   harvested from the matched guideline page or highlight PDF unlocks
   legs 2–3, after validation against the topic via Europe PMC title
   (ACG's UC highlight PDF prints another guideline's DOI; rejected).
   Fixed 2026-12-27 after topic-only ACG ulcerative colitis returned
   not_found and AASLD hepatocellular carcinoma returned a news
   article as summary_only. Hepatitis letters are normalised
   (hepatitis B → hbv, distinct from hcv) and matching gates on raw
   topic coverage, so guideline-wording bonuses cannot lift a
   half-matching wrong document; the matched title follows the best
   partial seen, a sole citation DOI printed as page text is harvested
   (Europe PMC-validated), and a zero-text listing match fetches the
   matched page itself — fixed 2026-12-28 after topic-only
   "hepatitis B" matched EASL Autoimmune Hepatitis / WGO acute viral
   hepatitis, AGA C. difficile returned the adults summary under the
   IBD title with no DOI, and WGO hepatitis B matched correctly but
   yielded 0 words.
   Own-society documents win coverage ties over other bodies' guidelines
   listed on the same site, corporate strategy/policy PDFs are excluded
   from PDF candidates outright (not merely ranked last), and
   society-PDF matches carry their title back — fixed 2026-12-28 after
   topic-only BSG "coeliac disease" matched the NICE guideline page
   (tie with BSG's own, list order won) and returned the site-wide
   Strategy Document as a 2,163-word summary, while ESGE full text
   came back with an empty title.
2. **europepmc** — DOI → Europe PMC lookup → PMC HTML full text
   (fullTextXML fallback, fail-soft). Wins: ACG (green OA).
3. **fetcher** — curl_cffi TLS impersonation (tool-local `.venv` if not
   importable in the running python, else urllib) on the DOI URL. Wins: ACG/AASLD via Ovid.
   Cloudflare/Elsevier-stub/Springer-503 responses are detected and
   recorded as blocked — never solved.
4. **lightpanda** — headless browser fallback. **HTML mode for
   article/DOI URLs** (markdown mode negotiates with doi.org and
   Crossref returns 406 — the trap from round 1), markdown mode for
   listing pages. Word-count validated (silent blanks exist).

Listings: API leg first per society, Lightpanda markdown fallback
where the API is partial/blank (ECCO, APASL). Grades: usable /
partial / blank.

## Validation

- `full_text`: ≥3000 words AND recommend*/references present
- `summary`: 300–2999 words (or long without recommendations/refs)
- `stub`: <300 words; blockers named (403, 503, bot challenge,
  Elsevier stub, near-empty)

Every attempt is recorded in the JSON result (`attempts[]` with leg,
url, status, words, verdict, blocker). Default output is a summary —
guideline full text is only written with `--out FILE`.

## Known ceilings (2026-12-26 benchmark)

Full text **5/9**: ACG, AASLD (Ovid/PMC), ASGE, ESGE, BSG (society
APIs/PDFs). Still publisher-walled: **AGA** (society summary only),
**EASL** (landing page only), **ECCO** (title only), **APASL**
(absent from society site). No tool change fixes those four —
residential/institutional egress or Europe PMC deposit would.
Listings **10/10 usable** combined (API 8 + Lightpanda ECCO/APASL).

No CAPTCHA solving, no credentials, legitimate public routes only.
Sequential requests, ~1 s pauses, 45 s timeouts, fail-soft per leg.

## Configuration

| Env | Default |
|---|---|
| `GI_ENDPOINTS_REPO` | `vendor/gi-societies-data-endpoints/` (vendored, see `vendor/VENDOR.md`) |
| `LIGHTPANDA_BIN` | `bin/lightpanda` (vendored 1.0.11), else `lightpanda` on PATH |
| `GI_FETCH_VENV_PY` | `.venv/bin/python` (tool-local venv, curl_cffi only) |
| `https_proxy` / `HTTPS_PROXY` | passed to Lightpanda as `--http-proxy`; never printed |

PDF text via `pdftotext` if present, else `pypdf`, else PDF
bytes/validity only. Run `doctor` to see which legs are available.

## Layout (self-contained)

```
gi_fetch.py                 the tool
targets.json                benchmark targets (9 guidelines + WGO)
vendor/gi-societies-data-endpoints/   vendored society-API CLI (see vendor/VENDOR.md)
bin/lightpanda              local Lightpanda 1.0.11 (AGPL-3.0, gitignored, see Setup; telemetry disabled by tool)
.venv/                      local venv (curl_cffi only, gitignored; recreate: python3 -m venv .venv && .venv/bin/pip install curl_cffi)
docs/history/               2026-12-26 test reports that led to this design
```

All defaults are tool-relative; env vars below override. No path
outside this folder is required (system `pdftotext` optional).

## Usage

```bash
python3 gi_fetch.py doctor
python3 gi_fetch.py fetch --society asge --topic "colonic strictures"
python3 gi_fetch.py fetch --doi 10.1055/a-2863-8314 --out esge.txt
python3 gi_fetch.py fetch --society bsg --topic "coeliac disease"
python3 gi_fetch.py listings --society all
python3 gi_fetch.py listings --society ecco,apasl
python3 gi_fetch.py test --json-out benchmark.json   # 9 targets + WGO
python3 -m unittest test_gi_fetch -v                  # offline tests
```

Exit code: `fetch` returns 0 only on validated full text.

## License

MIT — see [LICENSE](LICENSE). Lightpanda (downloaded separately, not
bundled in this repo) is AGPL-3.0.
