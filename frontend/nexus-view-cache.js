/* Menu re-entry cache (2027-01-02).
   A screen that was already painted is kept for 60 seconds: coming back to a
   menu inside that window skips its data loaders instead of reading the same
   lists again. The key carries the workspace id, so switching the workspace
   never hits another workspace's entry, and clear() drops every entry at once
   (workspace switch, explicit force refresh, save/approve/reject/connect/delete).

   Pure helper: the clock is read through Date.now at call time so Node tests
   can drive it with a fake clock. No network, no DOM. */
(function (root) {
  "use strict";

  var TTL_MS = 60000;

  function createViewEntryCache(options) {
    var ttlMs = options && Number(options.ttlMs) > 0 ? Number(options.ttlMs) : TTL_MS;
    var now = options && typeof options.now === "function" ? options.now : function () { return Date.now(); };
    var readAt = {};

    function isFresh(key) {
      var at = Number(readAt[key] || 0);
      return at > 0 && now() - at < ttlMs;
    }

    function mark(key) {
      readAt[key] = now();
    }

    function clear(key) {
      if (typeof key === "string" && key) delete readAt[key];
      else readAt = {};
    }

    function age(key) {
      var at = Number(readAt[key] || 0);
      return at > 0 ? now() - at : null;
    }

    return { isFresh: isFresh, mark: mark, clear: clear, age: age, ttlMs: ttlMs };
  }

  var api = { TTL_MS: TTL_MS, createViewEntryCache: createViewEntryCache };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.NexusViewCache = api;
})(typeof window !== "undefined" ? window : globalThis);
