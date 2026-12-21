"""평면 / 지구본 map toggle (2026-12-21) + 지구본 자전형 자동 회전 (2026-12-22)."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GI = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
GICSS = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
CMAP = (ROOT / "frontend" / "nexus-command-map.js").read_text(encoding="utf-8")
I18N = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")


class MapGlobeViewContract(unittest.TestCase):
    def test_flat_is_default_and_globe_is_opt_in(self):
        self.assertIn('data-map-projection="flat" aria-pressed="true"', GI)
        self.assertIn('data-map-projection="globe" aria-pressed="false"', GI)
        self.assertIn('const MAP_PROJECTION_KEY = "nexus-map-projection"', GI)
        self.assertIn("commandMap.mountGlobe(globeCanvas", GI)
        for word in ("평면", "지구본", "지도 보기 방식"):
            self.assertIn(f'dictionaries.en["{word}"]', I18N)
            self.assertIn(f'dictionaries.ja["{word}"]', I18N)

    def test_globe_reuses_lines_and_selection(self):
        self.assertIn("function mountGlobe(canvas, options = {})", CMAP)
        self.assertIn("function greatCircle(a, b, steps = 32)", CMAP)
        self.assertIn("if (arc.directed)", CMAP)
        self.assertIn("arc.topicCount", CMAP)
        self.assertIn("options.onSelect?.(hit.code)", CMAP)
        self.assertIn('target?.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }))', GI)

    def test_hidden_flat_layers_keep_stage_height(self):
        self.assertIn(".ngi-map-frame.is-globe .ngi-world-map{visibility:hidden!important", GICSS)
        self.assertIn(".ngi-map-frame.is-globe .ngi-globe-map{display:block}", GICSS)

    def test_globe_auto_rotation_is_slow_axial_and_stops_on_interaction(self):
        # 자전처럼 경도축으로만 서→동, 1~3°/s
        self.assertIn("const GLOBE_AUTO_ROTATE_DEG_PER_SEC = 2;", CMAP)
        self.assertIn("if (autoRotate && !drag && !target && dt > 0)", CMAP)
        self.assertIn("let lon = view.lon - dt * GLOBE_AUTO_ROTATE_DEG_PER_SEC;", CMAP)
        # 클릭·드래그·휠 정지 + 토글 동기화
        self.assertIn('data-globe-autorotate aria-pressed="true"', GI)
        self.assertIn("globeHandle.toggleAutoRotate()", GI)
        self.assertIn("onAutoRotateChange: (on) => syncGlobeAutoRotateButton(root, on)", GI)
        self.assertIn(".ngi-map-frame:not(.is-globe) [data-globe-autorotate]{display:none!important}", GICSS)
        for word in ("자동 회전", "지구본 자동 회전 켜기/끄기"):
            self.assertIn(f'dictionaries.en["{word}"]', I18N)
            self.assertIn(f'dictionaries.ja["{word}"]', I18N)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_globe_projection_round_trip(self):
        script = """
const m = require(process.argv[1]);
const u = (l, p) => [Math.cos(p*Math.PI/180)*Math.cos(l*Math.PI/180), Math.cos(p*Math.PI/180)*Math.sin(l*Math.PI/180), Math.sin(p*Math.PI/180)];
const out = [];
for (const [c, l, p] of [[{lon:127,lat:24},127,37],[{lon:127,lat:24},140,24],[{lon:-60,lat:10},-47,-23]]) {
  const q = m.globeProject(u(l, p), c, 100, 200, 200);
  const r = m.globeInvert(q.x, q.y, c, 100, 200, 200);
  out.push([q.z > 0, Math.abs(r.lon - l) < 1e-6, Math.abs(r.lat - p) < 1e-6]);
}
const east = m.globeProject(u(140, 24), {lon:127,lat:24}, 100, 200, 200);
out.push([east.x > 200]);
// 자전 방향: 중심 경도가 줄면(서→동 회전) 같은 위도의 점이 화면 오른쪽(+x)으로 흐른다.
const before = m.globeProject(u(127, 24), {lon:127,lat:24}, 100, 200, 200);
const after = m.globeProject(u(127, 24), {lon:123,lat:24}, 100, 200, 200);
out.push([after.x > before.x, Math.abs(after.y - before.y) < 1]);
out.push([m.GLOBE_AUTO_ROTATE_DEG_PER_SEC >= 1 && m.GLOBE_AUTO_ROTATE_DEG_PER_SEC <= 3]);
console.log(JSON.stringify(out));
"""
        result = subprocess.run(["node", "-e", script, str(ROOT / "frontend" / "nexus-command-map.js")], capture_output=True, text=True, check=True)
        self.assertTrue(all(all(row) for row in json.loads(result.stdout)))


if __name__ == "__main__":
    unittest.main()
