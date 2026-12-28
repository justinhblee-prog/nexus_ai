import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "frontend" / "nexus-embed-preview.js").read_text(encoding="utf-8")
PAGE = (ROOT / "workspace.html").read_text(encoding="utf-8")


class EmbedPreviewContractTests(unittest.TestCase):
    def test_page_loads_the_script_after_global_intelligence(self):
        a = PAGE.index('<script src="/frontend/global-intelligence.js"></script>')
        b = PAGE.index('<script src="/frontend/nexus-embed-preview.js"></script>')
        self.assertLess(a, b)

    def test_only_the_official_youtube_player_is_embedded(self):
        self.assertIn("https://www.youtube-nocookie.com/embed/", SCRIPT)
        for forbidden in ("googlevideo", "yt-dlp", "download", "fetch(", "XMLHttpRequest"):
            self.assertNotIn(forbidden, SCRIPT)

    def test_video_id_is_validated_before_use(self):
        self.assertIn("[A-Za-z0-9_-]{6,20}", SCRIPT)


if __name__ == "__main__":
    unittest.main()
