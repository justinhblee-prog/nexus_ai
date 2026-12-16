# nexus_ai 다음 주기 인수인계 (2026-12-16, 3번째 주기)

## 현재 상태
- 저장소: `justinhblee-prog/nexus_ai`
- 로컬 작업 브랜치: `work/nexus-207`(현재 `6821ad90`). 원격 브랜치 `feat/nexus-integrated-studio-subtitle-runtime-20261216`(PR #207, Draft/Open/Unmerged)로 fast-forward push 완료했습니다.
- 원격 head: `6821ad90`. 원격 브랜치에는 이전 remote head `8bcf62cc` 위에 `dedced0d`, `4540e259`, `6821ad90` 3개 커밋이 올라가 있습니다.
- **워크플로 파일 권한 제약**: GitHub App 연결에 `workflows` 권한이 없어 `.github/workflows/nexus-ui-checks.yml` 1줄 변경(`node --check frontend/studio-cue-state.js`)이 포함된 푸시가 거부되었습니다. 그래서 푸시한 체인에서는 이 워크플로 파일 변경만 제외했고, 해당 변경을 포함한 전체 트리는 로컬 브랜치 `backup/workflow-change`(`7dc1a175`)에 보존했습니다. 사용자가 GitHub 연결에서 workflows 쓰기 권한을 열면 이 줄을 다시 반영해 주세요.
- 로컬 테스트 환경: `/workspace/.venv-nexus` (Python 3.12, requirements 설치됨), Node `/workspace/tmp/node-v22.14.0-linux-x64/bin/node`, `TMPDIR=/workspace/.tmp` 필수(/가 tmpfs 1M).
- 로컬 검증: `NEXUS_AUTH_ENABLED=true python -m unittest discover -s tests -p "test_*.py"` → **1,376 tests OK** (이번 주기 시작 baseline 1,359). `node --check frontend/i18n.js`, `frontend/studio-cue-state.js`, `workspace.html` inline script 모두 통과.

## 이번 주기 완료
1. **대시보드·검토 카드 메타 한 줄 KO/EN/JA 패턴 보완 (이전 주기 우선순위 1)**
   - `frontend/i18n.js`: ` · `로 합쳐진 단일 텍스트 노드용 EN/JA 패턴 추가. 검토 카드 `<stage> · 최종 승인 대기`(+ ` · 요청자 본인 승인 금지`), 출처 순위 메타(`출처 내 순위`, `출처 내 상대순위`, `원천 점수`, `동일 출처 성장`, `출처 순위`, `이전 수집 데이터(출처 갱신 실패)` + 전체 조합 줄), `연결됨 N개`, `연결 계정 N개`, 예약 메타(`<date> · 예약 실행 대기/중/완료/실패 · 워커 비활성`, `<date> · 취소됨`), 스냅샷 저장 상태, 채널/계정 메타, 시장 목록 수(`개 시장`, `개 출처`, `개국`, 성장 비교, 관측 수), 신선도 줄(provenance · scan · time), 승인 감사 라벨, 위임 범위/만료 줄, TikTok 전달 메타, 파이프라인 카운트, 작업 이벤트 QA/시도/진행/메타 줄.
   - `tests/test_workspace_dynamic_localization.py`: 실제 `frontend/i18n.js` Node 실행으로 조합 메타 42건 EN/JA 렌더링 + KO 원문 유지 + 소스 프래그먼트 + 가드 문구 사전 확인.
2. **`studio-dub-generate` 미저장 자막 편집 가드 (이전 주기 우선순위 2)**
   - `workspace.html`: 더빙 생성 전 `studioCueRowsDirty()` 확인 후 기존 확인 문구로 중단/계속 선택. 취소 시 편집 내용 유지 및 상태 문구 표시(EN/JA 번역 포함). 오류 복구 시 이전 캡션 트랙 선택/`studio-caption-language`/큐 행 복원.
3. **이슈 #54 타임라인·자막·더빙 추가 품질 수정 (우선순위 3)**
   - SRT/VTT 내보내기가 저장된 트랙 큐 대신 화면의 미저장 편집 초안을 내보내도록 `studioCueRowsForExport` 도입.
   - 다른 Studio 프로젝트로 전환(`loadStudioProject`) 시 미저장 자막 편집이 있으면 확인.
   - 로컬 WhisperX ASR: 기존 확인 문구를 `studioMediaText`로 번역 적용, 미저장 편집 포함 확인, 감지 언어의 기존 트랙을 재사용할 때 그 트랙의 기존 큐를 덮어쓰기 전에 별도 확인(취소 시 유지).
   - `tests/test_studio_timeline_commands.py`(신규): `apply_timeline_command` 계약 테스트 11건(move/trim/split/delete, rate 스케일 분할, 반복 분할, 경계/중복 ID/길이 초과/잘못된 명령 거부).
   - `tests/test_hosted_studio_project_api.py`: 오래된 `expected_revision` 타임라인 명령이 저장 전 HTTP 409로 거부되는 테스트 추가.
   - `tests/test_studio_cue_state.py`: 더빙 가드 순서/복구, 내보내기 초안, 프로젝트 전환/ASR 가드 배선 검증.

## 다음 우선순위 작업
1. PR #207 exact-head CI(NEXUS validation, NEXUS UI/runtime, Graphify) 결과를 확인하고 실패 시 수정·재푸시. 통과 결과는 PR #207 본문과 이 문서/ledger에 기록.
2. 남은 KO/EN/JA 감사 항목(마이크로 범위):
   - 작업 카드 메타 `<stage code> · <date>`의 날짜(`오전/오후`)와 `region · source_name`처럼 동적 데이터 조각은 여전히 원문 유지(내부 코드/고유명사라 번역 대상에서 제외한 기존 방침).
   - 데모 데이터 주제 문자열(`모바일 커머스 경험`, `지속가능 소비`)과 워드클라우드 불용어 목록은 UI 문구가 아니므로 번역 제외 유지.
3. 외부 한도/체크(코드 문제 아님으로 계속 구분 기록): Vercel 무료 일일 100배포 한도(HTTP 402 `api-deployments-free-per-day`), Cloudflare Workers Builds 실패(Wrangler 설정 없음).
4. 인증된 실제 세션 수동 acceptance(호스팅 Studio 저장/재불러오기·비공개 미디어 수명주기, Global Intelligence 400 재현, Windows/Ollama/WhisperX/Qwen3-TTS 기기 검증, 명시적으로 허용된 비공개 전용 YouTube E2E).

## 안전 규칙 (AGENTS.md / 이슈 #24)
- main 직접 수정·PR merge·Production 배포·live Supabase 변경·worker activation·실제 업로드·유료 API/인프라 호출 금지.
- 모든 PR Draft/Open/Unmerged 유지, force-push/history rewrite 금지.
- 실행하지 않은 테스트/CI를 통과했다고 기록하지 않음. 로컬 테스트는 통과했지만 exact-head CI 결과는 push 후 확인하여 PR #207 본문에 기록.
