/* NEXUS ↔ AI STUDIO bridge.
 *
 * Pure helpers plus a small fetch wrapper the workspace uses to talk to a
 * standalone AI Studio server. Nothing here starts, installs or configures an
 * AI Studio runtime: it only addresses a server the operator already runs, so
 * the studio project keeps working on its own.
 *
 * Endpoints used (verified against projects/ai_studio app/main.py and
 * app/assets/routes.py):
 *   GET  /health                                  public liveness {ok, version}
 *   GET  /v1/workspaces                           authenticated workspace list
 *   GET  /v1/assets?workspace_id=&kind=image      authenticated asset list
 *   POST /v1/generation-jobs                      authenticated try-on job
 */
(function (global) {
  'use strict';

  var CONFIG_KEY = 'nexus-ai-studio-config';
  var TOKEN_KEY = 'nexus-ai-studio-token';
  /* The deployed AI Studio API (Render) is the default target for the NEXUS
   * workspace; a locally running standalone server stays one preset away for
   * development. */
  var LIVE_BASE_URL = 'https://ai-studio-api-qokk.onrender.com';
  var LOCAL_BASE_URL = 'http://127.0.0.1:8000';
  var DEFAULT_BASE_URL = LIVE_BASE_URL;
  var RECOMMENDED_BASE_URLS = [
    { id: 'live', label: '라이브 AI Studio (Render)', url: LIVE_BASE_URL },
    { id: 'local', label: '로컬 AI Studio 서버', url: LOCAL_BASE_URL }
  ];
  var HEALTH_PATHS = ['/health', '/api/health'];
  var WORKSPACE_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_-]+$/;
  var CATEGORIES = ['auto', 'tops', 'bottoms', 'one-pieces', 'outerwear', 'hat', 'bag'];
  var MODES = ['performance', 'balanced', 'quality'];
  var RESOLUTIONS = ['1k', '2k', '4k'];

  function normalizeBaseUrl(raw) {
    var value = String(raw == null ? '' : raw).trim();
    if (!value) return '';
    var url;
    try {
      url = new URL(value);
    } catch (_) {
      return '';
    }
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return '';
    if (url.username || url.password) return '';
    var path = url.pathname.replace(/\/+$/, '');
    return url.origin + path;
  }

  function healthUrls(baseUrl) {
    var base = normalizeBaseUrl(baseUrl);
    if (!base) return [];
    return HEALTH_PATHS.map(function (path) { return base + path; });
  }

  function withWorkspace(baseUrl, path, workspaceId) {
    var base = normalizeBaseUrl(baseUrl);
    if (!base) throw new Error('AI Studio 서버 URL이 올바르지 않습니다.');
    var url = new URL(base + path);
    if (workspaceId) url.searchParams.set('workspace_id', workspaceId);
    return url.toString();
  }

  function assetListUrl(baseUrl, workspaceId, kind) {
    if (!workspaceId) throw new Error('AI Studio 작업공간 ID가 필요합니다.');
    return withWorkspace(baseUrl, '/v1/assets', workspaceId) + '&kind=' + encodeURIComponent(kind || 'image');
  }

  function jobListUrl(baseUrl, workspaceId, limit) {
    if (!workspaceId) throw new Error('AI Studio 작업공간 ID가 필요합니다.');
    return withWorkspace(baseUrl, '/v1/generation-jobs', workspaceId) + '&limit=' + Number(limit || 10);
  }

  function generationJobsUrl(baseUrl) {
    return withWorkspace(baseUrl, '/v1/generation-jobs');
  }

  function workspaceListUrl(baseUrl) {
    return withWorkspace(baseUrl, '/v1/workspaces');
  }

  function isHttpUrl(value) {
    var text = String(value == null ? '' : value).trim();
    if (!text) return false;
    try {
      var url = new URL(text);
      return url.protocol === 'https:' || url.protocol === 'http:';
    } catch (_) {
      return false;
    }
  }

  /* Builds the request body the AI Studio API accepts, refusing anything the
   * server would reject so the user sees the reason before the round trip. */
  function buildGenerationJob(input) {
    var source = input || {};
    var workspaceId = String(source.workspaceId || '').trim();
    if (!WORKSPACE_ID_PATTERN.test(workspaceId)) {
      throw new Error('AI Studio 작업공간 ID를 2자 이상 영문·숫자로 입력하세요.');
    }
    var modelUrl = String(source.modelUrl || '').trim();
    var garmentUrl = String(source.garmentUrl || '').trim();
    if (!isHttpUrl(modelUrl)) throw new Error('모델 이미지 URL은 http(s) 주소여야 합니다.');
    if (!isHttpUrl(garmentUrl)) throw new Error('착장 이미지 URL은 http(s) 주소여야 합니다.');
    var category = CATEGORIES.indexOf(source.category) >= 0 ? source.category : 'auto';
    var mode = MODES.indexOf(source.mode) >= 0 ? source.mode : 'balanced';
    var resolution = RESOLUTIONS.indexOf(source.resolution) >= 0 ? source.resolution : '2k';
    var prompt = String(source.prompt || '').trim().slice(0, 500);
    var body = {
      workspace_id: workspaceId,
      model_image_url: modelUrl,
      garment_image_url: garmentUrl,
      category: category,
      mode: mode,
      resolution: resolution,
      output_format: 'png'
    };
    if (prompt) body.prompt = prompt;
    return body;
  }

  /* Studio lookbook / try-on image slot. Fashion content gets a try-on slot
   * (model + garment image) while living/appliance content gets a product
   * lookbook slot; the returned preset fills the AI Studio generation form so
   * the image can be generated and attached to the blog package in one click. */
  var LOOKBOOK_SLOTS = {
    tryon: { key: 'tryon', label: '시착 이미지', emoji: '👗' },
    lookbook: { key: 'lookbook', label: '화보 이미지', emoji: '📸' }
  };
  function buildLookbookSlot(input) {
    var source = input || {};
    var text = [source.topic, source.title, source.category, source.revenue_category].filter(Boolean).join(' ').toLowerCase();
    var isFashion = source.revenue_category === 'fashion_beauty' || /(패션|뷰티|화장품|스킨케어|메이크업|코디|스타일링|하울|착용|패딩|코트|니트|가디건|원피스|스커트|청바지|팬츠|스니커즈|운동화|부츠|가방|향수|립스틱|무신사|ootd|fashion|beauty|outfit)/.test(text);
    var isLiving = source.revenue_category === 'living_appliance' || /(가습기|공기청정기|제습기|청소기|에어프라이어|커피머신|무드등|조명|인테리어|가구|침구|이불|매트리스|주방|생활|꿀템|가전|living|appliance|interior|home gadget)/.test(text);
    var explicitSlot = String(source.slot || '').trim().toLowerCase();
    var slot = explicitSlot === 'tryon' || explicitSlot === 'lookbook' ? explicitSlot : (isFashion ? 'tryon' : 'lookbook');
    var contentType = slot === 'tryon' ? 'fashion' : isLiving ? 'living' : (isFashion ? 'fashion' : 'general');
    var category = 'auto';
    if (slot === 'tryon') {
      if (/원피스/.test(text)) category = 'one-pieces';
      else if (/(패딩|코트|재킷|자켓|니트|가디건|상의|맨투맨|후드|아우터|outerwear)/.test(text)) category = 'outerwear';
      else if (/(바지|팬츠|청바지|스커트|레깅스|하의)/.test(text)) category = 'bottoms';
      else if (/(모자|비니|캡)/.test(text)) category = 'hat';
      else if (/(가방|크로스백)/.test(text)) category = 'bag';
      else if (/(셔츠|블라우스|티셔츠|tops)/.test(text)) category = 'tops';
    }
    var topic = String(source.topic || source.title || '콘텐츠').trim();
    var prompt = slot === 'tryon'
      ? topic + ' 아이템을 착용한 모델의 스튜디오 시착 화보, 자연광, 깔끔한 배경, 의류 디테일 강조'
      : isLiving
        ? topic + ' 제품이 잘 보이는 미니멀 생활 공간 화보, 따뜻한 자연광, 실제 사용 장면'
        : topic + ' 주제를 설명하는 깔끔한 화보 이미지';
    return {
      slot: slot,
      slot_label: LOOKBOOK_SLOTS[slot].label,
      emoji: LOOKBOOK_SLOTS[slot].emoji,
      content_type: contentType,
      category: category,
      prompt: prompt.slice(0, 500),
      requires_model: slot === 'tryon',
      requires_garment: slot === 'tryon',
      reason: slot === 'tryon'
        ? 'AI Studio 시착 이미지를 블로그 본문·썸네일에 연결'
        : isLiving
          ? '리빙·가전 콘텐츠 → AI Studio 화보 이미지를 비교표·본문에 연결'
          : '일반 콘텐츠 → AI Studio 화보 이미지를 대표 이미지로 연결'
    };
  }
  function slotOfAsset(asset) {
    var slot = String(asset && asset.slot || '').trim().toLowerCase();
    return LOOKBOOK_SLOTS[slot] ? LOOKBOOK_SLOTS[slot] : null;
  }

  function describeFailure(status, detail) {
    var text = String(detail == null ? '' : detail).slice(0, 300);
    if (status === 401 || status === 403) {
      return 'AI Studio가 이 요청을 거부했습니다 (HTTP ' + status + '). 설정에서 AI Studio 액세스 토큰을 확인하세요.' + (text ? ' · ' + text : '');
    }
    if (status === 404) return 'AI Studio에서 요청한 경로를 찾지 못했습니다 (HTTP 404). 서버 주소와 버전을 확인하세요.';
    if (status === 422) return 'AI Studio가 요청 형식을 거부했습니다 (HTTP 422). 입력 값을 확인하세요.' + (text ? ' · ' + text : '');
    if (status === 0 || status == null) {
      return 'AI Studio 서버에 연결하지 못했습니다. 서버 실행 여부와 CORS 허용 출처(APP_CORS_ORIGINS)를 확인하세요.';
    }
    return 'AI Studio 요청이 실패했습니다 (HTTP ' + status + ').' + (text ? ' · ' + text : '');
  }

  function readConfig(storages) {
    var local = (storages && storages.localStorage) || null;
    var session = (storages && storages.sessionStorage) || null;
    var config = { baseUrl: DEFAULT_BASE_URL, token: '' };
    try {
      if (local) {
        var raw = local.getItem(CONFIG_KEY);
        if (raw) {
          var parsed = JSON.parse(raw);
          if (parsed && parsed.base_url) config.baseUrl = normalizeBaseUrl(parsed.base_url) || DEFAULT_BASE_URL;
        }
      }
    } catch (_) { /* corrupt or blocked storage falls back to the default */ }
    try {
      if (session) {
        var token = session.getItem(TOKEN_KEY);
        if (token) config.token = String(token);
      }
    } catch (_) { /* session storage may be unavailable in private modes */ }
    return config;
  }

  function writeConfig(config, storages) {
    var source = config || {};
    var baseUrl = normalizeBaseUrl(source.baseUrl);
    if (!baseUrl) throw new Error('AI Studio 서버 URL은 http(s) 주소여야 합니다.');
    var local = (storages && storages.localStorage) || null;
    var session = (storages && storages.sessionStorage) || null;
    if (local) local.setItem(CONFIG_KEY, JSON.stringify({ base_url: baseUrl }));
    if (session) {
      if (source.token) session.setItem(TOKEN_KEY, String(source.token));
      else session.removeItem(TOKEN_KEY);
    }
    return { baseUrl: baseUrl, token: String(source.token || '') };
  }

  function clearConfig(storages) {
    var local = (storages && storages.localStorage) || null;
    var session = (storages && storages.sessionStorage) || null;
    if (local) local.removeItem(CONFIG_KEY);
    if (session) session.removeItem(TOKEN_KEY);
  }

  function authHeaders(token) {
    return token ? { Authorization: 'Bearer ' + token } : {};
  }

  /* Tries /health first and /api/health second, exactly as documented for the
   * standalone server. Any network/CORS failure is reported, never thrown. */
  async function checkHealth(baseUrl, options) {
    var settings = options || {};
    var fetchImpl = settings.fetchImpl || (typeof fetch === 'function' ? fetch : null);
    var urls = healthUrls(baseUrl);
    if (!urls.length) return { connected: false, endpoint: null, version: null, error: 'AI Studio 서버 URL이 올바르지 않습니다.' };
    if (!fetchImpl) return { connected: false, endpoint: null, version: null, error: '이 브라우저에서 연결 확인을 지원하지 않습니다.' };
    var failures = [];
    for (var i = 0; i < urls.length; i += 1) {
      var endpoint = urls[i];
      var controller = typeof AbortController === 'function' ? new AbortController() : null;
      var timer = controller ? setTimeout(function () { controller.abort(); }, Number(settings.timeoutMs || 5000)) : null;
      try {
        var response = await fetchImpl(endpoint, {
          method: 'GET',
          mode: 'cors',
          credentials: 'omit',
          cache: 'no-store',
          signal: controller ? controller.signal : undefined,
          headers: authHeaders(settings.token)
        });
        if (timer) clearTimeout(timer);
        if (!response.ok) {
          failures.push({ endpoint: endpoint, status: response.status });
          continue;
        }
        var body = await response.json().catch(function () { return {}; });
        return {
          connected: true,
          endpoint: endpoint,
          version: body && body.version ? String(body.version) : null,
          ok: body && body.ok !== false
        };
      } catch (error) {
        if (timer) clearTimeout(timer);
        failures.push({ endpoint: endpoint, status: 0, message: String(error && error.message || error) });
      }
    }
    return {
      connected: false,
      endpoint: null,
      version: null,
      error: describeFailure(failures.length ? failures[failures.length - 1].status : 0),
      failures: failures
    };
  }

  /* True placeholders, never a copy of real assets: the panel marks them as a
   * sample preview so an unconnected server still shows the layout. */
  function sampleAssets() {
    return [
      { asset_id: 'sample-lookbook-01', asset_kind: 'image', label: '샘플 착장 A', caption: '미니멀 재킷 · 스튜디오 조명', tone: 'slate', sample: true },
      { asset_id: 'sample-lookbook-02', asset_kind: 'image', label: '샘플 착장 B', caption: '스트리트 셋업 · 골든 아워', tone: 'amber', sample: true },
      { asset_id: 'sample-lookbook-03', asset_kind: 'image', label: '샘플 착장 C', caption: '시티 데일리 · 소프트 톤', tone: 'emerald', sample: true }
    ];
  }

  global.NEXUS_AI_STUDIO = {
    CONFIG_KEY: CONFIG_KEY,
    TOKEN_KEY: TOKEN_KEY,
    LIVE_BASE_URL: LIVE_BASE_URL,
    LOCAL_BASE_URL: LOCAL_BASE_URL,
    DEFAULT_BASE_URL: DEFAULT_BASE_URL,
    RECOMMENDED_BASE_URLS: RECOMMENDED_BASE_URLS.slice(),
    LOOKBOOK_SLOTS: LOOKBOOK_SLOTS,
    HEALTH_PATHS: HEALTH_PATHS.slice(),
    CATEGORIES: CATEGORIES.slice(),
    MODES: MODES.slice(),
    RESOLUTIONS: RESOLUTIONS.slice(),
    normalizeBaseUrl: normalizeBaseUrl,
    healthUrls: healthUrls,
    assetListUrl: assetListUrl,
    jobListUrl: jobListUrl,
    generationJobsUrl: generationJobsUrl,
    workspaceListUrl: workspaceListUrl,
    isHttpUrl: isHttpUrl,
    buildGenerationJob: buildGenerationJob,
    buildLookbookSlot: buildLookbookSlot,
    slotOfAsset: slotOfAsset,
    describeFailure: describeFailure,
    readConfig: readConfig,
    writeConfig: writeConfig,
    clearConfig: clearConfig,
    authHeaders: authHeaders,
    checkHealth: checkHealth,
    sampleAssets: sampleAssets
  };
})(window);
