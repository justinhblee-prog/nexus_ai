"""2027-01-02: 시뮬레이션 필터는 여러 조건을 고른 뒤 [조회] 버튼(또는 제목 검색 Enter)으로 한 번에 반영한다.

User request: the simulation filter bar recalculated and redrew results on every single pick.
Now picks stay in a draft; only [조회] / Enter in the title search / 조건 지우기 copy draft to applied
and recompute once.
"""
from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "frontend/nexus-simulation.js"
STYLE = ROOT / "frontend/nexus-simulation.css"
NODE_TEST = ROOT / "tests/test_simulation_apply_ui.js"


class SimulationApplyButtonStaticTests(unittest.TestCase):
    def setUp(self):
        self.script = SCRIPT.read_text(encoding="utf-8")
        self.style = STYLE.read_text(encoding="utf-8")

    def test_draft_and_applied_are_separate_states(self):
        # applied: S.rule/S.goal/S.lead/S.daily (what every result is computed from); draft: S.draft
        self.assertIn("var S = { src: \"wide\", rule: blank(), goal: \"x2\", lead: 12, daily: 3, draft: null,", self.script)
        self.assertIn("function sync() { S.draft = snapshot(S.rule, S.goal, S.lead, S.daily); }", self.script)
        # applying copies draft to applied and only then recomputes (settle -> remember -> render)
        self.assertIn("function applyDraft() {", self.script)
        self.assertIn("S.rule = copy(S.draft.rule); S.goal = S.draft.goal; S.lead = S.draft.lead; S.daily = S.draft.daily;", self.script)
        self.assertIn("settle(before, old);", self.script)
        # a filter pick only edits the draft and repaints the controls (no score/render)
        self.assertIn("function edit(next, goal) { Object.keys(next || {}).forEach(function (k) { S.draft.rule[k] = next[k]; }); if (goal) S.draft.goal = goal; paint(); }", self.script)
        # the old immediate-change helper is gone
        self.assertNotIn("function change(next, goal)", self.script)
        # the top filter controls read the draft
        self.assertIn("var picked = S.draft.rule[key] || []", self.script)  # 분야/나라 multi
        self.assertIn("v = S.draft.rule[d.key]", self.script)  # 옷 range controls
        self.assertIn("esc(S.draft.rule.q || \"\")", self.script)  # 제목 검색
        self.assertIn("S.draft.goal === o[0]", self.script)  # 적중 기준
        self.assertIn("value=\"' + S.draft[key] + '\"", self.script)  # 제작 시간/하루 개수

    def test_results_are_computed_only_from_the_applied_state(self):
        self.assertIn("var s = score(S.rule), pop = h.querySelector(\"[data-nsim-pop]\");", self.script)
        self.assertIn("function chosen() { return S.data[S.src].every.filter(function (p) { return fits(S.rule, p); }); }", self.script)
        self.assertIn("panel(s, empty(S.rule), today(true))", self.script)
        self.assertIn("!p.check && fits(S.rule, p, d.key)", self.script)

    def test_apply_button_is_purple_and_highlights_pending_picks(self):
        # frame markup: [조회] + pending hint beside the filter chips
        self.assertIn("class=\"nsim-run\"", self.script)
        self.assertIn("class=\"nsim-apply\" data-nsim-apply", self.script)
        self.assertIn("<span>조회</span>", self.script)
        self.assertIn("class=\"nsim-pending\" data-nsim-pending hidden>적용 대기</span>", self.script)
        # paint: pending state toggles the highlight and the hint
        self.assertIn("ap.classList.toggle(\"is-dirty\", bad)", self.script)
        self.assertIn("hint.hidden = !bad", self.script)
        self.assertIn("if (has(\"apply\")) applyDraft();", self.script)
        # the button is a solid purple button (--m) with white text; dirty adds a ring and a yellow dot
        self.assertIn("#nexus-simulation .nsim-apply{", self.style)
        apply_rule = self.style.split("#nexus-simulation .nsim-apply{", 1)[1].split("}", 1)[0]
        self.assertIn("background:var(--m)", apply_rule)
        self.assertIn("color:#fff", apply_rule)
        self.assertIn("#nexus-simulation .nsim-apply.is-dirty{", self.style)
        self.assertIn(".nsim-pending[hidden]{display:none}", self.style)

    def test_tab_and_pin_and_clear_behave_naturally(self):
        # data source tab keeps its old reset UX, and mirrors the reset into the draft
        self.assertIn("S.rule = blank(); sync();", self.script)
        # 고정해 비교 copies the applied condition it is showing
        self.assertIn("else if (has(\"pin\")) { S.pin = { rule: copy(S.rule) };", self.script)
        # 조건 지우기 clears draft and applied and looks once
        self.assertIn("else if (has(\"clear\")) { S.draft = snapshot(blank(), S.draft.goal, S.draft.lead, S.draft.daily);", self.script)
        self.assertIn("applyDraft(); }", self.script)

    def test_enter_in_title_search_queries_like_the_button(self):
        self.assertIn('document.addEventListener("keydown"', self.script)
        keydown = self.script.split('document.addEventListener("keydown"', 1)[1].split("});", 1)[0]
        self.assertIn("hasAttribute(\"data-nsim-search\")", keydown)
        self.assertIn("e.key !== \"Enter\"", keydown)
        self.assertIn("e.isComposing", keydown)  # Enter that commits Korean composition does not query
        self.assertIn("applyDraft();", keydown)

    def test_screen_still_never_calls_the_network(self):
        for word in ("fetch(", "XMLHttpRequest", "/approve", "/publish"):
            self.assertNotIn(word, self.script)


class SimulationApplyButtonBehaviorTests(unittest.TestCase):
    def test_draft_picks_do_not_recompute_until_apply_enter_or_clear(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        result = subprocess.run([node, str(NODE_TEST)], cwd=str(ROOT), capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ok: simulation filter picks wait in draft", result.stdout)


if __name__ == "__main__":
    unittest.main()
