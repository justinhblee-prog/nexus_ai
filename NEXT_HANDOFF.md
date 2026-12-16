# nexus_ai 다음 주기 인수인계 (2026-12-16, 4번째 주기)

## 현재 상태
- 저장소: `justinhblee-prog/nexus_ai`
- 로컬 작업 브랜치: `work/nexus-207`. 원격 브랜치 `feat/nexus-integrated-studio-subtitle-runtime-20261216`(PR #207, Draft/Open/Unmerged)로 fast-forward push 완료했습니다.
- 이번 주기 애플리케이션/테스트 커밋: `c7663c4b`(원격 head). 이 문서와 ledger를 기록하는 문서 전용 커밋이 그 뒤에 올라갑니다.
- **워크플로 파일 권한 제약(재확인)**: 이번 주기에도 `.github/workflows/nexus-ui-checks.yml` 1줄 변경(`node --check frontend/studio-cue-state.js`)을 포함한 푸시가 `without workflows permission`으로 거부되었습니다. 해당 줄이 포함된 최신 트리는 로컬 브랜치 `backup/workflow-change-c7663c4b`(`a7a8f27e`)에 보존했고, 이전 주기의 `backup/workflow-change`(`7dc1a175`)도 유지합니다. GitHub 연결에 workflows 쓰기 권한이 열리면 그 줄을 반영해 주세요.
- 로컬 테스트 환경: `/workspace/.venv-nexus` (Python 3.12, requirements 설치됨), Node `/workspace/tmp/node-v22.14.0-linux-x64/bin/node`, `TMPDIR=/workspace/.tmp` 필수(/가 tmpfs 1M).
- 로컬 검증: `NEXUS_AUTH_ENABLED=true python -m unittest discover -s tests -p "test_*.py"` → **1,380 tests OK** (이번 주기 시작 baseline 1,376). `node --check` on `frontend/i18n.js`, `frontend/studio-cue-state.js`, `workspace.html` inline script 모두 통과.
- exact-head CI (`c7663c4b`): NEXUS validation run `49747765592` SUCCESS(1,380 Python tests + frontend syntax), NEXUS UI/runtime run `49747765541` SUCCESS(validate, real MP4 render integration, Windows encrypted backup/isolated restore), Graphify run `49747765623` SUCCESS. push-event runs `49747757481`, `49747757704` SUCCESS.

## 이번 주기 완료 (4번째 주기)
1. **미저장 자막 편집 판정을 서버 저장 스냅샷 기준으로 변경**
   - `frontend/studio-cue-state.js`: `captionCueSnapshot(tracks)` 추가 — 언어별 첫 caption 트랙의 큐를 detached 사본으로 캡처(원본 트랙을 나중에 바꿔도 영향 없음).
   - `workspace.html`: `studioCueRowsDirty()`가 in-memory caption track이 아니라 마지막으로 불러오거나 저장에 성공한 revision의 `studioSavedCues[언어]`와 화면 초안을 비교합니다. 큐 추가/삭제/가져오기/실패한 저장처럼 in-memory track만 먼저 바뀌던 경로에서 dirty가 false로 돌아가 가드가 우회되고 전환·재로드·클립 명령 시 편집이 사라지던 결함을 수정했습니다.
   - `rememberStudioSavedCues`는 프로젝트 로드, 저장 성공, 타임라인 명령 성공 뒤에만 갱신합니다. 트랙 전환에서 버리기를 확인하면 `restoreStudioSavedCues`로 in-memory track도 스냅샷으로 되돌립니다.
2. **SRT/VTT 가져오기·트랙 추가 가드**
   - 가져오기 시 기존 구간 또는 미저장 편집이 있으면 교체 확인, 취소하면 기존 자막 유지 + 상태 문구 표시. 파일을 읽는 동안 프로젝트/언어가 바뀌면 적용하지 않고 오류를 표시합니다.
   - `언어 트랙 추가` 버튼은 `syncStudioCueDrafts()`로 미저장 편집을 보존한 뒤 다시 그립니다.
3. **다른 편집 경로의 초안 보존과 stale 응답 가드**
   - 타임라인 클립 명령(move/trim/split/delete)이 미저장 자막 초안을 덮어쓰지 않고 명령 결과 위에 다시 적용합니다.
   - 미디어 업로드는 시작 시 초안을 동기화해 실패 시 복원본에 포함합니다. 같은 프로젝트를 다시 클릭해도 미저장 편집이 있으면 확인합니다.
   - `loadStudioProject`에 `studioProjectLoadRequestId` stale 응답 무시, 저장·명령 응답의 프로젝트/워크스페이스 변경 가드 추가. 새 프로젝트 생성 시 자막 언어 선택을 `ko`로 초기화.
4. 새 안내 문구 KO/EN/JA 사전 추가 및 테스트
   - `tests/test_studio_cue_state.py`: `captionCueSnapshot` detached 사본·언어 우선순위, add→dirty→save→clean→edit→dirty→restore 시나리오 Node 실행, 가져오기/트랙 추가/업로드/클립 명령/재로드 가드 마커.
   - `tests/test_workspace_dynamic_localization.py`: 새 가드 문구 EN/JA 및 `가져오기 실패: 프로젝트가 변경되어 자막을 가져오지 않았습니다.` 조합 렌더링 검증.

## 판정: 내부 작업 완료 · 외부/수동 검증 대기
- open issue(#54, #24, #2, #3, #4)와 open Draft PR(#207 포함)을 재조회하고 이번 주기 Studio 편집 경로를 점검한 결과, 누적 후보(#207)에서 외부 한도/권한/수동 실기기 검증 외에 추가로 개발·수정할 내부 결함은 이번 주기 수정분 외에 확인되지 않았습니다. **내부 작업 완료 · 외부/수동 검증 대기** 상태이므로 메인에서 5분 주기를 일시정지해도 됩니다.
- 남은 항목은 모두 외부 한도/사용자 조치입니다.
  1. GitHub 연결 `workflows` 쓰기 권한(워크플로 1줄 반영) — 위 제약 참조.
  2. Vercel 무료 일일 100배포 한도(HTTP 402 `api-deployments-free-per-day`), Cloudflare Workers Builds(Wrangler 설정 없음).
  3. 인증된 실제 세션 수동 acceptance(호스팅 Studio 저장/재불러오기·비공개 미디어 수명주기, Global Intelligence 400 재현, Windows/Ollama/WhisperX/Qwen3-TTS 기기 검증, 명시적으로 허용된 비공개 전용 YouTube E2E).
  4. Owner 승인 live Supabase 마이그레이션 적용 및 별도 승인 trend-worker 활성화.

## 안전 규칙 (AGENTS.md / 이슈 #24)
- main 직접 수정·PR merge·Production 배포·live Supabase 변경·worker activation·실제 업로드·유료 API/인프라 호출 금지.
- 모든 PR Draft/Open/Unmerged 유지, force-push/history rewrite 금지.
- 실행하지 않은 테스트/CI를 통과했다고 기록하지 않음. 로컬 테스트는 통과했고, push 후 exact-head CI 결과를 확인해 PR #207 본문에 기록합니다.
