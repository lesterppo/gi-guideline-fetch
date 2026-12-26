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
    def test_duplicates_removed(self):
        ranked = g.rank_pdf_candidates(self.CANDS + [self.CANDS[1]],
                                       "cholangiocarcinoma", "",
                                       "cholangiocarcinoma")
        self.assertEqual(len(ranked), 3)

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

if __name__ == "__main__":
    unittest.main(verbosity=2)
