import json
import unittest
from pathlib import Path


CONFIGURED_MARKETS = (
    "대한민국", "미국", "일본", "영국", "캐나다", "호주", "독일", "프랑스", "스페인",
    "이탈리아", "브라질", "멕시코", "인도", "인도네시아", "싱가포르", "말레이시아",
    "태국", "필리핀", "베트남", "튀르키예", "네덜란드", "스웨덴", "노르웨이", "덴마크",
    "핀란드", "폴란드", "스위스", "오스트리아", "벨기에", "아르헨티나", "칠레", "콜롬비아",
    "남아프리카공화국", "나이지리아", "이집트", "아랍에미리트", "사우디아라비아", "뉴질랜드",
    "아일랜드", "포르투갈", "이스라엘", "홍콩", "대만", "파키스탄", "방글라데시", "케냐",
)


class ConfiguredCountryLocalizationTests(unittest.TestCase):
    def test_all_configured_country_names_have_english_and_japanese_values(self):
        source = (Path(__file__).resolve().parents[1] / "frontend" / "i18n.js").read_text(encoding="utf-8")
        missing = [name for name in CONFIGURED_MARKETS if source.count(f'"{name}":"') < 2]
        self.assertEqual(missing, [], f"Missing EN/JA translations for configured markets: {missing}")

    def test_studio_media_and_review_copy_has_english_and_japanese_translations(self):
        source = (Path(__file__).resolve().parents[1] / "frontend" / "i18n.js").read_text(encoding="utf-8")
        required = ["미디어 유형 또는 ID 검색","미디어 보관함 검색","미디어 보관함","프로젝트를 불러오면 업로드된 미디어가 표시됩니다.","미디어 트랙 · 클립 이동 / 트림 / 분할","트랙 / 클립","타임라인 시작(ms)","소스 시작(ms)","소스 종료(ms)","명령","미디어가 없습니다.","시작(ms)","종료(ms)","자막 내용","편집할 프로젝트가 없습니다.","선택한 연결 플랫폼별 파생본을 생성합니다. 사람의 최종 검수·승인 전에는 게시되지 않습니다.","최근 프로젝트","최종 검수 후 권한이 있는 소유자·관리자만 승인할 수 있습니다.","최종 승인 대기","요청자 본인 승인 금지","원본 미리보기","플랫폼별 파생본","최종 승인","반려","Studio 편집","작업 이력","영상 미리보기","인증 사용자","빠른 레이아웃 전환","주 메뉴","완료","통과","기술","금융","게임","교육","건강","뉴스","기타","계정 추가","계정 연결하기","일부 계정 정보만 불러왔습니다.","계정 및 채널 상태 동기화 완료","미디어를 선택하면 미리보기가 표시됩니다.","프로젝트를 불러왔습니다. 편집할 수 있습니다.","작업이 변경되어 더빙 결과를 적용하지 않았습니다.","실행 취소 완료","다시 실행 완료","타임라인 편집 저장","최근 프로젝트","데이터 동기화 완료","기본 데이터는 갱신됐고 실패한 보조 영역은 마지막 정상 데이터를 유지했습니다.","핵심 워크스페이스 데이터를 갱신하지 못했습니다:","음성 생성 및 저장 중","더빙 생성 실패:","로컬 ASR 오류:","프로젝트 조회 실패:","저장 실패:","미디어가 없습니다.","편집할 프로젝트가 없습니다."]
        for korean in required:
            with self.subTest(korean=korean):
                self.assertIn(f'dictionaries.en[{json.dumps(korean, ensure_ascii=False)}]=', source)
                self.assertIn(f'dictionaries.ja[{json.dumps(korean, ensure_ascii=False)}]=', source)

    def test_workspace_channel_analytics_and_approval_copy_has_english_and_japanese_translations(self):
        source = (Path(__file__).resolve().parents[1] / "frontend" / "i18n.js").read_text(encoding="utf-8")
        required = [
        '실제 워크스페이스 데이터',
        '연결됨',
        '확인 필요',
        '활성',
        '비활성',
        'YouTube Analytics 연결 후 실제 성과가 표시됩니다.',
        '채널',
        '설정 ON · 프로세스 미확인',
        '아직 기록된 작업 이벤트가 없습니다.',
        '플랫폼별 파생본이 없습니다.',
        '제목 미정',
        '상태 미정',
        '전체 작업',
        '제작 대기열',
        '트렌드 승인 대기',
        '최종 검수 대기',
        '활성 채널',
        'YouTube 성과 데이터 연결 상태를 확인하고 있습니다.',
        '글로벌 성과 분석',
        '성과 분석',
        '성과 분석 계정 연결 대기',
        '실제 성과 데이터 새로고침',
        '운영 인텔리전스',
        '트렌드 탐색',
        'AI 콘텐츠 스튜디오',
        '검토 및 승인',
        '게시 및 계정',
        '성과 및 수익 분석',
        '운영 자동화',
        '워크스페이스 설정',
        '성과 데이터 상태',
        '성과 데이터가 없습니다.',
        '위임 내역을 불러오는 중입니다.',
        '트렌드 승인 요청을 불러오는 중입니다.',
        '제작 시작 승인 요청을 불러오는 중입니다.',
        '승인 이력을 불러오는 중입니다.',
        '승인된 비공개 작업 선택',
        '예약 저장',
        '성과 데이터 연결 대기',
        '최종 승인된 TikTok 파생본을 검토한 뒤, 건별 명시적 동의로 크리에이터 인박스에 전달합니다. 공개 게시가 아니며 마지막 게시 단계는 TikTok 앱에서 직접 완료해야 합니다.'
]
        for korean in required:
            with self.subTest(korean=korean):
                self.assertIn(f'dictionaries.en[{json.dumps(korean, ensure_ascii=False)}]=', source)
                self.assertIn(f'dictionaries.ja[{json.dumps(korean, ensure_ascii=False)}]=', source)


    def test_workspace_view_headings_use_korean_source_copy(self):
        html = (Path(__file__).resolve().parents[1] / "workspace.html").read_text(encoding="utf-8")
        self.assertIn("analytics:'성과 분석'", html)
        self.assertIn("discovery:'트렌드 탐색'", html)
        self.assertIn("studio:'AI 콘텐츠 스튜디오'", html)
        self.assertIn("review:'검토 및 승인'", html)
        self.assertIn("publishing:'게시 및 계정'", html)
        self.assertIn("operations:'운영 자동화'", html)
        self.assertIn("settings:'워크스페이스 설정'", html)
        self.assertNotIn("analytics:'Analytics'", html)



    def test_header_workspace_modes_use_product_language_in_all_locales(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "workspace.html").read_text(encoding="utf-8")
        source = (root / "frontend" / "i18n.js").read_text(encoding="utf-8")
        labels = [
            ("인텔리전스 · 전략 대시보드", "Intelligence · Strategy dashboard", "インテリジェンス · 戦略ダッシュボード"),
            ("크리에이터 · 제작 워크스페이스", "Creator · Production workspace", "クリエイター · 制作ワークスペース"),
            ("글로벌 분석 · 시장 비교", "Global Analytics · Market comparison", "グローバル分析 · 市場比較"),
            ("이그제큐티브 · 운영 관제", "Executive · Operations console", "エグゼクティブ · 運用コンソール"),
        ]
        for korean, english, japanese in labels:
            with self.subTest(korean=korean):
                self.assertIn(korean, html)
                self.assertIn(f'dictionaries.en[{json.dumps(korean, ensure_ascii=False)}]=', source)
                self.assertIn(f'dictionaries.ja[{json.dumps(korean, ensure_ascii=False)}]=', source)
        self.assertIn('aria-label="작업공간 모드"', html)
        self.assertNotIn("A · 왼쪽 메뉴</option>", html)
        self.assertNotIn("D · 오른쪽 메뉴</option>", html)




    def test_global_map_relationship_evidence_copy_has_english_and_japanese_translations(self):
        source = (Path(__file__).resolve().parents[1] / "frontend" / "i18n.js").read_text(encoding="utf-8")
        required = [
            "출처 문서의 직접 연결",
            "문서에 명시된 시장 연관성",
            "관계 근거 문서 ↗",
            "근거 링크 미제공",
            "지도 연결선의 출처 근거",
        ]
        for korean in required:
            with self.subTest(korean=korean):
                self.assertIn(f'dictionaries.en[{json.dumps(korean, ensure_ascii=False)}]=', source)
                self.assertIn(f'dictionaries.ja[{json.dumps(korean, ensure_ascii=False)}]=', source)

if __name__ == "__main__":
    unittest.main()
