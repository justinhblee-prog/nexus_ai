"""2027-01-02: 시뮬레이션 범위형 필터 칩 안의 '미니 구간 바'.

User words: "지금도 옵션 선택하면 보이잖아. 나는 그것도 좋아. 유지하고, 지금 숫자로만 보이는 것에도 동일하게
보여주자는 거지.." — the big popover under the chip and the text/number value stay as they are; when a range chip
(올린 지·시간당 조회수·구독자 대비 조회수·조회수·뜬 나라 수·채널 평소 대비) is chosen, the chip also shows the mini
distribution bar: whole distribution (light) vs chosen range (purple), a thin rail with both ends and short end ticks.
Heights come from barData() — the same current distribution as the big popover bars — and the chosen range follows
S.draft at once while results still wait for [조회]/Enter/scatter pointerup.
"""
from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "frontend/nexus-simulation.js"
STYLE = ROOT / "frontend/nexus-simulation.css"
NODE_TEST = ROOT / "tests/test_simulation_minibar_ui.js"


class SimulationMinibarStaticTests(unittest.TestCase):
    def setUp(self):
        self.script = SCRIPT.read_text(encoding="utf-8")
        self.style = STYLE.read_text(encoding="utf-8")

    def test_range_chips_carry_a_mini_bar_and_others_do_not(self):
        # every dim(key) chip is marked is-range and gets the mini markup; 분야·나라·제작 시간·하루 개수 do not
        self.assertIn('chip = function (key, title) { var m = dim(key); return \'<button type="button" class="nsim-chip\' + (m ? " is-range" : "")', self.script)
        self.assertIn('(m ? miniHtml(m) : "")', self.script)
        self.assertIn("function miniHtml(d) {", self.script)
        self.assertIn('class="nsim-mini" data-nsim-mini="\' + d.key + \'" aria-hidden="true"', self.script)
        # three parts inside the chip: distribution bars, chosen-range rail with both end dots, short end ticks
        self.assertIn('class="nsim-mini-bars" style="--n:', self.script)
        self.assertIn('class="nsim-mini-rail"><u></u><s></s><s></s></i>', self.script)
        self.assertIn('class="nsim-mini-ends"><u>', self.script)
        # end ticks: first edge on the left, and for an open last edge the previous edge with a plus
        self.assertIn('function miniEnd(d, side) {', self.script)
        self.assertIn('d.edges[n] === INF ? d.ends[n - 1] + "+" : d.ends[n]', self.script)

    def test_heights_come_from_the_same_data_as_the_big_popover_bars(self):
        # one distribution function feeds both the big popover bars and the mini bar (no fixed/fake numbers)
        self.assertIn("function barData(d, base) {", self.script)
        self.assertIn("var v = S.draft.rule[d.key], data = barData(d, base), rated = data.rated, top = data.top;", self.script)
        self.assertIn("return (MB.map[d.key] = barData(d, S.base || 0).rows.map(", self.script)
        # the bars are cached per applied rule/goal/source/base, so dragging a draft handle does not recompute data
        self.assertIn('var key = S.src + "|" + S.goal + "|" + JSON.stringify(S.rule) + "|" + (S.base || 0);', self.script)

    def test_mini_bar_follows_the_draft_while_results_wait_for_lookup(self):
        # paint() is the draft-only pass; it updates the chosen range of the mini rail/bars on every draft move
        self.assertIn('if (m) paintMini(b, m, r[k], !!set);', self.script)
        self.assertIn("function paintMini(b, d, v, set) {", self.script)
        self.assertIn('seg.style.left = (v[0] / n * 100) + "%"; seg.style.width = ((v[1] - v[0]) / n * 100) + "%";', self.script)
        self.assertIn('dots[0].style.left = (v[0] / n * 100) + "%"; dots[1].style.left = (v[1] / n * 100) + "%";', self.script)
        self.assertIn('el.classList.toggle("is-on", i >= v[0] && i < v[1]);', self.script)
        # the [조회]/Enter/pointerup apply path is unchanged: still only applyDraft() recomputes
        self.assertIn("function edit(next, goal) { Object.keys(next || {}).forEach(function (k) { S.draft.rule[k] = next[k]; }); if (goal) S.draft.goal = goal; paint(); }", self.script)
        self.assertIn("edit(next); applyDraft();", self.script)

    def test_chip_css_two_lines_only_when_chosen_and_mobile_fits(self):
        # an unchosen (전체) chip keeps the one-line 38px flex look: the grid/two-row style needs both is-range and is-set
        self.assertIn("#nexus-simulation .nsim-chip.is-range.is-set{display:inline-grid;", self.style)
        self.assertIn(".nsim-mini{display:none;font-style:normal}", self.style)
        self.assertIn("#nexus-simulation .nsim-chip.is-set .nsim-mini{display:grid;grid-row:2;grid-column:1/-1;", self.style)
        self.assertIn(".nsim-mini-bars{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));", self.style)
        self.assertIn(".nsim-mini-bars>u.is-on{background:var(--now)}", self.style)
        self.assertIn(".nsim-mini-rail::before{", self.style)
        self.assertIn(".nsim-mini-rail>s{position:absolute;", self.style)
        self.assertIn(".nsim-mini-ends{display:flex;justify-content:space-between;", self.style)
        # mobile <= 560px: tighter padding and a narrower mini bar so the horizontal chip strip neither clips nor overflows
        self.assertIn("@media (max-width:560px){#nexus-simulation .nsim-chip.is-range.is-set{padding:4px 9px 3px}", self.style)
        self.assertIn("#nexus-simulation .nsim-chip.is-set .nsim-mini{min-width:96px}", self.style)
        # big popover and its bars are untouched
        self.assertIn("#nexus-simulation .nsim-pop{position:fixed;z-index:60;", self.style)
        self.assertIn(".nsim-bars{position:relative;display:grid;", self.style)


class SimulationMinibarBehaviorTests(unittest.TestCase):
    def test_mini_bar_ui(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        result = subprocess.run([node, str(NODE_TEST)], cwd=str(ROOT), capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ok: range chips carry a data-linked mini distribution bar", result.stdout)


if __name__ == "__main__":
    unittest.main()
