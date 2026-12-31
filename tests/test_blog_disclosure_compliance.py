"""2026-12-31 Coupang Partners disclosure + AI virtual person rules (no live calls)."""
from __future__ import annotations

import importlib.util
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BB = (ROOT / "frontend/nexus-blog-blocks.js").read_text(encoding="utf-8")
NBP = (ROOT / "frontend/naver-blog-package.js").read_text(encoding="utf-8")
AP = (ROOT / "frontend/approval-preview.js").read_text(encoding="utf-8")
RULES_DOC = (ROOT / "docs/BLOG_AFFILIATE_AI_DISCLOSURE_RULES.md").read_text(encoding="utf-8")
HANDOFF = (ROOT / "docs/handoff/handoff_claude_2026-12-27.md").read_text(encoding="utf-8")

DISCLOSURE = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
AI_NOTICE = "광고, 인공지능(AI)을 기반으로 생성된 가상인물이 포함된 게시물입니다."
AI_LABEL = "광고, 가상 인물"


def _poster():
    spec = importlib.util.spec_from_file_location(
        "poster_compliance", ROOT / "scripts/naver_blog_auto_poster.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["poster_compliance"] = module
    spec.loader.exec_module(module)
    return module


class FrontendRuleSourceContractTests(unittest.TestCase):
    def test_exact_copy_and_style_in_all_three_frontend_modules(self):
        for name, source in (("nexus-blog-blocks", BB), ("naver-blog-package", NBP), ("approval-preview", AP)):
            self.assertIn(DISCLOSURE, source, f"{name}: Coupang disclosure copy")
            self.assertIn(AI_NOTICE, source, f"{name}: AI virtual person notice copy")
            self.assertIn(AI_LABEL, source, f"{name}: AI virtual person image label")
            self.assertIn("color:#C0392B;font-size:19px;font-weight:bold;", source,
                          f"{name}: top disclosure style")
        self.assertNotIn("이 포스팅은 쿠팡 파트너스", BB + NBP + AP)

    def test_rules_doc_and_handoff_record_today(self):
        for phrase in (DISCLOSURE, AI_NOTICE, AI_LABEL, "2026-11-26", "의약품", "긴 대시"):
            self.assertIn(phrase, RULES_DOC)
        for phrase in ("26/26", "AI 가상인물 4편", "5/5", "티스토리 쿠팡 3종", "긴 대시"):
            self.assertIn(phrase, HANDOFF)
        self.assertIn("BLOG_AFFILIATE_AI_DISCLOSURE_RULES.md", HANDOFF)

    def test_block_editor_hoists_and_gates(self):
        self.assertIn("function orderedForRender(blocks)", BB)
        self.assertIn('key: "ai_person"', BB)
        self.assertIn("orderedForRender(blocks).map(", BB)
        self.assertIn("orderedForRender(blocks).forEach(", BB)
        self.assertIn("data-ai-virtual-person-label", BB)
        self.assertIn("data-ai-virtual-person-notice", BB)

    def test_naver_package_exports_ai_notice_and_labels(self):
        self.assertIn("ai-virtual-person-notice", NBP)
        self.assertIn("ai-virtual-person-label", NBP)
        self.assertIn("function isAiVirtualPersonImage(", NBP)
        self.assertIn("hasConditionalAffiliateWording", NBP)
        self.assertNotIn(" — ", re.sub(r"/[^/\n]*/", "", NBP))  # no em dash in generated copy

    def test_approval_preview_shows_top_notice_and_label(self):
        self.assertIn("data-ap-ai-virtual-person-notice", AP)
        self.assertIn("data-ap-ai-virtual-person-label", AP)
        self.assertIn("function aiVirtualPersonContent(", AP)


class PosterComplianceGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.poster = _poster()

    def test_constants_match_spec(self):
        self.assertEqual(self.poster.COUPANG_DISCLOSURE, DISCLOSURE)
        self.assertEqual(self.poster.AI_VIRTUAL_PERSON_NOTICE, AI_NOTICE)
        self.assertEqual(self.poster.AI_VIRTUAL_PERSON_LABEL, AI_LABEL)

    def test_compliant_naver_package_html_passes(self):
        html = (
            '<article class="naver-blog-post">'
            '<h1>가습기 추천</h1>'
            f'<p class="affiliate-disclosure" data-placement="top" style="color:#C0392B;font-size:19px;font-weight:bold;">{DISCLOSURE}</p>'
            f'<p class="ai-virtual-person-notice" data-ai-virtual-person-notice>{AI_NOTICE}</p>'
            '<p class="summary">요약</p><section><h2>들어가며</h2>'
            '<figure class="ai-virtual-person-image" style="position:relative;">'
            f'<span class="ai-virtual-person-label">{AI_LABEL}</span>'
            '<img src="https://cdn.example/model.png" alt="광고, 가상 인물 · 모델"></figure>'
            '<a href="https://link.coupang.com/a/abc">최저가 확인</a></section></article>'
        )
        self.assertEqual(self.poster.blog_compliance_issues(html=html, ai_virtual_person=True), [])

    def test_compliant_block_editor_html_passes(self):
        html = (
            '<div class="nexus-jtrends-post" style="font-size:16.5px">'
            f'<p data-coupang-disclosure style="color:#C0392B;font-size:19px;font-weight:bold;">{DISCLOSURE}</p>'
            f'<div data-ai-virtual-person-notice>{AI_NOTICE}</div>'
            '<figure style="position:relative;"><span class="ai-virtual-person-label">광고, 가상 인물</span>'
            '<img src="https://cdn.example/model.png" alt="광고, 가상 인물 · 시착"></figure>'
            '<a href="https://link.coupang.com/a/abc" rel="noopener sponsored">최저가 확인</a></div>'
        )
        self.assertEqual(self.poster.blog_compliance_issues(html=html, ai_virtual_person=True), [])

    def test_missing_disclosure_and_ai_notice_are_blocked(self):
        html = '<article><h1>제목</h1><figure><img src="https://cdn.example/model.png"></figure><a href="https://link.coupang.com/a/x">CTA</a></article>'
        issues = self.poster.blog_compliance_issues(html=html, ai_virtual_person=True)
        self.assertIn("missing_coupang_disclosure", issues)
        self.assertIn("coupang_disclosure_not_at_top", issues)
        self.assertIn("missing_ai_virtual_person_notice", issues)
        self.assertIn("missing_ai_virtual_person_image_label", issues)

    def test_disclosure_after_image_or_conditional_wording_is_blocked(self):
        html = (
            '<article><h1>제목</h1><figure><img src="https://cdn.example/a.png"></figure>'
            f'<p class="affiliate-disclosure" data-placement="top">{DISCLOSURE}</p>'
            '<a href="https://link.coupang.com/a/x">CTA</a></article>'
        )
        issues = self.poster.blog_compliance_issues(html=html)
        self.assertEqual(issues, ["coupang_disclosure_not_at_top"])

        bad = (
            '<article><h1>제목</h1>'
            '<p class="affiliate-disclosure">이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 받을 수 있습니다.</p>'
            '<a href="https://link.coupang.com/a/x">CTA</a></article>'
        )
        issues = self.poster.blog_compliance_issues(html=bad)
        self.assertIn("missing_coupang_disclosure", issues)
        self.assertIn("conditional_affiliate_wording", issues)

    def test_ai_notice_after_first_image_is_blocked(self):
        html = (
            '<article><h1>제목</h1>'
            f'<p class="affiliate-disclosure" data-placement="top">{DISCLOSURE}</p>'
            '<figure><img src="https://cdn.example/a.png"></figure>'
            f'<p class="ai-virtual-person-notice">{AI_NOTICE}</p>{AI_LABEL}'
            '<a href="https://link.coupang.com/a/x">CTA</a></article>'
        )
        issues = self.poster.blog_compliance_issues(html=html, ai_virtual_person=True)
        self.assertEqual(issues, ["ai_virtual_person_notice_not_at_top"])

    def test_markdown_and_body_lines_top_rules(self):
        md = f"# 제목\n\n{DISCLOSURE}\n\n{AI_NOTICE}\n\n## 들어가며\n\n![{AI_LABEL} · 모델](https://cdn.example/m.png)\n\nhttps://link.coupang.com/a/x\n"
        self.assertEqual(self.poster.blog_compliance_issues(markdown=md, ai_virtual_person=True), [])
        bad_md = f"# 제목\n\n## 들어가며\n\n{DISCLOSURE}\n\nhttps://link.coupang.com/a/x\n"
        self.assertIn("coupang_disclosure_not_at_top", self.poster.blog_compliance_issues(markdown=bad_md))
        lines = [DISCLOSURE, AI_NOTICE, "{{image:img_1}}", f"{AI_LABEL} · 시착", "👉 최저가: https://link.coupang.com/a/x"]
        self.assertEqual(self.poster.blog_compliance_issues(body_lines=lines, ai_virtual_person=True), [])
        self.assertIn("coupang_disclosure_not_at_top",
                      self.poster.blog_compliance_issues(body_lines=["첫 문단", DISCLOSURE, "https://link.coupang.com/a/x"]))

    def test_assert_blog_compliance_raises(self):
        with self.assertRaises(ValueError):
            self.poster.assert_blog_compliance(markdown="# 제목\n\n본문 https://link.coupang.com/a/x")

    def test_without_coupang_or_ai_no_issues(self):
        self.assertEqual(self.poster.blog_compliance_issues(html="<article><h1>제목</h1><p>본문</p></article>"), [])
        self.assertEqual(self.poster.blog_compliance_issues(markdown="본문입니다."), [])


if __name__ == "__main__":
    unittest.main()
