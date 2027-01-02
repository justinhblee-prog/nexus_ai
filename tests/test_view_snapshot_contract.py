"""Contract + behavioural checks for the 2027-01-02 persistent view snapshot
(first paint from localStorage, stale-while-revalidate, secret stripping).

The last loaded workspace data is stored per user + workspace + slice under
`nexus:view-snapshot:v1:{user_id}:{workspace_id}:{slice}` in localStorage.
A snapshot inside the 15-minute fresh window skips the first server load; an
older one is painted first and refreshed once in the background. Logout, 401
session expiry and an account switch wipe the keys. Quota / corrupt JSON fall
back silently to the server. The three touched assets carry `?v=30` so browsers
do not keep the pre-release JS/CSS after a deploy.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ViewSnapshotContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.cache_js = (ROOT / "frontend" / "nexus-view-cache.js").read_text(encoding="utf-8")

    # ------------------------------------------------------- store module
    def test_snapshot_store_module_contract(self):
        self.assertIn('nexus:view-snapshot:', self.cache_js)
        self.assertIn('SNAPSHOT_VERSION = "v1"', self.cache_js)
        self.assertIn("var SNAPSHOT_TTL_MS = 15 * 60 * 1000;", self.cache_js)
        self.assertIn("var SNAPSHOT_MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;", self.cache_js)
        self.assertIn("function createSnapshotStore(options)", self.cache_js)
        self.assertIn("clearAll: clearAll,", self.cache_js)
        self.assertIn("clearOtherUsers: clearOtherUsers,", self.cache_js)
        self.assertIn("readWorkspace: readWorkspace,", self.cache_js)
        self.assertIn("writeWorkspace: writeWorkspace,", self.cache_js)
        self.assertIn("function sanitizeSnapshotValue(", self.cache_js)
        self.assertIn("function isSensitiveKey(", self.cache_js)

    # --------------------------------------------- workspace wiring (load)
    def test_load_persists_snapshot_after_success(self):
        self.assertIn("writeWorkspaceDataCache(data);persistWorkspaceSnapshot();render();renderTopics();renderTrends();", self.html)
        self.assertIn(
            "const PERSISTED_WORKSPACE_SLICES=['overview','jobs','channels','analytics','schedules','trendApprovals','topics','trends','publishReports','publishTotals','renderQueue'];",
            self.html,
        )
        self.assertIn(
            "snapshotStore=window.NexusViewCache.createSnapshotStore({storage:window.localStorage,allowedSlices:PERSISTED_WORKSPACE_SLICES})",
            self.html,
        )
        # The explicit refresh button still calls load(), which always reads the server and overwrites the store.
        self.assertIn("$('refresh').onclick=load;", self.html)
        self.assertIn("cache:'no-store'", self.html)

    def test_hydrate_reads_local_storage_snapshot_first(self):
        self.assertIn("const persisted=readPersistedWorkspaceSnapshot();", self.html)
        self.assertIn("if(persisted&&persisted.fields&&Object.keys(persisted.fields).length)cached={fields:persisted.fields,savedAt:Number(persisted.savedAt)||Date.now(),fresh:persisted.fresh===true&&persisted.complete!==false};", self.html)
        self.assertIn("setSyncBadge(snapshotTimeLabel(savedAt),cached.fresh?'ok':'warn');", self.html)
        self.assertIn("return {painted:true,fresh:cached.fresh===true,savedAt};", self.html)
        self.assertIn("const snapshotTimeLabel=savedAt=>{const at=new Date(Number(savedAt)||Date.now());return '이전 자료 · '+at.toLocaleTimeString('ko-KR',{hour:'2-digit',minute:'2-digit',hour12:false})+' 기준'};", self.html)

    def test_boot_uses_fresh_snapshot_and_revalidates_stale_once(self):
        self.assertIn("prunePersistedSnapshotsForUser();\nconst bootPaint=await hydrateWorkspaceCache();", self.html)
        self.assertIn("const bootFresh=Boolean(bootPaint&&bootPaint.fresh);", self.html)
        self.assertIn("if(!bootPaint) tasks.push(load({silent:true}).catch(()=>null));", self.html)
        self.assertIn("else if(!bootFresh) tasks.push(load({silent:true,recovery:true}).catch(()=>null));", self.html)
        self.assertIn("if(!bootPaint){render();renderTopics();renderTrends();void loadGlobalIntelligence(false);}", self.html)
        self.assertIn("if(bootPaint&&lastSuccessfulLoadAt&&lastSuccessfulLoadAt.getTime()===bootSavedAtMs)setSyncBadge(bootCachedLabel,bootFresh?'ok':'warn');", self.html)

    # ------------------------------------------ logout / 401 / account switch
    def test_snapshot_keys_are_wiped_on_logout_session_expiry_and_account_switch(self):
        self.assertIn("const wipeViewSnapshots=()=>{try{const store=window.NexusViewCache?.createSnapshotStore?.({storage:window.localStorage});return store?store.clearAll():0}catch(_){return 0}};", self.html)
        self.assertIn("$('logout').onclick=async()=>{wipeViewSnapshots();await sb.auth.signOut();location.replace('/signup')};", self.html)
        self.assertIn("if(r.status===401)wipeViewSnapshots();", self.html)
        self.assertIn("if(!vr.ok||!wr.ok){wipeViewSnapshots();await sb.auth.signOut();location.replace('/signup?reason=session');return}", self.html)
        self.assertIn("if(!session){\n wipeViewSnapshots();", self.html)
        self.assertIn("const prunePersistedSnapshotsForUser=()=>{const store=getSnapshotStore();if(!store)return 0;try{return store.clearOtherUsers(snapshotUserKey())}catch(_){return 0}};", self.html)
        self.assertIn("prunePersistedSnapshotsForUser();\nconst bootPaint=await hydrateWorkspaceCache();", self.html)

    # ------------------------------------------------------- cache busting
    def test_touched_assets_carry_build_query_cache_buster(self):
        self.assertIn('<link rel="stylesheet" href="/frontend/nexus-simulation.css?v=30">', self.html)
        self.assertIn('<script src="/frontend/nexus-simulation.js?v=30"></script>', self.html)
        self.assertIn('<script src="/frontend/nexus-view-cache.js?v=30"></script>', self.html)
        for name in ("nexus-simulation.css", "nexus-simulation.js", "nexus-view-cache.js"):
            bare = re.findall(r'(?:href|src)="/frontend/' + re.escape(name) + r'(?!\?v=30)"', self.html)
            self.assertEqual(bare, [], f"{name} must be referenced only with ?v=30")
            versioned = re.findall(r'(?:href|src)="/frontend/' + re.escape(name) + r'\?v=30"', self.html)
            self.assertEqual(len(versioned), 1, f"{name} has exactly one versioned tag")

    # --------------------------------------------------------- behaviour
    def _run_node(self, script: str, expected: str) -> None:
        node = shutil.which("node")
        if not node:
            self.skipTest("no Node runtime available")
        completed = subprocess.run(
            [node, str(ROOT / "tests" / script)],
            capture_output=True, text=True, timeout=60, check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn(expected, completed.stdout)

    def test_node_snapshot_store_probe(self):
        self._run_node("test_view_snapshot_store.js", "OK snapshot store probes")

    def test_node_workspace_hydrate_and_boot_probe(self):
        self._run_node("test_view_cache_restore.js", "OK workspace hydrate + boot snapshot restore probes")

    def test_existing_menu_cache_probe_still_passes(self):
        self._run_node("test_view_cache.js", "OK view cache + menu/go + blog queue probes")


if __name__ == "__main__":
    unittest.main()
