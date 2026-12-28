/* 영상 업로드 전 '사용 권리' 확인.
   스튜디오 미디어 업로드(#studio-media-upload)에서 영상 파일을 올릴 때,
   (1) 사용 권리가 있다는 체크와 (2) 출처/제작자 입력이 없으면 업로드를 막는다.
   - 다른 사람의 영상을 내려받아 올리는 용도가 아니라, 직접 만든 영상·라이선스가 있는 영상·
     제작자 허락을 받은 영상을 해설과 함께 편집하기 위한 확인 절차다.
   - 입력값은 이 브라우저 세션(sessionStorage)에 업로드 기록으로만 남는다. 서버 저장은 하지 않는다. */
(function () {
  "use strict";
  var BOX_ID = "nx-rights-gate";
  var KEY = "nexus_source_rights_log";

  function css() {
    if (document.getElementById("nx-rights-css")) return;
    var s = document.createElement("style");
    s.id = "nx-rights-css";
    s.textContent =
      "#nx-rights-gate{margin:8px 0;padding:10px 12px;border:1px solid #d8d9e6;border-radius:12px;background:#f7f6ff;font-size:13px}" +
      "#nx-rights-gate label{display:flex;gap:8px;align-items:flex-start;margin:4px 0}" +
      "#nx-rights-gate input[type=text]{width:100%;max-width:420px;padding:6px 8px;border:1px solid #bdb8ea;border-radius:8px;font:inherit}" +
      "#nx-rights-gate .nxr-err{margin:4px 0 0;color:#b00020;font-weight:700;display:none}" +
      "#nx-rights-gate .nxr-hint{margin:4px 0 0;color:#555}";
    document.head.appendChild(s);
  }

  function mount() {
    if (document.getElementById(BOX_ID)) return;
    var file = document.getElementById("studio-media-file");
    if (!file || !file.parentElement) return;
    css();
    var box = document.createElement("div");
    box.id = BOX_ID;
    box.innerHTML =
      '<label><input type="checkbox" id="nx-rights-ok"> <span>영상을 올릴 때만 확인: 이 영상은 직접 촬영·제작했거나, 사용 라이선스가 있거나, 제작자의 허락을 받았습니다.</span></label>' +
      '<label style="display:block">출처 · 제작자 (영상 업로드 시 필수)<br><input type="text" id="nx-rights-source" maxlength="120" placeholder="예: 내 채널 촬영본 / 제작자 이름 + 허락 받은 방법"></label>' +
      '<p class="nxr-hint">다른 사람의 영상을 내려받아 올리는 용도가 아닙니다. 남의 영상은 \'원본 재생\'(공식 임베드)로 보여 주세요.</p>' +
      '<p class="nxr-err" id="nx-rights-err" role="alert">권리 확인 체크와 출처를 입력해야 영상을 올릴 수 있습니다.</p>';
    file.parentElement.parentElement.insertBefore(box, file.parentElement);
  }

  function selectedIsVideo() {
    var f = document.getElementById("studio-media-file");
    var file = f && f.files && f.files[0];
    return !!(file && /^video\//.test(file.type || ""));
  }

  document.addEventListener("click", function (e) {
    var t = e.target instanceof Element ? e.target.closest("#studio-media-upload") : null;
    if (!t || !selectedIsVideo()) return;
    var ok = document.getElementById("nx-rights-ok");
    var src = document.getElementById("nx-rights-source");
    var err = document.getElementById("nx-rights-err");
    var pass = ok && ok.checked && src && src.value.trim().length >= 2;
    if (!pass) {
      e.preventDefault();
      e.stopImmediatePropagation();
      if (err) err.style.display = "block";
      return;
    }
    if (err) err.style.display = "none";
    try {
      var log = JSON.parse(sessionStorage.getItem(KEY) || "[]");
      var file = document.getElementById("studio-media-file").files[0];
      log.push({ name: file.name, source: src.value.trim(), at: new Date().toISOString() });
      sessionStorage.setItem(KEY, JSON.stringify(log.slice(-50)));
    } catch (error) { /* storage is optional */ }
  }, true);

  var timer = null;
  function start() {
    mount();
    new MutationObserver(function () { clearTimeout(timer); timer = setTimeout(mount, 300); }).observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
