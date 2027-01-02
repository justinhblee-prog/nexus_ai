"""2027-01-02: 시뮬레이션 필터 칩 팝오버 + 음악 검색 + 0개 결과 빈 차트.

User feedback:
- "선택이 안되는데.." / "다 밑에서 선택하는 것으로 되어있네. 그러면 안되지" -> a clicked filter chip opens a floating card
  right under that chip, with aria-expanded/.is-open, closing on same chip / outside click / Esc / [조회].
- "체포하겠어" search returned 0 because the music video was dropped at load -> music stays in the data and is found,
  counted and badged once a search word is applied (default counts stay on non-music videos).
- "없으면 밑에 자료들도 없어야 하는것 아니야" -> when 0 videos fit the condition the charts below show an empty note
  instead of drawing the whole dataset.
"""
from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "frontend/nexus-simulation.js"
STYLE = ROOT / "frontend/nexus-simulation.css"
NODE_TEST = ROOT / "tests/test_simulation_popover_ui.js"


class SimulationPopoverStaticTests(unittest.TestCase):
    def setUp(self):
        self.script = SCRIPT.read_text(encoding="utf-8")
        self.style = STYLE.read_text(encoding="utf-8")

    def test_clicked_chip_opens_a_card_anchored_under_it(self):
        # no chip is open on load; the card is a fixed layer placed under the clicked chip
        self.assertIn('open: "", chip: "", view: "all"', self.script)
        self.assertIn('class="nsim-pop" id="nsim-filter-pop" data-nsim-pop hidden', self.script)
        self.assertIn("function place() {", self.script)
        self.assertIn("position:fixed;z-index:60", self.style)
        self.assertIn("box-shadow:0 18px 44px", self.style)
        # left-aligned under the chip, nudged left when it would leave the right edge; full width on phones
        self.assertIn("Math.max(pad, Math.min(r.left, vw - pad - w))", self.script)
        self.assertIn("mobile = vw <= 640", self.script)
        self.assertIn("pop.style.left = Math.round(left)", self.script)
        # it follows the chip while scrolling and closes once the chip scrolls away
        self.assertIn('window.addEventListener("scroll", function () { if (S.chip) place(); }, true);', self.script)
        self.assertIn("if (r.bottom < 0 || r.top > vh) { closeChip(false); return; }", self.script)
        self.assertIn("@media (max-width:640px){#nexus-simulation .nsim-pop", self.style)

    def test_open_state_and_closing_behaviours(self):
        self.assertIn('b.classList.toggle("is-open", on)', self.script)
        self.assertIn('b.classList.toggle("is-set", !!set)', self.script)
        self.assertIn('b.setAttribute("aria-expanded", String(on))', self.script)
        self.assertIn("#nexus-simulation .nsim-chip.is-open{", self.style)
        self.assertIn("function closeChip(focus) {", self.script)
        # same chip toggles, outside click closes, Esc closes, [조회] (applyDraft) closes
        self.assertIn('if (S.chip === ck) closeChip(true); else { S.chip = ck; showChip();', self.script)
        self.assertIn('!el.closest("[data-nsim-pop]") && !el.closest("#nexus-simulation [data-nsim-chip]")) closeChip(false);', self.script)
        self.assertIn('(e.key === "Escape" || e.key === "Esc" || e.keyCode === 27) && S.chip', self.script)
        self.assertIn("S.rule = copy(S.draft.rule); S.goal = S.draft.goal; S.lead = S.draft.lead; S.daily = S.draft.daily;\n    closeChip(false);", self.script)

    def test_cat_and_country_are_chips_with_the_checklist_in_the_card(self):
        self.assertIn("function multi(key, title) {", self.script)
        self.assertIn('data-nsim-chip="\' + key + \'"', self.script)
        self.assertIn("function multiPanel(key) {", self.script)
        self.assertIn("function popHtml(key) {", self.script)
        self.assertIn('multi("cat", "분야") + multi("country", "나라")', self.script)
        self.assertNotIn('<details class="nsim-multi"', self.script)
        self.assertIn(".nsim-multi-list{", self.style)

    def test_music_stays_in_data_and_joins_search_count_and_badges(self):
        # the old load-time drop of every music video is gone
        self.assertNotIn("!p.music && p.views > 0", self.script)
        self.assertIn(".filter(function (p) { return p.views > 0; })", self.script)
        self.assertIn("var plain = pts.filter(function (p) { return !p.music; });", self.script)
        self.assertIn("function active() { return S.rule.q ? pts : plain; }", self.script)
        self.assertIn("get every() { return active(); }, get points() { return active(); }", self.script)
        # music badge in the today list and the matched past list
        self.assertIn('class="nsim-badge">음악</em>', self.script)
        self.assertIn(".nsim-badge{", self.style)

    def test_zero_matching_videos_show_an_empty_note_instead_of_charts(self):
        self.assertIn("var none = !s.list.length, noChart = h.querySelector(\"[data-nsim-nochart]\");", self.script)
        self.assertIn('h.classList.toggle("is-nomatch", none)', self.script)
        self.assertIn("c.hidden = none || (!mini() && S.view !== k);", self.script)
        self.assertIn("현재 조건에 맞는 영상이 없습니다.", self.script)
        self.assertIn("조건을 완화하거나 지워 주세요.", self.script)
        self.assertIn("#nexus-simulation.is-nomatch .nsim-board,#nexus-simulation.is-nomatch .nsim-tabs{display:none}", self.style)
        self.assertIn(".nsim-chart-empty{", self.style)

    def test_scatter_drag_applies_at_once_while_chips_still_wait_for_lookup(self):
        # dragging a range on the scatter plot (pointerup on the canvas) applies draft -> applied in one go,
        # so the other four graphs, KPI and expert verdicts follow right away
        self.assertIn("edit(next); applyDraft();", self.script)
        self.assertIn("a range dragged on the scatter plot is the reader's own chart action, so it applies at once", self.script)
        # chips, multi checklists, search, sliders and 적중 기준 still only edit the draft until [조회]/Enter/조건 지우기
        self.assertIn("function edit(next, goal) { Object.keys(next || {}).forEach(function (k) { S.draft.rule[k] = next[k]; }); if (goal) S.draft.goal = goal; paint(); }", self.script)
        # the popover range bars (chip panel) are still a draft-only drag
        self.assertIn("paint();\n  });\n  document.addEventListener(\"pointercancel\"", self.script)

    def test_the_screen_still_never_calls_the_network(self):
        for word in ("fetch(", "XMLHttpRequest", "/approve", "/publish"):
            self.assertNotIn(word, self.script)


class SimulationPopoverBehaviorTests(unittest.TestCase):
    def test_popover_music_search_and_empty_charts(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        result = subprocess.run([node, str(NODE_TEST)], cwd=str(ROOT), capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ok: simulation chips open a popover under the chip", result.stdout)


if __name__ == "__main__":
    unittest.main()
