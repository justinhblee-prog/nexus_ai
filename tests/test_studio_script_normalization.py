"""Shorts-kit script normalization for the hosted render worker."""
from __future__ import annotations

import os
import tempfile
import unittest
from unittest.mock import Mock

from hosted_worker import process_one_job
from script_templates import normalize_studio_script_for_render, split_manual_script

AI_GLASSES_KIT = """Hook
[후킹 · 0~2초]

Body
지금 한국에서 제일 많이 검색되는 AI안경, 30초면 정리 끝냅니다. [장면 1 · 2~8초 | 보급형] 첫째, 음성·통역만 필요하면 15~30만 원대 보급형이면 충분합니다.
[장면 2 · 8~16초 | 중급형] 둘째, 해외 출장·여행이 많다면 실시간 통역과 오픈형 스피커가 있는 40~70만 원대가 답입니다.
[장면 3 · 16~21초 | 프리미엄] 셋째, 촬영까지 원하면 100만 원 이상 프리미엄을 봐야 하는데 무게가 50g을 넘으면 하루 종일 쓰기 힘듭니다.
[마무리 · 21~25초 | CTA] 결론은 용도 먼저, 가격은 그다음입니다. 더 자세한 비교표는 고정 댓글 링크에 정리해 뒀어요.

Payoff
저장해두고 다음 편도 확인하세요."""

SUSHI_KIT = """[후킹 · 0~2초]
KR에서 지금 막 포착된 "우니까지 나오는 강남 3만원대 가성비 오마카세", 첫 컷에 궁금증을 남기세요.

[장면 1 · 0~3초 | 후킹 컷]
화면: 우니까지 나오는 강남 3만원대 가성비 오마카세 핵심 장면 클로즈업 + 큼직한 자막
자막: "지금 KR에서 이게 난리 났어요"

[장면 2 · 3~9초 | 핵심 포인트]
화면: Shorts에서 포착된 반응·장면 2~3컷 빠른 컷 편집
자막: "포인트 1 · 포인트 2 · 포인트 3"

[장면 3 · 9~15초 | 전개·반전]
화면: 실제 사례·비교 컷 또는 리액션
자막: "이유는 이거였습니다"

[장면 4 · 15~20초 | 마무리 CTA]
화면: 결과 화면 + 댓글 유도 오버레이
자막: "여러분은 어떻게 생각하세요? 댓글로 알려주세요"

[캡션 · 해시태그]
#우니까지나오는강남3만원대가성비오마 #KR #숏폼트렌드 #Shorts"""


class StudioScriptNormalizationTests(unittest.TestCase):
    def test_kit_script_becomes_four_to_eight_spoken_sentences(self):
        for name, script in (("ai_glasses", AI_GLASSES_KIT), ("sushi", SUSHI_KIT)):
            with self.subTest(name=name):
                # The raw kit text is not directly renderable.
                with self.assertRaises(ValueError):
                    split_manual_script(script)
                normalized = normalize_studio_script_for_render(script)
                sentences = split_manual_script(normalized)
                self.assertTrue(4 <= len(sentences) <= 8)
                joined = "\n".join(sentences)
                for forbidden in ("[장면", "[후킹", "화면:", "#Shorts", "Hook", "Payoff"):
                    self.assertNotIn(forbidden, joined)
                self.assertNotIn("자막:", joined)

    def test_kit_narration_keeps_the_spoken_lines(self):
        normalized = normalize_studio_script_for_render(AI_GLASSES_KIT)
        self.assertIn("지금 한국에서 제일 많이 검색되는 AI안경", normalized)
        self.assertIn("저장해두고 다음 편도 확인하세요.", normalized)
        sushi = normalize_studio_script_for_render(SUSHI_KIT)
        self.assertIn("지금 KR에서 이게 난리 났어요.", sushi)
        self.assertIn("이유는 이거였습니다.", sushi)

    def test_unusable_script_returns_empty_string(self):
        self.assertEqual(normalize_studio_script_for_render(""), "")
        self.assertEqual(normalize_studio_script_for_render("짧음"), "")

    def test_hosted_worker_passes_normalized_narration_and_keeps_original_script(self):
        job = {
            "job_id": "22222222-2222-4222-8222-222222222222",
            "workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
            "lease_token": "lease-token",
            "topic": "AI안경",
            "title": "AI안경, 사기 전에 이 3가지만 보세요",
            "script": AI_GLASSES_KIT,
            "channel_name": "JTRENDS",
            "persona": "전문가 톤",
        }
        admin = Mock()
        admin.claim_next_shorts_job.return_value = job
        admin.list_job_platform_variants.return_value = []
        admin.get_job_creator.return_value = "11111111-1111-4111-8111-111111111111"
        admin.create_asset.return_value = [{"asset_id": "asset-1"}]
        admin.finish_shorts_job.return_value = "review_pending"
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"x" * 2048)
            path = handle.name
        renderer = Mock(return_value=(path, "AI안경, 사기 전에 이 3가지만 보세요", "ignored"))
        validator = Mock(return_value={"ok": True, "errors": []})
        try:
            processed = process_one_job(admin, "worker-test", renderer=renderer, validator=validator)
        finally:
            if os.path.exists(path):
                os.remove(path)
        self.assertTrue(processed)
        override = renderer.call_args.kwargs["script_override"]
        self.assertNotIn("[장면", override)
        self.assertTrue(4 <= len(split_manual_script(override)) <= 8)
        finish_kwargs = admin.finish_shorts_job.call_args.kwargs
        # The original shorts-kit script stays on the job record for review screens.
        self.assertEqual(finish_kwargs["script"], AI_GLASSES_KIT)


if __name__ == "__main__":
    unittest.main()
