"""Contract for the 확산 트렌드 chip → country focus + right-hand market panel (2026-12-27).

Before this change a [data-topic-focus] chip only toggled .is-active and called
setTopic(), so single-country topics and countries on the back of the globe showed
nothing on the map or in the right-hand analysis panel.

The chip now also:
  * picks the topic's primary country (origin → markets[0] → destinations[0],
    uppercased ISO-3166 alpha-2),
  * turns the globe to that country with auto-rotation stopped (globe mode) or
    centers/zooms the flat map with focus(code) (flat mode) — after the panel
    repaint, which runs the flat map's select() and resets the zoom goal,
  * opens the right-hand market analysis panel through the same two selection
    branches a map click uses (configured market → load(code), otherwise
    selectUnconfiguredMarket(code)), keeping activeTopicKey set so the chip stays
    .is-active,
  * and the 전체 (empty key) chip still only clears the filter without forcing a
    country.
"""
import json
import subprocess
from pathlib import Path

from tests.js_probe import node_binary

ROOT = Path(__file__).resolve().parents[1]
GI_JS = ROOT / "frontend" / "global-intelligence.js"


def _source():
    return GI_JS.read_text(encoding="utf-8")


def _block(source, start_marker, end_marker="\n  };\n"):
    start = source.index(start_marker)
    end = source.index(end_marker, start) + len(end_marker)
    return source[start:end]


def test_chip_click_still_routes_to_apply_topic_focus():
    source = _source()
    assert 'const chip = event.target.closest("[data-topic-focus]");' in source
    assert 'if (chip) { applyTopicFocus(root, chip.dataset.topicFocus || ""); return; }' in source
    # 전체 chip is untouched: empty key, active when no topic key is set.
    assert 'data-topic-focus="" role="tab" aria-selected="${!activeKey}"' in source


def test_apply_topic_focus_focuses_the_primary_country_and_keeps_all_behavior():
    source = _source()
    apply_block = _block(source, "const applyTopicFocus = (root, topicKey) => {")
    assert "activeTopicKey = String(topicKey || \"\");" in apply_block
    assert 'chip.classList.toggle("is-active", active);' in apply_block
    assert "topicLabelsMarkup(lastTopicFocus, activeTopicKey, lastPinBoxes)" in apply_block
    assert '__nexusMapHandle?.setTopic?.(activeTopicKey)' in apply_block
    assert '__nexusGlobeHandle?.setTopic?.(activeTopicKey)' in apply_block
    # 전체 (empty key) clears the topic filter and keeps the current view.
    assert "if (!activeTopicKey) return;" in apply_block
    assert "const topic = lastTopicFocus.find((item) => item.key === activeTopicKey) || null;" in apply_block
    assert "const code = topicPrimaryCountryCode(topic);" in apply_block
    assert "if (code) focusTopicCountry(root, code);" in apply_block


def test_primary_country_is_origin_then_markets_then_destinations_uppercased():
    source = _source()
    helper = _block(source, "const topicPrimaryCountryCode = (topic) => {")
    assert "topic?.origin?.code || topic?.markets?.[0]?.code || topic?.destinations?.[0]?.code" in helper
    assert '.trim().toUpperCase()' in helper
    assert '/^[A-Z]{2}$/.test(code) ? code : ""' in helper

    node = node_binary()
    if not node:
        return
    script = (
        "const src = process.argv[1];\n"
        "const fn = new Function(src + '\\nreturn topicPrimaryCountryCode;')();\n"
        "const cases = [\n"
        "  [{ origin: { code: 'de' }, markets: [{ code: 'GB' }], destinations: [{ code: 'US' }] }, 'DE'],\n"
        "  [{ markets: [{ code: ' gb ' }], destinations: [{ code: 'US' }] }, 'GB'],\n"
        "  [{ destinations: [{ code: 'us' }] }, 'US'],\n"
        "  [{ origin: null, markets: [], destinations: [] }, ''],\n"
        "  [{ origin: { code: 'global' } }, ''],\n"
        "  [null, '']\n"
        "];\n"
        "console.log(JSON.stringify(cases.map(([topic, expected]) => [fn(topic), expected])));\n"
    )
    completed = subprocess.run([node, "-e", script, helper], capture_output=True, text=True, timeout=60)
    assert completed.returncode == 0, completed.stderr[:2000]
    for actual, expected in json.loads(completed.stdout):
        assert actual == expected, (actual, expected)


def test_focus_topic_country_stops_globe_rotation_and_uses_existing_selection_path():
    source = _source()
    helper = _block(source, "const focusTopicCountry = (root, code) => {")
    assert 'const globeMode = mapProjection() === "globe";' in helper
    assert 'const globeHandle = root.querySelector("[data-globe-map]")?.__nexusGlobeHandle;' in helper
    assert 'const flatHandle = root.querySelector("[data-dot-map]")?.__nexusMapHandle;' in helper
    assert "globeHandle?.stopAutoRotate?.();" in helper
    assert "syncGlobeAutoRotateButton(root, false);" in helper
    assert "globeHandle?.select?.(code);" in helper
    assert 'if (typeof root.__nexusSelectCountry === "function") root.__nexusSelectCountry(code);' in helper
    assert 'root.querySelector(`.ngi-world-map [data-map-country="${code}"]`)?.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));' in helper
    # The flat map's select() (panel repaint) resets the zoom goal, so focus() must run last.
    assert helper.index("root.__nexusSelectCountry(code)") < helper.index("if (!globeMode) flatHandle?.focus?.(code);")

    hook = _block(source, "root.__nexusSelectCountry = (inputCode) => {", "\n    };\n")
    assert "if (!/^[A-Z]{2}$/.test(code)) return false;" in hook
    # Same two branches as a map country click.
    assert "if (NEXUS_MARKET_COORDINATES[code]) { void load(code); return true; }" in hook
    assert "selectUnconfiguredMarket(code);" in hook


def test_global_intelligence_script_parses():
    node = node_binary()
    if not node:
        return
    completed = subprocess.run([node, "--check", str(GI_JS)], capture_output=True, text=True, timeout=60)
    assert completed.returncode == 0, completed.stderr[:2000]


try:
    from unittest_compat import load_tests_for
except ImportError:
    from tests.unittest_compat import load_tests_for
load_tests = load_tests_for(globals())
