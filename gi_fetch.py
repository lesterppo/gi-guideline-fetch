#!/usr/bin/env python3
"""Combined GI/hepatology guideline fetch tool.

Legs, in order (stop at first validated full text):
  1. reverse-api   society public APIs via lesterppo/gi-societies-data-endpoints
                   CLI + society-hosted PDF extraction (ESGE/BSG/ACG)
  2. europepmc     DOI -> Europe PMC -> PMC HTML / fullTextXML
  3. fetcher       curl_cffi (TLS impersonation) or urllib on the DOI URL
                   (this is the leg that reaches Ovid/LWW full text)
  4. lightpanda    headless browser; HTML mode for article/DOI URLs
                   (markdown mode on doi.org = Crossref 406 trap),
                   markdown mode for listing pages

No CAPTCHA solving, no credentials, legitimate public routes only.
Stdlib-first; optional legs are detected at runtime (see `doctor`).
"""
import argparse, html, json, os, re, shutil, subprocess, sys, tempfile
import time, urllib.parse, urllib.request

TOOL_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_REPO = os.path.join(TOOL_DIR, "vendor", "gi-societies-data-endpoints")
DEFAULT_LP = os.path.join(TOOL_DIR, "bin", "lightpanda")
DEFAULT_VENV_PY = os.path.join(TOOL_DIR, ".venv", "bin", "python")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
PAUSE = 1.0
TIMEOUT = 45

SOCIETY_LISTING_URL = {
    "ACG": "https://gi.org/guidelines/",
    "AGA": "https://gastro.org/clinical-guidance/",
    "BSG": "https://www.bsg.org.uk/clinical-resource/BSG-Guidelines-Adult-Coeliac-Disease",
    "EASL": "https://easl.eu/resources/clinical-practice-guidelines/",
    "AASLD": "https://www.aasld.org/practice-guidelines",
    "ASGE": "https://www.asge.org/home/resources/publications/guidelines",
    "ESGE": "https://www.esge.com/guidelines",
    "ECCO": "https://ecco-ibd.eu/publications/guidelines",
    "APASL": "https://www.apasl.info/journal.php",
    "WGO": "https://www.worldgastroenterology.org/guidelines/global-guidelines/hepatitis-b",
}
ALL_SOCIETIES = list(SOCIETY_LISTING_URL)

# 2026-12-26 benchmark targets (same 9 + WGO listing used in browser rounds)
TARGETS = [
    {"code": "ACG", "topic": "preventive care cirrhosis", "doi": "10.14309/ajg.0000000000004186",
     "title": "ACG Clinical Guideline: Preventive Care for Patients With Cirrhosis"},
    {"code": "AGA", "topic": "Clostridioides difficile infection", "doi": "10.1016/j.cgh.2026.05.007",
     "title": "AGA Clinical Practice Update on Management of Clostridioides difficile Infection in Adults"},
    {"code": "BSG", "topic": "adult coeliac disease", "doi": "10.1136/gutjnl-2025-337747",
     "title": "BSG guidelines on diagnosis and management of adult coeliac disease"},
    {"code": "EASL", "topic": "hepatitis B virus infection", "doi": "10.1016/j.jhep.2025.03.018",
     "title": "EASL Clinical Practice Guidelines on management of hepatitis B virus infection"},
    {"code": "AASLD", "topic": "primary biliary cholangitis", "doi": "10.1097/hep.0000000000001875",
     "title": "AASLD-AGA Clinical Practice Guideline on management of primary biliary cholangitis"},
    {"code": "ASGE", "topic": "colonic strictures", "doi": "",
     "title": "ASGE guideline on endoscopic management of benign and malignant colonic strictures",
     "url": "https://www.giejournal.org/article/S0016-5107(26)00210-5/fulltext"},
    {"code": "ESGE", "topic": "peptic ulcer bleeding", "doi": "10.1055/a-2863-8314",
     "title": "Endoscopic diagnosis and management of peptic ulcer bleeding: ESGE Guideline Update 2026"},
    {"code": "ECCO", "topic": "inflammatory bowel disease low middle income", "doi": "10.1093/ecco-jcc/jjaf125",
     "title": "ECCO consensus on management of inflammatory bowel disease in low- and middle-income countries"},
    {"code": "APASL", "topic": "chronic hepatitis B", "doi": "10.1007/s12072-026-11108-1",
     "title": "APASL clinical practice guidelines on management of chronic hepatitis B infection 2026 update"},
]

# ---------------- pure helpers (unit-tested) ----------------

def words(text):
    return len((text or "").split())

def validate(text):
    """full_text | summary | stub, per pipeline thresholds."""
    w = words(text)
    low = (text or "").lower()
    if w >= 3000 and ("recommend" in low or "references" in low):
        return "full_text"
    if w >= 300:
        return "summary"
    return "stub"

CHALLENGE_MARKERS = ("just a moment", "attention required", "verify you are human",
                     "cf-chl", "botchallenge", "checking your browser",
                     "abnormal network traffic", "are you a robot")

def detect_blocker(status, text):
    """Return blocker label or None. Challenges are recorded, never solved."""
    low = (text or "").lower()
    if status in (403, 401):
        return f"http_{status}_blocked"
    if status == 503:
        return "http_503_blocked"
    if status and status >= 400:
        return f"http_{status}"
    for m in CHALLENGE_MARKERS:
        if m in low:
            return "bot_challenge"
    if "linkinghub.elsevier" in low and words(text) < 100:
        return "elsevier_stub"
    if words(text) < 100:
        return "near_empty_stub"
    return None

def leg_order(available):
    """available: dict leg->bool. Returns ordered legs to attempt."""
    order = ["reverse-api", "europepmc", "fetcher", "lightpanda"]
    return [leg for leg in order if available.get(leg, True)]

STOP = set("the and for with management guideline guidelines clinical practice update "
           "diagnosis patients adults infection disease".split())

ALIASES = {"hbv": {"hepatitis"}, "hcv": {"hepatitis"}, "hav": {"hepatitis"},
           "hdv": {"hepatitis"}, "hev": {"hepatitis"},
           "uc": {"ulcerative", "colitis"}, "ibd": {"inflammatory", "bowel"},
           "hcc": {"hepatocellular", "carcinoma"},
           "pbc": {"primary", "biliary", "cholangitis"},
           "psc": {"primary", "sclerosing", "cholangitis"}}

def tokens(s):
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s or "")  # PreventiveCare -> Preventive Care
    # The discriminating letter in hepatitis B/C/D/E is a single character
    # and the length filter below would drop it, collapsing every viral
    # hepatitis (and hbv/hcv, whose alias expansions were identical) into
    # one token set: topic-only "hepatitis B" matched EASL Autoimmune
    # Hepatitis and WGO acute viral hepatitis at 1.0 (2026-12-28).
    # Normalise to the abbreviation so B and C stay distinct.
    s = re.sub(r"\bhepatitis\s*[- ]?\s*([a-e])\b",
               lambda m: f"hepatitis h{m.group(1).lower()}v", s, flags=re.I)
    s = re.sub(r"\bhepatitis\s+delta\b", "hepatitis hdv", s, flags=re.I)
    # keep short alias keys (uc, hcc...) despite the length filter: society
    # filenames use them (UC-highlights-final.pdf) where titles spell it out
    out = {t for t in re.findall(r"[a-z0-9]+", s.lower())
           if (len(t) > 2 or t in ALIASES) and t not in STOP}
    return out | set().union(*[ALIASES[t] for t in out if t in ALIASES]) if out & ALIASES.keys() else out

NON_GUIDELINE = re.compile(
    r"/news/|[-/]blog[-/]|competency|video[- ]of[- ]the[- ]week|press[- ]info|"
    r"\bposter\b|webinar|podcast|\bquiz\b|questions for|resources for clinicians|"
    r"featured[- ]science|annual[- ]meeting|^\s*[Pp]\d{3,}\b|^\s*oral\s+\d+\b",
    re.I)
GUIDELINE_PATH = re.compile(
    r"practice[- ]guidelines?|clinical[- ]guidance|/guidelines?/|guideline[- ]highlights?",
    re.I)

def doc_type_adjust(title, url):
    """Topic-token coverage saturates at 1.0 for any page naming the topic,
    so news/blog/competency pages tie with the guideline itself and win by
    list order. Penalise non-guideline doc types, prefer guideline paths."""
    hay = f"{title} {url}"
    adj = 0.0
    if NON_GUIDELINE.search(hay):
        adj -= 0.6
    if GUIDELINE_PATH.search(hay):
        adj += 0.3
    if re.search(r"\bguidelines?\b|\bguidance\b", title or "", re.I):
        adj += 0.2
    return adj

def is_non_guideline(url, title=""):
    return bool(NON_GUIDELINE.search(f"{title} {url}"))

DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"'<>\\]+")

def extract_dois(text):
    """DOIs in text/URLs, cleaned of trailing punctuation and the
    zero-width characters society PDFs embed after them."""
    out = []
    for d in DOI_RE.findall(text or ""):
        d = d.split("~")[0].strip(".,;:)\u200b\ufeff")
        if d and d not in out:
            out.append(d)
    return out

def rank_doi_links(cands, query, topic=""):
    """Rank (url, anchor_text) DOI links found on a guideline landing page.
    Pages link the current guideline beside older versions and visual
    briefs; rank by topic coverage of the anchor and guideline wording,
    preferring updates. Returns [(doi, url, anchor)] best first, only
    anchors covering >=2/3 of the topic."""
    scored = []
    for url, anchor in cands:
        dois = extract_dois(url)
        if not dois:
            continue
        s = 5.0 * match_score(topic or query, anchor)
        if match_score(topic or query, anchor) < 0.66:
            continue
        if re.search(r"guideline|guidance", anchor, re.I):
            s += 2.0
        if re.search(r"\bupdate\b|critical update", anchor, re.I):
            s += 1.0
        if re.search(r"visual brief|summary|highlight|consensus", anchor, re.I):
            s -= 3.0
        scored.append((s, dois[0], url, anchor))
    scored.sort(key=lambda x: x[0], reverse=True)
    seen, out = set(), []
    for _s, doi, url, anchor in scored:
        if doi.lower() not in seen:
            seen.add(doi.lower()); out.append((doi, url, anchor))
    return out

def match_score(query, candidate):
    """Overlap coefficient of distinctive tokens: |intersection| / min(|q|,|c|).
    Works for both short topics and full titles as query."""
    q, c = tokens(query), tokens(candidate)
    if not q or not c:
        return 0.0
    return len(q & c) / min(len(q), len(c))

def grade_listing(items, text_words=0):
    if items >= 5 or text_words >= 400:
        return "usable"
    if items >= 1 or text_words >= 100:
        return "partial"
    return "blank"

def html_to_text(raw):
    raw = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", raw or "")
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(raw)).strip()

def infer_society(title, journal=""):
    hay = f"{title} {journal}".upper()
    for code in ("ASGE", "ESGE", "AASLD", "EASL", "APASL", "ECCO", "ACG", "AGA", "BSG", "WGO"):
        if code in hay:
            return code
    return ""

# ---------------- config / doctor ----------------

def cfg():
    repo = os.environ.get("GI_ENDPOINTS_REPO", DEFAULT_REPO)
    lp = os.environ.get("LIGHTPANDA_BIN") or (DEFAULT_LP if os.path.exists(DEFAULT_LP)
                                              else shutil.which("lightpanda") or "")
    proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY") or ""
    return {"repo": repo, "repo_cli": os.path.join(repo, "gi_societies.py"),
            "lightpanda": lp, "proxy": proxy,
            "venv_py": os.environ.get("GI_FETCH_VENV_PY")
                       or os.environ.get("SCRAPLING_VENV_PY", DEFAULT_VENV_PY)}

def doctor():
    c = cfg()
    try:
        import curl_cffi  # noqa
        cc = "importable in current python"
    except Exception:
        cc = ("via tool .venv python" if os.path.exists(c["venv_py"])
              else "missing (urllib fallback)")
    try:
        import pypdf  # noqa
        pdf = "pypdf"
    except Exception:
        pdf = "pdftotext" if shutil.which("pdftotext") else "none (PDF bytes only)"
    return {
        "repo_cli": c["repo_cli"], "repo_ok": os.path.exists(c["repo_cli"]),
        "lightpanda": c["lightpanda"], "lightpanda_ok": bool(c["lightpanda"]) and os.path.exists(c["lightpanda"]),
        "curl_cffi": cc, "pdf_text": pdf,
        "proxy_env": "set (value not printed)" if c["proxy"] else "not set",
        "legs": leg_order({"reverse-api": os.path.exists(c["repo_cli"]),
                           "lightpanda": bool(c["lightpanda"]) and os.path.exists(c["lightpanda"])}),
    }

# ---------------- HTTP helpers ----------------

def http_get(url, timeout=TIMEOUT):
    """Returns (status, final_url, bytes). Fail-soft: status 0 on error."""
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.geturl(), r.read()
    except urllib.error.HTTPError as e:
        try:
            body = e.read()
        except Exception:
            body = b""
        return e.code, url, body
    except Exception as e:
        return 0, url, str(e).encode()

def pause():
    time.sleep(PAUSE)

def pdf_to_text(data):
    """Extract text from PDF bytes; temp file deleted. Returns (text, note)."""
    if not data.startswith(b"%PDF"):
        return "", "not_a_pdf"
    if shutil.which("pdftotext"):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(data); path = f.name
        try:
            out = subprocess.run(["pdftotext", "-layout", path, "-"],
                                 capture_output=True, timeout=120)
            return out.stdout.decode("utf-8", "replace"), "pdftotext"
        finally:
            os.unlink(path)
    try:
        import io
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in r.pages), "pypdf"
    except Exception:
        return "", f"pdf_bytes_only:{len(data)}"

def attempt(leg, url, status, text, note=""):
    verdict = validate(text)
    blocker = detect_blocker(status, text) if verdict != "full_text" else None
    return {"leg": leg, "url": url, "status": status, "words": words(text),
            "verdict": verdict, "blocker": blocker, "note": note}

# ---------------- leg 1: reverse-API society leg ----------------

def repo_cli(args, timeout=120):
    c = cfg()
    if not os.path.exists(c["repo_cli"]):
        return None, "repo_cli_missing"
    try:
        out = subprocess.run([sys.executable, c["repo_cli"]] + args,
                             capture_output=True, text=True, timeout=timeout)
        if out.returncode != 0:
            return None, f"repo_cli_exit_{out.returncode}: {out.stderr.strip()[:200]}"
        return json.loads(out.stdout), ""
    except Exception as e:
        return None, f"repo_cli_error: {e}"

def best_item(items, query, doi="", topic="", society=""):
    """Match on distinctive topic-token coverage of title/url (not body text,
    which caused wrong-guideline matches). Require >=2/3 topic coverage."""
    best, best_s, best_raw, best_doi = None, 0.0, 0.0, False
    for it in items or []:
        hay = f"{it.get('title','')} {it.get('url','')}".replace("\\", "/")
        raw = match_score(topic or query, hay)
        s = raw
        doi_hit = bool(doi and doi.lower()
                       in f"{hay} {it.get('text','')[:500]}".lower())
        if doi_hit:
            s += 2.0
        # tie-break: full title-query overlap (e.g. AGA adults vs IBD)
        s += 0.1 * match_score(query, hay)
        s += doc_type_adjust(it.get("title", ""), it.get("url", ""))
        # Own-society tie-break: society listings also carry other bodies'
        # guidelines (BSG lists the NICE coeliac guideline beside its own,
        # both scoring 1.30 for "coeliac disease", and list order picked
        # NICE -- 2026-12-28). A fetch for a society means its own
        # document when coverage ties.
        if society and society.lower() in tokens(it.get("title", "")):
            s += 0.15
        if s > best_s:
            best, best_s, best_raw, best_doi = it, s, raw, doi_hit
    # Gate on raw topic coverage, not the adjusted score: guideline
    # wording/path bonuses (+0.5) must not lift a half-matching wrong
    # document (Autoimmune Hepatitis for "hepatitis B") over the line.
    if best is not None and (best_s < 0.66
                             or (best_raw < 0.66 and not best_doi)):
        return None, best_s
    return best, best_s

def rank_pdf_candidates(cands, query, doi="", topic=""):
    """Rank (url, anchor_text) PDF candidates found on a society page.

    Society pages carry site-wide PDFs (e.g. BSG's Strategy Document in
    the header) ahead of the guideline PDF, so first-link order is wrong:
    rank by DOI suffix, topic-token coverage of filename+anchor, and
    guideline wording; penalise strategy/policy documents and prefer
    society-hosted (getmedia) over publisher-hosted copies."""
    def score(cand):
        url, anchor = cand
        hay = f"{urllib.parse.unquote(url)} {anchor}"
        s = 5.0 * match_score(topic or query, hay)
        if doi and doi.split("/")[-1].lower() in url.lower():
            s += 10.0
        if "guideline" in hay.lower():
            s += 2.0
        if re.search(r"strategy|policy|policies|annual[- ]report", hay, re.I):
            s -= 5.0
        if "getmedia" in url.lower():
            s += 1.0
        return s
    seen, uniq = set(), []
    for cand in cands:
        # Corporate site-wide PDFs are never the guideline, and merely
        # ranking them last is not enough: on a page with no guideline
        # PDF (BSG's NICE coeliac page) the Strategy Document was the
        # only candidate, got downloaded, and its 2,163 words were
        # promoted to the result as summary_only (2026-12-28).
        if re.search(r"strategy|policies|annual[- ]report",
                     f"{urllib.parse.unquote(cand[0])} {cand[1]}", re.I):
            continue
        if cand[0] not in seen:
            seen.add(cand[0]); uniq.append(cand)
    return sorted(uniq, key=score, reverse=True)

def society_pdf(society, query, doi, attempts, topic=""):
    """Society-hosted PDF extraction the repo CLI lacks (ESGE/BSG/ACG).
    Returns (text, url, harvested_doi, matched_title): text only when validated full
    text; a highlight/summary PDF still yields its citation DOI so the
    Europe PMC / fetcher legs can run in topic-only mode."""
    soc = society.upper()
    if soc == "ESGE":
        # repo CLI link extraction misses some slugs; scan raw page-JSON too
        slug, matched_title = "", ""
        status, _, body = http_get("https://www.esge.com/api/live/pages/guidelines")
        pause()
        if status != 200:
            status, _, body = http_get("https://www.esge.com/api/live/pages/guidelines")
            pause()
        raw = body.decode("utf-8", "replace")
        slugs = set(re.findall(r"[a-z0-9]+(?:-[a-z0-9]+){2,}", raw))
        cands = [{"title": s.replace("-", " "), "url": f"https://www.esge.com/{s}",
                  "text": ""} for s in slugs]
        it, s = best_item(cands, query, doi, topic, soc)
        if it:
            slug = it["url"].rstrip("/").split("/")[-1]
            matched_title = it.get("title", "")
        if not slug:
            items, err = repo_cli(["guidelines", "--society", "esge", "-n", "50", "--json"])
            pause()
            it, s = best_item(items, query, doi, topic, soc)
            if not it:
                attempts.append(attempt("reverse-api:esge-pdf", "", 0, "", "no_listing_match"))
                return "", "", "", ""
            slug = it["url"].rstrip("/").split("/")[-1]
            matched_title = it.get("title", "")
        api = f"https://www.esge.com/api/live/pages/{slug}"
        status, _, body = http_get(api); pause()
        if status != 200:  # IncompleteRead seen once; one retry
            status, _, body = http_get(api); pause()
        pdfs = re.findall(r"https://www\.esge\.com/assets/downloads/pdfs/guidelines/[^\s\"'\\]+\.pdf",
                          body.decode("utf-8", "replace"))
        if doi:  # prefer PDF whose name carries the DOI suffix, e.g. a-2863-8314
            suffix = doi.split("/")[-1]
            pdfs.sort(key=lambda u: suffix not in u)
        if not pdfs:
            attempts.append(attempt("reverse-api:esge-pdf", api, status, "", "no_pdf_in_page_json"))
            return "", "", "", matched_title
        text, url = download_pdf(pdfs[0], "reverse-api:esge-pdf", attempts)
        return (text if validate(text) == "full_text" else ""), url, "", matched_title
    if soc == "BSG":
        items, err = repo_cli(["guidelines", "--society", "bsg", "-n", "100", "--json"])
        pause()
        it, s = best_item(items, query, doi, topic, soc)
        if not it:
            attempts.append(attempt("reverse-api:bsg-pdf", "", 0, "", "no_listing_match"))
            return "", "", "", ""
        status, _, body = http_get(it["url"]); pause()
        raw = body.decode("utf-8", "replace")
        cands = [(urllib.parse.urljoin(it["url"], html.unescape(u)),
                  html_to_text(a))
                 for u, a in re.findall(
                     r'href="([^"]*(?:getmedia|\.pdf)[^"]*)"[^>]*>(.*?)</a>',
                     raw, re.I | re.S)]
        cands = [c for c in cands
                 if ".pdf" in c[0].lower() or "getmedia" in c[0].lower()]
        if not cands:
            attempts.append(attempt("reverse-api:bsg-pdf", it["url"], status, "", "no_pdf_on_page"))
            return "", "", "", it.get("title", "")
        # Ranked, not page order: the header Strategy PDF precedes the
        # guideline PDF on every BSG page. Try until validated full text.
        text, url = "", ""
        for cand_url, _anchor in rank_pdf_candidates(cands, query, doi, topic)[:3]:
            text, url = download_pdf(cand_url, "reverse-api:bsg-pdf", attempts)
            if validate(text) == "full_text":
                return text, url, "", it.get("title", "")
        return "", url, "", it.get("title", "")
    if soc == "ACG":
        items, err = repo_cli(["guidelines", "--society", "acg", "-n", "50", "--json"])
        pause()
        it, s = best_item(items, query, doi, topic, soc)
        if not it:
            attempts.append(attempt("reverse-api:acg-pdf", "", 0, "", "no_listing_match"))
            return "", "", "", ""
        text, url = download_pdf(it["url"], "reverse-api:acg-pdf", attempts)
        if text and words(text) < 1000 and attempts:
            attempts[-1]["note"] = (attempts[-1]["note"] + " highlight_not_full_text").strip()
        harvested = extract_dois(text)
        return (text if validate(text) == "full_text" else ""), url, \
            (harvested[0] if harvested else ""), it.get("title", "")
    if soc == "EASL":
        items, err = repo_cli(["guidelines", "--society", "easl", "-n", "20", "--json"])
        pause()
        it, s = best_item(items, query, doi, topic, soc)
        if it:
            status, final, body = http_get(it["url"]); pause()
            text = html_to_text(body.decode("utf-8", "replace"))
            attempts.append(attempt("reverse-api:easl-cpg", final, status, text,
                                    "landing_page_no_society_pdf"))
            return (text if validate(text) == "full_text" else ""), final, "", it.get("title", "")
        attempts.append(attempt("reverse-api:easl-cpg", "", 0, "", "no_listing_match"))
    return "", "", "", ""

def download_pdf(url, leg, attempts):
    url = (url or "").replace("\\", "/")  # ACG listing has backslash paths
    status, final, data = http_get(url); pause()
    text, note = pdf_to_text(data) if status == 200 else ("", f"http_{status}")
    a = attempt(leg, final, status, text, note)
    a["bytes"] = len(data)
    attempts.append(a)
    return text, final  # caller decides; summary text may carry a DOI

def harvest_doi_from_page(url, query, topic, attempts):
    """Topic-only mode: a matched guideline landing page (AASLD stub,
    37 words) links the journal DOI; harvesting it lets the Europe PMC
    and fetcher legs run instead of dying on no_doi/no_url."""
    if not url or url.lower().endswith(".pdf"):
        return ""
    status, final, body = http_get(url.replace("\\", "/")); pause()
    if status != 200:
        return ""
    raw = body.decode("utf-8", "replace")
    cands = [(urllib.parse.urljoin(final, html.unescape(u)), html_to_text(a))
             for u, a in re.findall(r'href="([^"]+)"[^>]*>(.*?)</a>',
                                    raw, re.I | re.S)]
    ranked = rank_doi_links(cands, query, topic)
    if ranked:
        doi, link, anchor = ranked[0]
        attempts.append(attempt("reverse-api:doi-harvest", link, 200, "",
                                f"doi={doi} anchor={anchor[:80]}"))
        return doi
    # Some society pages print the citation DOI as text, not a link
    # (AGA C. difficile adults page, 2026-12-28: legs died on no_doi).
    # Take it only when the page carries exactly one distinct DOI;
    # the caller still validates it against the topic via Europe PMC.
    dois = extract_dois(raw)
    if len(dois) == 1:
        attempts.append(attempt("reverse-api:doi-harvest", final, 200, "",
                                f"doi={dois[0]} source=page_text"))
        return dois[0]
    return ""

def leg_reverse_api(society, topic, title, doi, attempts):
    """Returns (text, url, title, harvested_doi)."""
    soc = society.lower()
    query = f"{topic} {title}"
    matched_url, matched_title, matched_words = "", "", -1
    # search first (ASGE sole-hit), then guidelines list (AGA target lives there)
    for cmd in (["search", topic, "--society", soc, "-n", "10", "--full", "--json"],
                ["guidelines", "--society", soc, "-n", "50", "--full", "--json"]):
        items, err = repo_cli(cmd); pause()
        if err:
            attempts.append(attempt("reverse-api", "", 0, "", err))
            continue
        it, s = best_item(items, query, doi, topic, soc)
        if it:
            text = it.get("text", "")
            a = attempt("reverse-api", it.get("url", ""), 200, text,
                        f"match={s:.2f} title={it.get('title','')[:80]}")
            attempts.append(a)
            if a["verdict"] == "full_text":
                return text, it.get("url", ""), it.get("title", ""), ""
            # Keep the best partial seen, not the first: AGA search leg
            # matched the C. difficile-in-IBD stub (0 words) before the
            # guidelines leg found the adults summary (666 words), and
            # the result carried the IBD title + harvested from the
            # wrong page (2026-12-28).
            if (a["words"] > matched_words
                    and not is_non_guideline(it.get("url", ""),
                                             it.get("title", ""))):
                matched_url = it.get("url", "")
                matched_title = it.get("title", "")
                matched_words = a["words"]
        else:
            attempts.append(attempt("reverse-api", "", 200, "",
                                    f"no_match cmd={cmd[0]} items={len(items or [])}"))
    text, url, harvested, pdf_title = society_pdf(society, query, doi, attempts, topic)
    if text:
        # Topic-only ESGE full text came back with an empty title: the
        # match happens inside society_pdf's slug scan, invisible to the
        # listing legs above (2026-12-28).
        return text, url, title or pdf_title or matched_title, harvested
    if matched_url and matched_words == 0 \
            and not matched_url.lower().endswith(".pdf") \
            and not any(a["url"] == matched_url and a["words"] > 0
                        for a in attempts):
        # Some society listings carry no body text in the CLI at all
        # (WGO: every item text=""), so a correct match yielded
        # not_found/0 words while the matched page itself holds a
        # 1,735-word summary (2026-12-28). Fetch the matched page.
        status, final, body = http_get(matched_url.replace("\\", "/")); pause()
        if status == 200:
            page_text = html_to_text(body.decode("utf-8", "replace"))
            attempts.append(attempt("reverse-api:matched-page", final,
                                    status, page_text,
                                    f"title={matched_title[:80]}"))
            if validate(page_text) == "full_text":
                return page_text, final, matched_title, harvested
    if not doi and not harvested:
        harvested = harvest_doi_from_page(matched_url, query, topic, attempts)
    return "", matched_url, matched_title, harvested

# ---------------- leg 2: Europe PMC / PMC ----------------

def europepmc_lookup(doi):
    q = urllib.parse.quote(f'DOI:"{doi}"')
    status, _, body = http_get(
        f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={q}"
        "&format=json&resultType=core&pageSize=1")
    pause()
    if status != 200:
        return {}
    try:
        res = json.loads(body).get("resultList", {}).get("result") or []
        return res[0] if res else {}
    except Exception:
        return {}

def leg_europepmc(doi, attempts, meta=None):
    if not doi:
        attempts.append(attempt("europepmc", "", 0, "", "no_doi"))
        return "", ""
    meta = meta if meta is not None else europepmc_lookup(doi)
    pmcid = meta.get("pmcid")
    if not pmcid:
        attempts.append(attempt("europepmc", "", 200, "",
                                f"no_pmcid isOpenAccess={meta.get('isOpenAccess')}"))
        return "", ""
    url = f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/"
    status, final, body = http_get(url); pause()
    text = html_to_text(body.decode("utf-8", "replace"))
    a = attempt("europepmc:pmc-html", final, status, text)
    attempts.append(a)
    if a["verdict"] == "full_text":
        return text, final
    xml_url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
    status, final, body = http_get(xml_url); pause()
    text = html_to_text(body.decode("utf-8", "replace")) if status == 200 else ""
    a = attempt("europepmc:fulltextxml", final, status, text)
    attempts.append(a)
    if a["verdict"] == "full_text":
        return text, final
    return "", ""

# ---------------- leg 3: fetcher (curl_cffi / urllib) ----------------

def curl_cffi_get(url):
    """Returns (status, final_url, text, via). Uses venv python if needed."""
    try:
        from curl_cffi import requests as cr
        r = cr.get(url, impersonate="chrome", timeout=TIMEOUT,
                   headers={"User-Agent": UA["User-Agent"]})
        return r.status_code, str(r.url), r.text, "curl_cffi"
    except ImportError:
        pass
    except Exception as e:
        return 0, url, str(e), "curl_cffi"
    c = cfg()
    if os.path.exists(c["venv_py"]):
        helper = (
            "import sys,json\n"
            "from curl_cffi import requests as cr\n"
            "url,out=sys.argv[1],sys.argv[2]\n"
            "try:\n"
            " r=cr.get(url,impersonate='chrome',timeout=45)\n"
            " open(out,'w',encoding='utf-8').write(r.text)\n"
            " print(json.dumps({'status':r.status_code,'url':str(r.url)}))\n"
            "except Exception as e:\n"
            " open(out,'w').write(str(e)); print(json.dumps({'status':0,'url':url}))\n")
        with tempfile.NamedTemporaryFile(suffix=".html", delete=False) as f:
            tmp = f.name
        try:
            out = subprocess.run([c["venv_py"], "-c", helper, url, tmp],
                                 capture_output=True, text=True, timeout=TIMEOUT + 30)
            meta = json.loads(out.stdout.strip().splitlines()[-1])
            text = open(tmp, encoding="utf-8", errors="replace").read()
            return meta["status"], meta["url"], text, "curl_cffi(venv)"
        except Exception as e:
            return 0, url, str(e), "curl_cffi(venv)"
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
    status, final, body = http_get(url)
    return status, final, body.decode("utf-8", "replace"), "urllib"

def leg_fetcher(url, attempts):
    if not url:
        attempts.append(attempt("fetcher", "", 0, "", "no_url"))
        return "", ""
    status, final, raw, via = curl_cffi_get(url); pause()
    text = html_to_text(raw)
    a = attempt("fetcher", final, status, text, via)
    attempts.append(a)
    if a["verdict"] == "full_text":
        return text, final
    return "", ""

# ---------------- leg 4: Lightpanda ----------------

def lightpanda_fetch(url, mode):
    c = cfg()
    if not c["lightpanda"] or not os.path.exists(c["lightpanda"]):
        return 0, "", "lightpanda_missing"
    cmd = [c["lightpanda"], "fetch", "--dump", mode, "--json",
           "--wait-ms", "15000", "--terminate-ms", "45000"]
    if c["proxy"]:
        cmd += ["--http-proxy", c["proxy"]]
    cmd.append(url)
    env = dict(os.environ, LIGHTPANDA_DISABLE_TELEMETRY="true")
    try:
        out = subprocess.run(cmd, capture_output=True, text=True,
                             timeout=TIMEOUT + 30, env=env)
        data = json.loads(out.stdout)
        if isinstance(data, dict) and "results" in data:
            data = data["results"][0]
        return data.get("http_status") or 0, data.get("content") or "", \
            (data.get("error") or "")
    except Exception as e:
        return 0, "", f"lightpanda_error: {e}"

def leg_lightpanda(url, attempts):
    if not url:
        attempts.append(attempt("lightpanda", "", 0, "", "no_url"))
        return "", ""
    # HTML mode for article/DOI URLs — markdown negotiates Crossref 406
    status, content, err = lightpanda_fetch(url, "html"); pause()
    text = html_to_text(content)
    a = attempt("lightpanda", url, status, text, err or "html_mode")
    attempts.append(a)
    if a["verdict"] == "full_text":
        return text, url
    return "", ""

# ---------------- pipeline ----------------

def fetch_guideline(society="", topic="", doi="", title="", url=""):
    attempts = []
    meta = {}
    if doi and (not society or not title):
        meta = europepmc_lookup(doi)
        title = title or meta.get("title", "")
        society = society or infer_society(title, (meta.get("journalInfo") or {})
                                           .get("journal", {}).get("title", ""))
        topic = topic or title
    if not url and doi:
        url = f"https://doi.org/{doi}"
    result = {"society": society.upper(), "title": title, "doi": doi,
              "verdict": "not_found", "leg": None, "words": 0, "url": url,
              "attempts": attempts}
    legs = leg_order(doctor_legs())
    text = ""
    for leg in legs:
        if leg == "reverse-api" and society:
            text, u, t, harvested = leg_reverse_api(
                society, topic or title, title, doi, attempts)
            if t:
                result["title"] = result["title"] or t
            if harvested and not doi:
                # Topic-only: a harvested DOI unlocks the Europe PMC and
                # fetcher legs, but society pages/PDFs print wrong DOIs
                # (ACG's UC highlight PDF cites the perioperative-cirrhosis
                # guideline, 2026-12-27) — validate it against the topic
                # via Europe PMC title before trusting it.
                meta = europepmc_lookup(harvested)
                mtitle = meta.get("title", "")
                if mtitle and match_score(topic or title, mtitle) < 0.66:
                    attempts.append(attempt(
                        "reverse-api:doi-harvest", "", 200, "",
                        f"rejected doi={harvested} title_mismatch: "
                        f"{mtitle[:80]}"))
                else:
                    doi = harvested
                    url = f"https://doi.org/{doi}"
                    result["doi"] = doi
                    if mtitle:
                        result["title"] = mtitle
        elif leg == "europepmc":
            text, u = leg_europepmc(doi, attempts, meta or None)
        elif leg == "fetcher":
            text, u = leg_fetcher(url, attempts)
        elif leg == "lightpanda":
            text, u = leg_lightpanda(url, attempts)
        else:
            continue
        if text and validate(text) == "full_text":
            result.update(verdict="full_text", leg=leg, words=words(text), url=u)
            result["_text"] = text
            return result
    # no full text: report best partial seen, but never a news/blog/
    # competency page that merely names the topic (AASLD HCC returned a
    # 690-word news article as summary_only, 2026-12-27)
    partials = [a for a in attempts if not is_non_guideline(a["url"])]
    best = max(partials, key=lambda a: a["words"], default=None)
    if best and best["words"] >= 300:
        result.update(verdict="summary_only", leg=best["leg"], words=best["words"],
                      url=best["url"] or url)
    elif best:
        result.update(words=best["words"])
    return result

def doctor_legs():
    c = cfg()
    return {"reverse-api": os.path.exists(c["repo_cli"]),
            "lightpanda": bool(c["lightpanda"]) and os.path.exists(c["lightpanda"])}

def listings(societies):
    out = []
    for soc in societies:
        soc = soc.upper()
        items, err = repo_cli(["guidelines", "--society", soc.lower(),
                               "-n", "20", "--json"]); pause()
        n = len(items or [])
        grade = grade_listing(n)
        row = {"society": soc, "api_items": n, "grade": grade, "leg": "reverse-api",
               "note": err or ""}
        if grade != "usable":
            status, content, lerr = lightpanda_fetch(SOCIETY_LISTING_URL[soc], "markdown")
            pause()
            w = words(content)
            g2 = grade_listing(0, w)
            row.update(lightpanda_words=w, lightpanda_status=status)
            if g2 == "usable" or (g2 == "partial" and grade == "blank"):
                row.update(grade=g2, leg="lightpanda")
        out.append(row)
    return out

# ---------------- CLI ----------------

def main(argv=None):
    ap = argparse.ArgumentParser(prog="gi_fetch.py",
                                 description="Combined GI/hepatology guideline fetch pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch"); f.add_argument("--society", default="")
    f.add_argument("--topic", default=""); f.add_argument("--doi", default="")
    f.add_argument("--title", default=""); f.add_argument("--url", default="")
    f.add_argument("--out", default="", help="save extracted full text to FILE")
    l = sub.add_parser("listings"); l.add_argument("--society", default="all")
    sub.add_parser("doctor")
    t = sub.add_parser("test"); t.add_argument("--json-out", default="")
    args = ap.parse_args(argv)

    if args.cmd == "doctor":
        print(json.dumps(doctor(), indent=2)); return 0
    if args.cmd == "fetch":
        r = fetch_guideline(args.society, args.topic, args.doi, args.title, args.url)
        text = r.pop("_text", "")
        if args.out and text:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(text)
            r["saved_to"] = args.out
        print(json.dumps(r, indent=2))
        return 0 if r["verdict"] == "full_text" else 1
    if args.cmd == "listings":
        socs = ALL_SOCIETIES if args.society == "all" else \
            [s.strip() for s in args.society.split(",") if s.strip()]
        rows = listings(socs)
        for r in rows:
            print(f"{r['society']:6} {r['grade']:8} leg={r['leg']:12} "
                  f"api_items={r['api_items']}"
                  + (f" lp_words={r['lightpanda_words']}" if "lightpanda_words" in r else ""))
        usable = sum(1 for r in rows if r["grade"] == "usable")
        print(f"listings usable {usable}/{len(rows)}")
        return 0
    if args.cmd == "test":
        t0 = time.time()
        rows = []
        for tgt in TARGETS:
            r = fetch_guideline(tgt["code"], tgt["topic"], tgt["doi"],
                                tgt["title"], tgt.get("url", ""))
            r.pop("_text", "")
            rows.append(r)
            print(f"{r['society']:6} {r['verdict']:12} leg={str(r['leg']):12} "
                  f"words={r['words']}")
        lrows = listings(ALL_SOCIETIES)
        for r in lrows:
            print(f"listing {r['society']:6} {r['grade']:8} leg={r['leg']}")
        full = sum(1 for r in rows if r["verdict"] == "full_text")
        usable = sum(1 for r in lrows if r["grade"] == "usable")
        elapsed = round(time.time() - t0, 1)
        print(f"FULL TEXT {full}/9  LISTINGS usable {usable}/10  ({elapsed}s)")
        if args.json_out:
            with open(args.json_out, "w") as fh:
                json.dump({"full_text": rows, "listings": lrows,
                           "score": {"full_text": full, "listings_usable": usable},
                           "elapsed_s": elapsed}, fh, indent=2)
        return 0
    return 2

if __name__ == "__main__":
    sys.exit(main())
