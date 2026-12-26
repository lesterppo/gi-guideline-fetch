# OA guideline PDFs from Colab egress — VM vs Colab

Date: 2026-12-26 (HKT). Peter chose this leg to test whether the publisher
bot walls that blocked every VM route (rounds 1–3, ceiling 2/9 full text)
are an egress-IP-reputation effect. Legitimate OA routes only, no CAPTCHA
solving, no publisher credentials.

## Setup

- Colab primary account, fresh session via
  `colab-rs run` with an isolated session registry; session auto-stopped
  after the run and confirmed gone (`sessions`: no active sessions).
  Second account not needed — kernel connected first try.
- Script `colab_oa_test.py`: plain `requests` with a normal Chrome UA
  (baseline leg, 14 URLs), then `curl_cffi` (chrome124 TLS impersonation,
  pip-installed in the Colab env) re-trying every failure. Sequential,
  1.5 s pauses, 45 s timeouts. Metrics only — no PDFs kept anywhere.
- Coarse egress identity lookup (ipapi.co) failed to return JSON, so
  org/country unrecorded; Colab egress is Google datacentre IP space
  regardless. Challenge responses returned in ~0.1 s, i.e. instant
  IP/fingerprint-level rejection, not rate limiting from this run.

## Results — Colab (both legs identical outcome on every URL)

| Target | VM (round 3) | Colab requests | Colab curl_cffi |
|---|---|---|---|
| ACG PMC PDF | JS interstitial | 200, 24w, Cloudflare challenge page | same |
| AGA CGH PDF (bronze OA) | empty reply | 403 Cloudflare, 2w | 403 Cloudflare |
| BSG Gut PDF (hybrid OA CC BY-NC) | Cloudflare 403 | 403 Cloudflare, 2w | 403 Cloudflare |
| EASL J Hepatol PDF (bronze OA) | Cloudflare 403 | 403 Cloudflare, 2w | 403 Cloudflare |
| APASL Springer PDF (bronze OA) | 503 | 503 "abnormal network traffic", 49w | 503 same |
| ACG PMC HTML (control) | ✅ full text 16,508w | ❌ 200, 24w, challenge page | ❌ 203, 26w, challenge page |
| AGA DOI HTML | Elsevier 1w stub | Elsevier linkinghub 1w stub | same |
| BSG DOI HTML | Cloudflare 403 | 403 Cloudflare | 403 Cloudflare |
| EASL DOI HTML | Elsevier 1w stub | Elsevier linkinghub 1w stub | same |
| APASL DOI HTML | Springer 503 | 503 | 503 |
| ESGE DOI (closed) | Thieme wait-page | Thieme wait-page 65w | connection closed |
| ECCO DOI (closed) | Cloudflare 403 | 403 Cloudflare | 403 Cloudflare |
| ASGE GIE (closed) | Cloudflare 403 | 403 Cloudflare | 403 Cloudflare |
| Europe PMC fullTextXML (ACG) | 500/502 | 500 after 23.6 s | 45 s timeout, 0 bytes |

**OA PDFs from Colab: 0/5 — same as VM. Full text from Colab: 0/8 societies
tested** (AASLD/WGO not in this leg set). Not one URL improved; the ACG PMC
HTML control that works from the VM is *blocked* from Colab, so Colab egress
is, if anything, trusted less than the VM's.

## Hypothesis verdict

Partly confirmed, with a twist: the walls are indeed egress-identity
driven (instant ~0.1 s challenge/403/503 responses, identical across
requests vs TLS-impersonating curl_cffi, and across seven browsers on the
VM) — but Colab's Google datacentre IP is not a cleaner identity, it's a
worse one. Datacentre-to-datacentre moves don't help; only a
residential/institutional egress (Peter's own browser/network, HA/HKU
access) or an official API route would change the outcome. Europe PMC's
fullTextXML 500 is server-side for this article (500 from both VM and
Colab), not an IP block.

## Implication for Peter's workflow

- Do not use Colab as a fetch leg for publisher OA guidelines — strictly
  worse than the VM (loses even PMC HTML).
- Legitimate machine routes from available infrastructure stay at 2/9
  (ACG via PMC HTML/Ovid, AASLD via Ovid from the VM). AGA/BSG/EASL/APASL
  bronze/hybrid OA full texts remain human-browser-only from here.
- Fallback extractor choice unchanged: Scrapling Fetcher / Lightpanda
  from the VM for listings and reachable pages; Europe PMC/PMC APIs for
  indexed full text; publisher PDFs via Peter's own browser when needed.

Raw log: `colab_run.log`; parsed metrics: `results.json`; harness:
`colab_oa_test.py`. Colab session stopped and verified; nothing kept
Colab-side.
