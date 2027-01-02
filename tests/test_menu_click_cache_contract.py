"""Contract + behavioural checks for the 2027-01-02 menu re-entry cache (build 28).

A menu click keeps the screen it already painted for 60 seconds: coming back to
the same workspace+view does not read the same API lists again. Force refresh
buttons and every save/approve/reject/connect/delete/create action read fresh
data, a workspace switch drops the cache, and `cache: 'no-store'` stays on the
network layer (only duplicate app-level reads are suppressed).
"""
from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class MenuClickCacheContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.cache_js = (ROOT / "frontend" / "nexus-view-cache.js").read_text(encoding="utf-8")

    # ------------------------------------------------- view-entry cache wiring
    def test_view_cache_module_is_wired_before_the_workspace_script(self):
        # ?v=29 busts the browser's copy of the cache module after this release
        tag = '<script src="/frontend/nexus-view-cache.js?v=29"></script>'
        self.assertIn(tag, self.html)
        self.assertLess(
            self.html.index(tag),
            self.html.index("const viewEntryCache=window.NexusViewCache.createViewEntryCache();"),
        )
        self.assertIn("var TTL_MS = 60000;", self.cache_js)
        self.assertIn("root.NexusViewCache = api;", self.cache_js)

    def test_go_skips_tab_loaders_inside_60s_and_honours_force(self):
        self.assertIn("function go(name){const goOptions=arguments[1]||{},goForce=goOptions.force===true||goOptions.forceRefresh===true,entryFresh=!goForce&&isViewEntryFresh(name);", self.html)
        self.assertIn("if(name==='settings'){syncSettings();if(!entryFresh)void loadSocialAccounts(goForce)}", self.html)
        self.assertIn("if(name==='operations'||name==='review'){if(!entryFresh)void loadApprovalGovernance(goForce)}", self.html)
        self.assertIn("if(name==='review'||name==='publishing'){if(!entryFresh)void loadReviewBlogQueue(300000)}markViewEntryRead(name);", self.html)
        # the key carries the workspace id, so another workspace never reuses the entry
        self.assertIn("const viewEntryKey=name=>String(active&&active.workspace_id||'')+'|'+String(name||'');", self.html)
        self.assertIn("const isViewEntryFresh=name=>viewEntryCache.isFresh(viewEntryKey(name));", self.html)
        self.assertIn("const markViewEntryRead=name=>viewEntryCache.mark(viewEntryKey(name));", self.html)
        self.assertIn("function invalidateViewEntryCache(){viewEntryCache.clear()}", self.html)

    def test_workspace_switch_invalidates_every_tab_entry_cache(self):
        self.assertIn("clearWorkspaceDataCache();invalidateViewEntryCache();socialAccountsCacheKey='';socialAccountsCacheAt=0;socialAccountsInFlight=null;approvalGovernanceCacheKey='';approvalGovernanceCacheAt=0;approvalGovernanceInFlight=null;reviewBlogRead={ws:'',at:0};reviewBlogInFlight=null;tiktokInboxCacheKey='';tiktokInboxCacheAt=0;instagramPublishCacheKey='';instagramPublishCacheAt=0;", self.html)
        # the existing workspace-switch flow keeps working for the new workspace
        self.assertIn("await loadSocialAccounts();await load()", self.html)

    # --------------------------------------------- loader caches stay intact
    def test_existing_60s_loader_caches_are_kept(self):
        self.assertIn("if(!force&&cacheKey===approvalGovernanceCacheKey&&Date.now()-approvalGovernanceCacheAt<60000)return;", self.html)
        self.assertIn("if(!force&&workspaceId===socialAccountsCacheKey&&Date.now()-socialAccountsCacheAt<60000", self.html)
        self.assertIn("loadReviewBlogQueue(300000)", self.html)
        self.assertIn("reviewBlogRead.at<maxAgeMs", self.html)

    def test_cache_no_store_stays_on_the_network_layer(self):
        self.assertIn("fetchWithTimeout(path,{...requestOptions,headers:{...headers,...(requestOptions.headers||{})},cache:'no-store'},timeoutMs)", self.html)
        self.assertIn("credentials:'omit',cache:'no-store'", self.html)

    # ------------------------------------------- duplicate / failure handling
    def test_render_uses_the_blog_queue_ttl_instead_of_forcing_it(self):
        self.assertIn("renderWorkflowBridge();void loadReviewBlogQueue(60000);window.NexusConsoleV3?.sync?.();window.NexusProductionBoard?.render?.();", self.html)
        self.assertNotIn("renderWorkflowBridge();void loadReviewBlogQueue();window.NexusConsoleV3?.sync?.();window.NexusProductionBoard?.render?.();", self.html)

    def test_instagram_publish_variants_are_cached_for_60s_per_workspace(self):
        self.assertIn("let instagramPublishRequestId=0,instagramPublishCacheKey='',instagramPublishCacheAt=0,instagramPublishLoading=false;", self.html)
        self.assertIn("async function loadInstagramPublishVariants(force){", self.html)
        self.assertIn("if(!force&&workspaceId===instagramPublishCacheKey&&Date.now()-instagramPublishCacheAt<60000&&(instagramPublishLoading||list.dataset.instagramLoaded===workspaceKey))return;", self.html)
        self.assertIn("list.innerHTML=cards+historyCards;list.dataset.instagramLoaded=workspaceKey;", self.html)
        # post-publish advance re-reads the list
        self.assertIn("void loadInstagramPublishVariants(true);", self.html)

    def test_review_blog_queue_joins_in_flight_and_does_not_cache_failure(self):
        self.assertIn("let reviewBlogRead={ws:'',at:0},reviewBlogInFlight=null;", self.html)
        self.assertIn("if(reviewBlogInFlight&&reviewBlogInFlight.ws===workspaceId){", self.html)
        self.assertIn("if(Number(maxAgeMs)>0)return reviewBlogInFlight.promise;", self.html)
        self.assertIn("reviewBlogInFlight={ws:workspaceId,promise:run};", self.html)

    def test_social_accounts_guard_in_flight_and_do_not_cache_partial_failure(self):
        self.assertIn("let socialAccountsCacheKey='',socialAccountsCacheAt=0,socialAccountsInFlight=null;", self.html)
        self.assertIn("if(!force&&socialAccountsInFlight&&socialAccountsInFlight.ws===String(active.workspace_id)&&socialAccountsInFlight.requestId===socialAccountsRequestId)return;", self.html)
        self.assertIn("if(errors.length){socialAccountsCacheKey='';socialAccountsCacheAt=0}", self.html)

    def test_governance_joins_in_flight_waits_for_force_and_does_not_cache_failure(self):
        self.assertIn("let approvalGovernanceCacheKey='',approvalGovernanceCacheAt=0,approvalGovernanceInFlight=null;", self.html)
        self.assertIn("if(approvalGovernanceInFlight&&approvalGovernanceInFlight.ws===cacheKey){", self.html)
        self.assertIn("const promise=loadApprovalGovernanceData(cacheKey).finally(", self.html)
        self.assertIn("if(approvalGovernanceCacheKey===cacheKey){approvalGovernanceCacheKey='';approvalGovernanceCacheAt=0}", self.html)

    def test_tiktok_failure_is_not_cached_and_post_send_refresh_is_forced(self):
        self.assertIn("if(result.delivery_id){await loadTikTokInboxVariants(true)}", self.html)
        self.assertIn("tiktokInboxCacheKey='';tiktokInboxCacheAt=0;list.innerHTML='<div class=\"empty\">'+esc(error.message||'TikTok 승인 콘텐츠를 불러오지 못했습니다.')+'</div>'", self.html)

    # --------------------------------------------------- actions force fresh
    def test_mutations_after_save_approve_reject_connect_delete_create_read_fresh(self):
        # trend review approve/reject, delegation revoke, policy save, delegation create
        self.assertIn("await loadApprovalGovernance(true);await load()", self.html)
        self.assertIn("say('위임 권한을 회수했습니다.');await loadApprovalGovernance(true)", self.html)
        self.assertIn("say('승인 정책을 워크스페이스 서버에 저장했습니다.');await loadApprovalGovernance(true)", self.html)
        self.assertIn("say('범위가 제한된 승인 위임을 저장했습니다.');await loadApprovalGovernance(true)", self.html)
        # accounts connect / disconnect / manual create / delete already force
        self.assertIn("$('refresh-accounts').onclick=()=>loadSocialAccounts(true);", self.html)
        self.assertIn("await loadSocialAccounts(true);say((labels[item.provider]||'SNS')+' 계정 연결을 해제했습니다.')", self.html)
        # blog draft register and decide read the queue without TTL
        self.assertIn("await refreshPublishReports();void loadReviewBlogQueue()", self.html)
        self.assertIn("await loadReviewBlogQueue();\n}", self.html)

    def test_explicit_refresh_buttons_force_the_visible_tab_data(self):
        self.assertIn("$('refresh').onclick=load;", self.html)
        self.assertIn("$('refresh-ops').onclick=()=>load({force:true});", self.html)
        self.assertIn("function refreshActiveViewData(){", self.html)
        self.assertIn("if(view==='review')return Promise.allSettled([loadApprovalGovernance(true),loadReviewBlogQueue(0)]);", self.html)
        self.assertIn("if(view==='publishing')return Promise.allSettled([loadReviewBlogQueue(0),loadTikTokInboxVariants(true),loadInstagramPublishVariants(true)]);", self.html)
        self.assertIn("if(forceRefresh)await refreshActiveViewData();", self.html)

    # --------------------------------------------------------- behaviour test
    def test_node_probe_executes_60s_reclick_zero_calls_switch_and_force(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("no Node runtime available")
        completed = subprocess.run(
            [node, str(ROOT / "tests" / "test_view_cache.js")],
            capture_output=True, text=True, timeout=60, check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("OK view cache + menu/go + blog queue probes", completed.stdout)


if __name__ == "__main__":
    unittest.main()
