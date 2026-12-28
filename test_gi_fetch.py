#!/usr/bin/env python3
"""Offline unit tests: validation, blocker detection, leg order, matching."""
import unittest
import gi_fetch as g

FULL = "recommendation " + "word " * 3100 + " references"
SUMMARY = "word " * 700
STUB = "word " * 40

class TestValidate(unittest.TestCase):
    def test_full_text(self):
        self.assertEqual(g.validate(FULL), "full_text")
    def test_long_without_recommend_or_refs_is_summary(self):
        self.assertEqual(g.validate("word " * 4000), "summary")
    def test_summary(self):
        self.assertEqual(g.validate(SUMMARY), "summary")
    def test_stub(self):
        self.assertEqual(g.validate(STUB), "stub")
        self.assertEqual(g.validate(""), "stub")

class TestBlocker(unittest.TestCase):
    def test_403(self):
        self.assertEqual(g.detect_blocker(403, FULL), "http_403_blocked")
    def test_503_springer(self):
        self.assertEqual(g.detect_blocker(503, "abnormal network traffic"),
                         "http_503_blocked")
    def test_cloudflare_challenge(self):
        self.assertEqual(g.detect_blocker(200, "Just a moment... checking your browser"),
                         "bot_challenge")
    def test_elsevier_stub(self):
        self.assertEqual(g.detect_blocker(200, "linkinghub.elsevier.com"),
                         "elsevier_stub")
    def test_near_empty(self):
        self.assertEqual(g.detect_blocker(200, STUB), "near_empty_stub")
    def test_clean_page_no_blocker(self):
        self.assertIsNone(g.detect_blocker(200, FULL))

class TestLegOrder(unittest.TestCase):
    def test_default_order(self):
        self.assertEqual(g.leg_order({}),
                         ["reverse-api", "europepmc", "fetcher", "lightpanda"])
    def test_missing_legs_skipped(self):
        self.assertEqual(g.leg_order({"reverse-api": False, "lightpanda": False}),
                         ["europepmc", "fetcher"])

class TestMatch(unittest.TestCase):
    def test_topic_match(self):
        s = g.match_score("colonic strictures",
                          "ASGE guideline colonic strictures endoscopic")
        self.assertEqual(s, 1.0)
    def test_no_match(self):
        self.assertEqual(g.match_score("colonic strictures", "hepatitis B"), 0.0)
    def test_best_item_prefers_doi(self):
        items = [{"title": "peptic ulcer", "url": "x", "text": ""},
                 {"title": "other", "url": "10.1055/a-2863-8314", "text": ""}]
        it, s = g.best_item(items, "peptic ulcer bleeding", "10.1055/a-2863-8314")
        self.assertIn("a-2863-8314", it["url"])

class TestWrongGuidelineRegression(unittest.TestCase):
    """2026-12-26 benchmark v1 matched ESGE subepithelial-lesions PDF for
    peptic-ulcer query; topic-coverage gate must reject it."""
    def test_esge_wrong_slug_rejected(self):
        items = [{"title": "endoscopic management of subepithelial lesions esge guideline",
                  "url": "https://www.esge.com/endoscopic-management-of-subepithelial-lesions-esge-guideline",
                  "text": ""},
                 {"title": "endoscopic diagnosis management peptic ulcer bleeding update 2026",
                  "url": "https://www.esge.com/endoscopic-diagnosis-and-management-of-peptic-ulcer-bleeding-update-2026",
                  "text": ""}]
        it, s = g.best_item(items, "peptic ulcer bleeding ESGE", "",
                            "peptic ulcer bleeding")
        self.assertIn("peptic-ulcer", it["url"])
    def test_acg_policies_pdf_rejected_highlight_matched(self):
        items = [{"title": "ACG_Guideline_Development_Policies.pdf",
                  "url": "https://webfiles.gi.org/docs/ACG_Guideline_Development_Policies.pdf",
                  "text": ""},
                 {"title": "PreventiveCareCirrhosisGH.pdf",
                  "url": "https://gi.org/PreventiveCareCirrhosisGH.pdf", "text": ""}]
        it, s = g.best_item(items, "preventive care cirrhosis", "",
                            "preventive care cirrhosis")
        self.assertIn("PreventiveCareCirrhosis", it["url"])
    def test_easl_hbv_alias(self):
        items = [{"title": "cpg autoimmune hepatitis",
                  "url": "https://easl.eu/publication/cpg-autoimmune-hepatitis/", "text": ""},
                 {"title": "cpg hbv", "url": "https://easl.eu/publication/cpg-hbv/",
                  "text": ""}]
        it, s = g.best_item(items, "hepatitis B virus", "", "hepatitis B virus infection")
        self.assertIn("cpg-hbv", it["url"])
    def test_own_society_wins_tie_over_external_body(self):
        items = [{"title": "nice guideline on coeliac disease",
                  "url": "https://www.bsg.org.uk/clinical-resource/nice-guideline-on-coeliac-disease",
                  "text": ""},
                 {"title": "bsg guidelines adult coeliac disease",
                  "url": "https://www.bsg.org.uk/clinical-resource/bsg-guidelines-adult-coeliac-disease",
                  "text": ""}]
        it, s = g.best_item(items, "coeliac disease", "", "coeliac disease",
                            "bsg")
        self.assertIn("bsg-guidelines", it["url"])
    def test_no_match_returns_none(self):
        it, s = g.best_item([{"title": "hepatitis", "url": "x", "text": ""}],
                            "colonic strictures", "", "colonic strictures")
        self.assertIsNone(it)

class TestBsgPdfRanking(unittest.TestCase):
    """2026-12-26 evening: BSG pages put the site-wide Strategy PDF
    before the guideline PDF; topic-only fetch picked Strategy
    (2,163w summary) for cholangiocarcinoma. Ranking must fix it,
    with and without a DOI."""
    CANDS = [
        ("https://www.bsg.org.uk/getmedia/aaa/BSG-Strategy-Document-(September-2024).pdf",
         "Strategy"),
        ("https://www.bsg.org.uk/getmedia/bbb/British-Society-of-Gastroenterology-"
         "guidelines-for-the-diagnosis-and-management-of-cholangiocarcinoma.pdf?ext=.pdf",
         "Read the guideline"),
        ("https://gut.bmj.com/content/gutjnl/74/3/504.full.pdf",
         "guidelines for the diagnosis and management of cholangiocarcinoma"),
    ]
    def test_topic_only_picks_guideline_not_strategy(self):
        ranked = g.rank_pdf_candidates(self.CANDS, "cholangiocarcinoma", "",
                                       "cholangiocarcinoma")
        self.assertIn("cholangiocarcinoma.pdf", ranked[0][0])
        self.assertIn("getmedia", ranked[0][0])  # society copy over BMJ
    def test_coeliac_doi_filename_wins(self):
        cands = [self.CANDS[0],
                 ("https://www.bsg.org.uk/getmedia/ccc/gutjnl-2025-337747.pdf",
                  "Read the guideline PDF")]
        ranked = g.rank_pdf_candidates(
            cands, "adult coeliac disease", "10.1136/gutjnl-2025-337747",
            "adult coeliac disease")
        self.assertIn("337747", ranked[0][0])
    def test_strategy_only_page_yields_no_candidate(self):
        # BSG NICE coeliac page: Strategy was the only PDF and its words
        # were promoted to summary_only (2026-12-28)
        ranked = g.rank_pdf_candidates([self.CANDS[0]], "coeliac disease",
                                       "", "coeliac disease")
        self.assertEqual(ranked, [])
    def test_duplicates_removed(self):
        ranked = g.rank_pdf_candidates(self.CANDS + [self.CANDS[1]],
                                       "cholangiocarcinoma", "",
                                       "cholangiocarcinoma")
        # strategy PDF excluded outright, not merely ranked last
        self.assertEqual(len(ranked), 2)

class TestListingGrade(unittest.TestCase):
    def test_grades(self):
        self.assertEqual(g.grade_listing(20), "usable")
        self.assertEqual(g.grade_listing(3), "partial")
        self.assertEqual(g.grade_listing(0), "blank")
        self.assertEqual(g.grade_listing(0, 888), "usable")   # ECCO via Lightpanda
        self.assertEqual(g.grade_listing(0, 50), "blank")

class TestInferSociety(unittest.TestCase):
    def test_esge_from_title(self):
        self.assertEqual(g.infer_society(
            "Endoscopic diagnosis of peptic ulcer bleeding: ESGE Guideline"), "ESGE")
    def test_unknown(self):
        self.assertEqual(g.infer_society("Some other guideline"), "")

class TestHtmlToText(unittest.TestCase):
    def test_strips_script_and_tags(self):
        self.assertEqual(g.html_to_text("<p>Hi<script>x()</script> &amp; bye</p>"),
                         "Hi & bye")

class TestTopicOnlyDocType(unittest.TestCase):
    """2026-12-27 morning generalization: topic-only ACG ulcerative
    colitis matched a competency-questions page (not_found) and AASLD
    hepatocellular carcinoma returned a news article as summary_only,
    while the guideline page DOI was never harvested."""
    def test_news_rejected_guideline_page_wins(self):
        items = [{"title": "New Cases Of Hepatocellular Carcinoma Affecting "
                           "Americans In Rural Areas",
                  "url": "https://www.aasld.org/news/new-cases-hepatocellular-"
                         "carcinoma", "text": "word " * 690},
                 {"title": "Management of Hepatocellular Carcinoma",
                  "url": "https://www.aasld.org/practice-guidelines/"
                         "management-hepatocellular-carcinoma", "text": ""}]
        it, s = g.best_item(items, "hepatocellular carcinoma", "",
                            "hepatocellular carcinoma")
        self.assertIn("practice-guidelines", it["url"])
    def test_competency_questions_rejected(self):
        items = [{"title": "Competency Questions for Managing IBD: Moderate "
                           "to Severe Ulcerative Colitis",
                  "url": "https://gi.org/ibducforclinicians/questions/",
                  "text": ""}]
        it, s = g.best_item(items, "ulcerative colitis", "",
                            "ulcerative colitis")
        self.assertIsNone(it)
    def test_uc_alias_matches_highlight_filename(self):
        items = [{"title": "GuidelineHighlights\\UC-highlights-final.pdf",
                  "url": "https://webfiles.gi.org/GuidelineHighlights\\"
                         "UC-highlights-final.pdf", "text": ""},
                 {"title": "polyposis-highlights.pdf",
                  "url": "https://webfiles.gi.org/GuidelineHighlights/"
                         "polyposis-highlights.pdf", "text": ""}]
        it, s = g.best_item(items, "ulcerative colitis", "",
                            "ulcerative colitis")
        self.assertIn("UC-highlights", it["url"])
    def test_extract_dois_cleans_zero_width(self):
        self.assertEqual(
            g.extract_dois("doi 10.14309/ajg.0000000000003616\u200b end"),
            ["10.14309/ajg.0000000000003616"])
    def test_rank_doi_links_prefers_update_over_visual_brief(self):
        cands = [
            ("https://doi.org//10.1097/HEP.0000000000001010",
             "Visual Brief: Diagnosis and Management of Hepatocellular "
             "Carcinoma"),
            ("https://doi.org//10.1097/HEP.0000000000000466",
             "AASLD Practice Guidance on Prevention, Diagnosis, and "
             "Treatment of Hepatocellular Carcinoma"),
            ("https://doi.org//10.1097/HEP.0000000000001269",
             "Critical Update: AASLD Practice Guidance on Prevention, "
             "Diagnosis, and Treatment of Hepatocellular Carcinoma"),
            ("https://example.org/10.1000/unrelated", "Hepatitis B update"),
        ]
        ranked = g.rank_doi_links(cands, "hepatocellular carcinoma",
                                  "hepatocellular carcinoma")
        self.assertEqual(ranked[0][0], "10.1097/HEP.0000000000001269")
        self.assertNotIn("10.1000/unrelated", [d for d, _, _ in ranked])


class TestHepatitisLetterAndMatchedTitle(unittest.TestCase):
    """2026-12-28 generalization to the remaining societies: topic-only
    "hepatitis B" matched EASL Autoimmune Hepatitis (1.60) over cpg-hbv
    and WGO acute viral hepatitis / hepatitis C tied hepatitis B at 1.0,
    because the single-letter discriminator was dropped and hbv/hcv
    alias expansions were identical. AGA C. difficile returned the
    adults summary under the IBD title with no DOI harvested (the DOI
    is page text, not a link)."""
    def test_hepatitis_b_distinct_from_c_and_acute(self):
        items = [
            {"title": "management of acute viral hepatitis",
             "url": "https://www.worldgastroenterology.org/guidelines/"
                    "global-guidelines/management-of-acute-viral-hepatitis",
             "text": ""},
            {"title": "hepatitis c",
             "url": "https://www.worldgastroenterology.org/guidelines/"
                    "global-guidelines/hepatitis-c", "text": ""},
            {"title": "hepatitis b",
             "url": "https://www.worldgastroenterology.org/guidelines/"
                    "global-guidelines/hepatitis-b", "text": ""}]
        it, s = g.best_item(items, "hepatitis B", "", "hepatitis B")
        self.assertTrue(it["url"].endswith("hepatitis-b"))
    def test_easl_autoimmune_real_title_does_not_beat_hbv(self):
        items = [
            {"title": "New EASL Clinical Practice Guidelines on the "
                      "management of Autoimmune Hepatitis",
             "url": "https://easl.eu/easl-cpgs-autoimmune-hepatitis-2025/",
             "text": ""},
            {"title": "cpg hbv", "url": "https://easl.eu/publication/cpg-hbv/",
             "text": ""}]
        it, s = g.best_item(items, "hepatitis B", "", "hepatitis B")
        self.assertIn("cpg-hbv", it["url"])
    def test_autoimmune_alone_rejected_for_hepatitis_b(self):
        items = [{"title": "New EASL Clinical Practice Guidelines on the "
                           "management of Autoimmune Hepatitis",
                  "url": "https://easl.eu/easl-cpgs-autoimmune-hepatitis-2025/",
                  "text": ""}]
        it, s = g.best_item(items, "hepatitis B", "", "hepatitis B")
        self.assertIsNone(it)
    def test_hbv_hcv_token_sets_differ(self):
        self.assertNotEqual(g.tokens("hbv"), g.tokens("hcv"))
        self.assertEqual(g.match_score("hepatitis B", "hepatitis C"), 0.5)
    def test_matched_title_follows_best_partial(self):
        stub = [{"title": "Management of Clostridioides difficile "
                          "infection in IBD",
                 "url": "https://gastro.org/ibd/", "text": ""}]
        summary = [{"title": "Management of Clostridioides difficile "
                             "infection in adults",
                    "url": "https://gastro.org/adults/",
                    "text": "word " * 666}]
        calls = iter([stub, summary])
        orig_cli, orig_pdf, orig_harvest = (g.repo_cli, g.society_pdf,
                                            g.harvest_doi_from_page)
        g.repo_cli = lambda args: (next(calls), "")
        g.society_pdf = lambda *a, **k: ("", "", "", "")
        g.harvest_doi_from_page = lambda *a, **k: ""
        g.pause = lambda: None
        try:
            text, url, title, doi = g.leg_reverse_api(
                "aga", "Clostridioides difficile", "", "", [])
        finally:
            g.repo_cli, g.society_pdf = orig_cli, orig_pdf
            g.harvest_doi_from_page = orig_harvest
        self.assertIn("adults", title)
        self.assertTrue(url.endswith("/adults/"))
    def test_zero_text_match_fetches_matched_page(self):
        items = [{"title": "hepatitis b",
                  "url": "https://www.worldgastroenterology.org/guidelines/"
                         "global-guidelines/hepatitis-b", "text": ""}]
        calls = iter([[], items])
        orig = (g.repo_cli, g.society_pdf, g.harvest_doi_from_page,
                g.http_get, g.pause)
        g.repo_cli = lambda args: (next(calls), "")
        g.society_pdf = lambda *a, **k: ("", "", "", "")
        g.harvest_doi_from_page = lambda *a, **k: ""
        g.http_get = lambda url: (200, url, ("<p>" + "word " * 800
                                             + "</p>").encode())
        g.pause = lambda: None
        attempts = []
        try:
            text, url, title, doi = g.leg_reverse_api(
                "wgo", "hepatitis B", "", "", attempts)
        finally:
            (g.repo_cli, g.society_pdf, g.harvest_doi_from_page,
             g.http_get, g.pause) = orig
        self.assertEqual(title, "hepatitis b")
        page = [a for a in attempts if a["leg"] == "reverse-api:matched-page"]
        self.assertEqual(len(page), 1)
        self.assertEqual(page[0]["words"], 800)
    def test_harvest_single_text_doi(self):
        orig_get, orig_pause = g.http_get, g.pause
        g.http_get = lambda url: (200, url, b"<p>Cite: 10.1016/j.cgh.2026.05.007</p>")
        g.pause = lambda: None
        try:
            doi = g.harvest_doi_from_page(
                "https://gastro.org/adults/", "Clostridioides difficile",
                "Clostridioides difficile", [])
        finally:
            g.http_get, g.pause = orig_get, orig_pause
        self.assertEqual(doi, "10.1016/j.cgh.2026.05.007")
    def test_harvest_ambiguous_text_dois_skipped(self):
        orig_get, orig_pause = g.http_get, g.pause
        g.http_get = lambda url: (200, url, b"10.1000/aaa 10.1000/bbb")
        g.pause = lambda: None
        try:
            doi = g.harvest_doi_from_page("https://x.example/", "topic",
                                          "topic", [])
        finally:
            g.http_get, g.pause = orig_get, orig_pause
        self.assertEqual(doi, "")

if __name__ == "__main__":
    unittest.main(verbosity=2)
