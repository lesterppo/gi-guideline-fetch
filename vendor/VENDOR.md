# Vendored components

Made self-contained 2026-12-26. Nothing here is modified from upstream
except file selection; update by re-copying and re-running `doctor`,
unit tests, and the `test` benchmark.

## gi-societies-data-endpoints/

- Source: https://github.com/lesterppo/gi-societies-data-endpoints (Peter's repo)
- Commit: `0e886ea` (2026-12-25, "--full full-text retrieval …")
- Copied: `gi_societies.py`, `endpoints.json`, `README.md`
  (repo has no LICENSE file; tests/ not copied)
- Stdlib-only CLI over public society APIs. Unmodified.

## ../bin/lightpanda

- Lightpanda 1.0.11, AGPL-3.0, 75 MB binary
- SHA-256: `8734662871929c56651670a4ce382d5a08e8aa701db5cff333fff8296a1ec120`
  (no checksum was published with the release; hash recorded at
  download/test time 2026-12-26 and re-verified on copy)
- Telemetry: disabled by the tool via `LIGHTPANDA_DISABLE_TELEMETRY=true`
  on every invocation.

## ../.venv/

- Tool-local Python venv, only package installed: `curl_cffi 0.17.1`
  (plus pip/setuptools from venv creation)
- Recreate: `python3 -m venv .venv && .venv/bin/pip install curl_cffi`
- Used by the fetcher leg when curl_cffi is not importable in the
  running python; override with `GI_FETCH_VENV_PY`.

## ../targets.json

- Benchmark targets (9 guidelines + WGO listing) from the 2026-12-26
  browser test rounds. The `test` subcommand also embeds the same
  targets, so this file is reference/reuse, not a runtime dependency.

## ../docs/history/

- Markdown reports from the 2026-12-26 test rounds (blood-browser,
  alternative browsers ×2, Scrapling, Colab OA, reverse-API,
  combined pipeline). Raw outputs/binaries were not kept.
