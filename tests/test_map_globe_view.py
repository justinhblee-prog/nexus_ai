"""평면 / 지구본 map toggle (2026-12-21)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GI = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
GICSS = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
CMAP = (ROOT / "frontend" / "nexus-command-map.js").read_text(encoding="utf-8")
I18N = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")


def test_flat_is_default_and_globe_is_opt_in():
    assert 'data-map-projection="flat" aria-pressed="true"' in GI
    assert 'data-map-projection="globe" aria-pressed="false"' in GI
    assert 'const MAP_PROJECTION_KEY = "nexus-map-projection"' in GI
    assert "commandMap.mountGlobe(globeCanvas" in GI
    for word in ("평면", "지구본", "지도 보기 방식"):
        assert f'dictionaries.en["{word}"]' in I18N and f'dictionaries.ja["{word}"]' in I18N


def test_globe_reuses_lines_and_selection():
    assert "function mountGlobe(canvas, options = {})" in CMAP
    assert "function greatCircle(a, b, steps = 32)" in CMAP
    assert "if (arc.directed)" in CMAP and "arc.topicCount" in CMAP
    assert "options.onSelect?.(hit.code)" in CMAP
    assert 'target?.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }))' in GI


def test_hidden_flat_layers_keep_stage_height():
    assert ".ngi-map-frame.is-globe .ngi-world-map{visibility:hidden!important" in GICSS
    assert ".ngi-map-frame.is-globe .ngi-globe-map{display:block}" in GICSS


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_globe_projection_round_trip():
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
console.log(JSON.stringify(out));
"""
    result = subprocess.run(["node", "-e", script, str(ROOT / "frontend" / "nexus-command-map.js")], capture_output=True, text=True, check=True)
    assert all(all(row) for row in json.loads(result.stdout))
