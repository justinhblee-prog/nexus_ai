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


if __name__ == "__main__":
    unittest.main()
