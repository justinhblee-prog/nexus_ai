/* Menu re-entry cache (2027-01-02) and the persistent last-loaded snapshot
   store (2027-01-02).

   1) createViewEntryCache — a screen that was already painted is kept for 60
      seconds: coming back to a menu inside that window skips its data loaders
      instead of reading the same lists again. The key carries the workspace id,
      so switching the workspace never hits another workspace's entry, and
      clear() drops every entry at once.

   2) createSnapshotStore — the last loaded workspace data is kept in browser
      storage (localStorage) so a first open, a new window or F5 (F5) paints the
      previous data right away instead of waiting for the server. Key:
        nexus:view-snapshot:v1:{user_id}:{workspace_id}:{slice}
      A snapshot inside the fresh window (TTL, default 15 minutes) is reused
      as-is; an older one is painted first and refreshed once in the background
      (stale-while-revalidate). Snapshots older than the hard max age (7 days)
      are ignored. Tokens, API keys, passwords and similar secrets are stripped
      before anything is written. A missing storage, a corrupt JSON value or a
      QuotaExceededError is swallowed silently so the caller falls back to the
      server.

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

  /* ------------------------------------------------------------------ */
  /* Persistent last-loaded snapshot store (localStorage)                */
  /* ------------------------------------------------------------------ */
  var SNAPSHOT_PREFIX = "nexus:view-snapshot:";
  var SNAPSHOT_VERSION = "v1";
  var SNAPSHOT_TTL_MS = 15 * 60 * 1000;            /* fresh window: skip the first load */
  var SNAPSHOT_MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000; /* older snapshots are ignored */
  var SNAPSHOT_SLICE_MAX_CHARS = 300000;           /* one slice: at most ~300k chars */
  var SNAPSHOT_SCOPE_BUDGET_CHARS = 900000;        /* one user+workspace: ~900k chars */

  /* Names that must never reach browser storage. Match the whole (normalised)
     key so ordinary fields such as "token_count" in analytics stay intact. */
  var SECRET_EXACT = {
    token: 1, secret: 1, password: 1, passwd: 1, pwd: 1, apikey: 1, api_key: 1,
    api_secret: 1, client_secret: 1, authorization: 1, cookie: 1, cookies: 1,
    session: 1, session_id: 1, sessionid: 1, private_key: 1, access_key: 1,
    secret_key: 1, credential: 1, credentials: 1, bearer: 1,
    access_token: 1, refresh_token: 1, id_token: 1, auth_token: 1, plaintext_key: 1
  };
  var SECRET_SUFFIX = /(_token|_secret|_password|_passwd|_api_key|_apikey|_private_key|_access_key|_secret_key|_credential|_credentials|_cookie|_cookies|_authorization|_bearer|_session_id|_plaintext_key)$/;
  var SECRET_COMPACT_SUFFIX = /(accesstoken|refreshtoken|idtoken|authtoken|apikey|apisecret|clientsecret|privatekey|accesskey|secretkey|plaintextkey|sessionid|password|passwd|token|secret|credential|credentials|cookie|authorization|bearer)$/;

  function isSensitiveKey(key) {
    var name = String(key == null ? "" : key).trim().toLowerCase().replace(/-/g, "_");
    if (!name) return false;
    if (Object.prototype.hasOwnProperty.call(SECRET_EXACT, name)) return true;
    var compact = name.replace(/[_-]/g, "");
    return SECRET_SUFFIX.test(name) || SECRET_COMPACT_SUFFIX.test(compact);
  }

  function looksLikeSecretValue(value) {
    var text = String(value).trim();
    if (!text || text.length < 12) return false;
    if (/^Bearer\s+\S+/i.test(text)) return true;
    if (/^eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/.test(text)) return true; /* JWT */
    if (/^(sk|pk|rk|ghp|gho|ghu|ghs|github_pat|xoxb|xoxp|xoxa)[_-][A-Za-z0-9_-]{16,}$/.test(text)) return true;
    return false;
  }

  /* Deep copy of a snapshot payload without secrets, functions or cycles. */
  function sanitizeSnapshotValue(value, depth, seen) {
    var level = depth || 0;
    var stack = seen || [];
    if (value === null) return null;
    var type = typeof value;
    if (type === "string") return looksLikeSecretValue(value) ? undefined : value;
    if (type === "boolean") return value;
    if (type === "number") return isFinite(value) ? value : null;
    if (type !== "object") return undefined; /* undefined, function, symbol, bigint */
    if (level > 14) return undefined;
    if (stack.indexOf(value) >= 0) return undefined; /* cycle */
    stack.push(value);
    var out, i;
    if (Object.prototype.toString.call(value) === "[object Array]") {
      out = [];
      for (i = 0; i < value.length; i += 1) {
        var item = sanitizeSnapshotValue(value[i], level + 1, stack);
        if (item !== undefined) out.push(item);
      }
    } else {
      out = {};
      var keys = Object.keys(value);
      for (i = 0; i < keys.length; i += 1) {
        var key = keys[i];
        if (isSensitiveKey(key)) continue;
        var clean = sanitizeSnapshotValue(value[key], level + 1, stack);
        if (clean !== undefined) out[key] = clean;
      }
    }
    stack.pop();
    return out;
  }

  function createSnapshotStore(options) {
    var opts = options || {};
    var storage = opts.storage;
    if (storage === undefined) {
      try { storage = root.localStorage; } catch (_) { storage = null; }
    }
    var now = typeof opts.now === "function" ? opts.now : function () { return Date.now(); };
    var ttlMs = Number(opts.ttlMs) > 0 ? Number(opts.ttlMs) : SNAPSHOT_TTL_MS;
    var maxAgeMs = Number(opts.maxAgeMs) > 0 ? Number(opts.maxAgeMs) : SNAPSHOT_MAX_AGE_MS;
    var sliceMaxChars = Number(opts.sliceMaxChars) > 0 ? Number(opts.sliceMaxChars) : SNAPSHOT_SLICE_MAX_CHARS;
    var scopeBudgetChars = Number(opts.scopeBudgetChars) > 0 ? Number(opts.scopeBudgetChars) : SNAPSHOT_SCOPE_BUDGET_CHARS;
    var prefix = typeof opts.prefix === "string" && opts.prefix ? opts.prefix : SNAPSHOT_PREFIX;
    var version = typeof opts.version === "string" && opts.version ? opts.version : SNAPSHOT_VERSION;
    var allowedSlices = Array.isArray(opts.allowedSlices) ? opts.allowedSlices.map(String) : null;

    function cleanPart(value) {
      return String(value == null ? "" : value).replace(/:/g, "_");
    }

    function basePrefix(userId, workspaceId) {
      return prefix + version + ":" + cleanPart(userId) + ":" + cleanPart(workspaceId) + ":";
    }

    function key(userId, workspaceId, slice) {
      return basePrefix(userId, workspaceId) + cleanPart(slice);
    }

    function isAllowed(slice) {
      if (slice == null || slice === "") return false;
      if (!allowedSlices) return true;
      return allowedSlices.indexOf(String(slice)) >= 0;
    }

    function hasScope(userId, workspaceId) {
      return userId != null && String(userId) !== "" && workspaceId != null && String(workspaceId) !== "";
    }

    function keysWithPrefix(start) {
      var found = [];
      if (!storage) return found;
      try {
        var total = Number(storage.length || 0);
        for (var i = 0; i < total; i += 1) {
          var name = storage.key(i);
          if (typeof name === "string" && name.indexOf(start) === 0) found.push(name);
        }
      } catch (_) { /* storage cannot be enumerated */ }
      return found;
    }

    function safeGet(name) {
      try { return storage.getItem(name); } catch (_) { return null; }
    }

    function safeRemove(name) {
      try { storage.removeItem(name); return true; } catch (_) { return false; }
    }

    function scopeChars(userId, workspaceId, exceptKey) {
      var start = basePrefix(userId, workspaceId);
      var keys = keysWithPrefix(start);
      var sum = 0;
      for (var i = 0; i < keys.length; i += 1) {
        if (keys[i] === exceptKey) continue;
        var raw = safeGet(keys[i]);
        if (typeof raw === "string") sum += raw.length;
      }
      return sum;
    }

    function evictExpired() {
      var keys = keysWithPrefix(prefix);
      var stamp = now();
      for (var i = 0; i < keys.length; i += 1) {
        var raw = safeGet(keys[i]);
        var stale = true;
        try {
          var parsed = JSON.parse(raw);
          var savedAt = Number(parsed && parsed.savedAt);
          stale = !isFinite(savedAt) || savedAt <= 0 || stamp - savedAt > maxAgeMs;
        } catch (_) { stale = true; }
        if (stale) safeRemove(keys[i]);
      }
    }

    function read(userId, workspaceId, slice) {
      if (!storage || !isAllowed(slice) || !hasScope(userId, workspaceId)) return null;
      var name = key(userId, workspaceId, slice);
      var raw = safeGet(name);
      if (typeof raw !== "string" || !raw) return null;
      var parsed;
      try { parsed = JSON.parse(raw); } catch (_) { safeRemove(name); return null; }
      if (!parsed || typeof parsed !== "object" || !Object.prototype.hasOwnProperty.call(parsed, "payload")) {
        safeRemove(name);
        return null;
      }
      var savedAt = Number(parsed.savedAt);
      if (!isFinite(savedAt) || savedAt <= 0) { safeRemove(name); return null; }
      var ageMs = now() - savedAt;
      if (ageMs < 0) ageMs = 0; /* clock moved back */
      if (ageMs > maxAgeMs) { safeRemove(name); return null; }
      return {
        payload: parsed.payload,
        savedAt: savedAt,
        ageMs: ageMs,
        fresh: ageMs < ttlMs,
        stale: ageMs >= ttlMs
      };
    }

    function write(userId, workspaceId, slice, payload) {
      if (!storage || !isAllowed(slice) || !hasScope(userId, workspaceId)) return false;
      var clean = sanitizeSnapshotValue(payload, 0, []);
      if (clean === undefined) clean = null;
      var serialized;
      try {
        serialized = JSON.stringify({ savedAt: now(), payload: clean });
      } catch (_) { return false; }
      if (typeof serialized !== "string" || serialized.length > sliceMaxChars) return false;
      var name = key(userId, workspaceId, slice);
      if (scopeChars(userId, workspaceId, name) + serialized.length > scopeBudgetChars) return false;
      try {
        storage.setItem(name, serialized);
        return true;
      } catch (_) {
        /* Quota exceeded (or storage disabled): drop expired snapshots and try once more. */
        try { evictExpired(); } catch (_) { /* ignore */ }
        try { storage.setItem(name, serialized); return true; } catch (_) { return false; }
      }
    }

    function remove(userId, workspaceId, slice) {
      if (!storage || !hasScope(userId, workspaceId) || slice == null) return false;
      return safeRemove(key(userId, workspaceId, slice));
    }

    /* Logout, 401 session expiry: every snapshot key goes at once. */
    function clearAll() {
      var keys = keysWithPrefix(prefix);
      var removed = 0;
      for (var i = 0; i < keys.length; i += 1) if (safeRemove(keys[i])) removed += 1;
      return removed;
    }

    /* Account switch: keep only the signed-in user's current-version snapshots. */
    function clearOtherUsers(currentUserId) {
      var current = cleanPart(currentUserId);
      if (!current) return 0;
      var validStart = prefix + version + ":" + current + ":";
      var keys = keysWithPrefix(prefix);
      var removed = 0;
      for (var i = 0; i < keys.length; i += 1) {
        if (keys[i].indexOf(validStart) !== 0) {
          if (safeRemove(keys[i])) removed += 1;
        }
      }
      return removed;
    }

    function readWorkspace(userId, workspaceId, slices) {
      if (!hasScope(userId, workspaceId)) return null;
      var names = Array.isArray(slices) ? slices : [];
      var fields = {};
      var count = 0;
      var newest = 0;
      var oldest = null;
      for (var i = 0; i < names.length; i += 1) {
        var entry = read(userId, workspaceId, names[i]);
        if (!entry) continue;
        fields[names[i]] = entry.payload;
        count += 1;
        if (entry.savedAt > newest) newest = entry.savedAt;
        if (oldest === null || entry.savedAt < oldest) oldest = entry.savedAt;
      }
      if (!count) return null;
      var ageMs = now() - oldest;
      if (ageMs < 0) ageMs = 0;
      return {
        fields: fields,
        count: count,
        complete: count === names.length,
        savedAt: newest,
        oldestSavedAt: oldest,
        ageMs: ageMs,
        fresh: ageMs < ttlMs
      };
    }

    function writeWorkspace(userId, workspaceId, data, slices) {
      if (!data || typeof data !== "object" || !hasScope(userId, workspaceId)) return 0;
      var names = Array.isArray(slices) ? slices : [];
      var saved = 0;
      for (var i = 0; i < names.length; i += 1) {
        var slice = names[i];
        if (!Object.prototype.hasOwnProperty.call(data, slice)) continue;
        if (write(userId, workspaceId, slice, data[slice])) saved += 1;
      }
      return saved;
    }

    return {
      key: key,
      read: read,
      write: write,
      remove: remove,
      clearAll: clearAll,
      clearOtherUsers: clearOtherUsers,
      readWorkspace: readWorkspace,
      writeWorkspace: writeWorkspace,
      evictExpired: evictExpired,
      ttlMs: ttlMs,
      maxAgeMs: maxAgeMs,
      sliceMaxChars: sliceMaxChars,
      scopeBudgetChars: scopeBudgetChars
    };
  }

  var api = {
    TTL_MS: TTL_MS,
    createViewEntryCache: createViewEntryCache,
    SNAPSHOT_PREFIX: SNAPSHOT_PREFIX,
    SNAPSHOT_VERSION: SNAPSHOT_VERSION,
    SNAPSHOT_TTL_MS: SNAPSHOT_TTL_MS,
    SNAPSHOT_MAX_AGE_MS: SNAPSHOT_MAX_AGE_MS,
    SNAPSHOT_SLICE_MAX_CHARS: SNAPSHOT_SLICE_MAX_CHARS,
    SNAPSHOT_SCOPE_BUDGET_CHARS: SNAPSHOT_SCOPE_BUDGET_CHARS,
    isSensitiveKey: isSensitiveKey,
    sanitizeSnapshotValue: sanitizeSnapshotValue,
    createSnapshotStore: createSnapshotStore
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.NexusViewCache = api;
})(typeof window !== "undefined" ? window : globalThis);
