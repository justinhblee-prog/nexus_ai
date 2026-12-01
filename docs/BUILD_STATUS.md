## 2026-12-01 전달 대기열 조회 API

- `GET /api/delivery-sessions` 읽기 전용 운영 API 추가: 상태 필터와 최대 100건 제한, SQL 단계 제한, 잘못된 필터/범위 HTTP 400 처리.
- 기존 서명 브라우저 세션 인증 미들웨어 보호를 유지합니다. 상태 전이·provider 호출·업로드·게시 기능은 없습니다.
- 코드 HEAD `d392d9ba2464073d3485e22efab5cfcc50c089e9`의 [Windows CI #46569367352](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46569367352)가 30개 job 단계를 모두 통과했습니다.
- 실제 플랫폼 작업자, OAuth 권한 확인, 소유자에게 결속된 전달 승인, 계정 E2E는 미완료입니다.
 
# NEXUS STUDIO PRO — BUILD STATUS

기준일: 2026-12-01  
저장소: `justinhblee-prog/nexus_ai`  
진행 기준: PR #1 (bootstrap) → PR #6 (backend) → PR #5 (workspace UI)  
전체 상태: **IN PROGRESS — 원격 CI 검증은 통과, Windows 실환경·OAuth 검증은 미완료**

## 2026-12-01 — 엔진 트랙 추가 검증 현황

- 전용 엔진 PR [#20](https://github.com/justinhblee-prog/nexus_ai/pull/20)은 Draft/Open/Unmerged 상태입니다.
- 추가 개발: SQLite delivery-session 저장소에 상태별 목록 조회를 추가하고, API 시작 시 `planned` 세션의 작업 존재 여부·output 경로·미디어 SHA-256을 재검증합니다. 누락/변조된 계획은 CAS로 terminal `failed` 처리하며, 유효한 계획은 그대로 유지합니다. 이 복구는 로컬 무결성 검사만 수행하고 provider 호출·업로드·게시·재시도를 하지 않습니다. 코드 HEAD `3cb2f431558c351b98f9ad294867e8ebdea9c508`의 [Run 46568015489](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46568015489)은 30개 단계 모두 SUCCESS입니다. 최신 변경분의 Windows 로컬 반복 배치 및 provider E2E는 아직 수행하지 않았습니다.\n- PR #20은 현재 Open/Draft/Unmerged 상태입니다. 2026-12-01 CI 의존성 수정 커밋 `3fc1843730a67ffc7aa50470bdd7d51a399ca132`의 Windows 엔진 CI [Run 46566438810](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46566438810)이 SUCCESS이며, 26개 검증 단계가 모두 통과했습니다. 이 성공은 해당 SHA까지만 증명합니다.
- 후속 코드 커밋 `d66377be3eac227e48ac06ec576c3e90fa8ad401` 및 `47fccce660f45528cf965502ad54686bdb7878e4`에서 SQLite delivery-session의 안전한 계획 생성/조회 API와 회귀 테스트를 추가했습니다. 문서 커밋 `2e760acfb68715f2e1750cec723c4b828982184b`까지 반영되었습니다. 이 코드·문서 HEAD를 포함한 Windows CI [Run 46567100942](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46567100942)이 SUCCESS로 종료되었고, 30개 job 단계가 모두 성공했습니다.
- 기존 Windows 실환경 배치: 원본 13개 + 플랫폼 변형 17개, 30/30 성공, 397.609초. 해당 실행은 `--allow-cloud-tts`를 사용했으며 TTS 대본 텍스트가 외부 Edge TTS/gTTS 서비스로 전송됩니다. 공개 게시 및 플랫폼 업로드는 수행하지 않았습니다.
- 추가 구현: 픽셀 기반 제목/자막 줄바꿈 및 안전영역, WCAG AA 자막 대비율 검사, 불변 미디어 QA 스냅샷, 초당 1프레임 밝기·장면 변화 진단, 문장별 사실성 evidence ledger, 기존 체크포인트 재개 시 미검증 ledger 자동 보완.
- 미디어 QA 확장: 1fps 휘도 표본의 p10/p50/p90 분포와 어두운/밝은 프레임 비율을 산출하고, 25% 이상 표본이 극단 노출 구간이면 검수 경고를 추가합니다. 이 진단은 advisory이며 자동 불합격 조건이 아닙니다.
- 사람 검수 지원: `visual_review.py`가 대표 프레임 9개(기본값)를 PNG contact sheet로 추출하고, 원본 SHA-256·샘플 시각·그리드 정보를 JSON manifest로 함께 기록합니다. 원본 변경 감지 시 실패하며, 자동 승인 기능은 아닙니다.
- 사실성 검수 흐름 구현: Daily Radar 원문 발췌·출처 정보가 큐→로컬 Ollama 프롬프트→검수 화면까지 전달됩니다. 검수자는 유효한 서명 브라우저 세션에서 각 문장에 출처를 연결하고 verified/unsupported/needs_review 결정, 이름, 시각, 메모를 저장할 수 있습니다. 감사 기록에는 세션 쿠키 원문 대신 HMAC 파생 세션 fingerprint가 저장됩니다. 이는 세션 단위 추적이며 공유 비밀번호 환경에서 개인별 실명 인증을 의미하지 않습니다. 모든 claim이 출처와 함께 verified 처리되기 전에는 YouTube Private 업로드 승인 API가 차단됩니다. 자동 사실 판정은 하지 않으며 실제 제작물의 검수 실행은 별도 운영 단계입니다.
- Instagram/Facebook/LinkedIn 업로드 어댑터와 YouTube/TikTok 계정 수준 전달 E2E는 미완료입니다. 최신 코드의 Windows 실환경 재실행과 반복 배치 soak도 별도 검증이 필요합니다.

## 1. 현재 완료 범위

- 7개 워크스페이스: Dashboard, AI Content Studio, Discovery, Review, Publishing, Analytics, Operations.
- 4개 디자인 테마: Intelligence, Creator, Global Analytics, Executive. 색상 스킨과 분리된 실제 레이아웃.
- FastAPI 브라우저 세션 인증: 기본 필수, 비밀값 미설정 시 fail-closed, 12시간 HMAC HttpOnly/SameSite 쿠키, API 및 /output 보호.
- Streamlit 운영자 인증 코드 및 동일 비밀번호 정책.
- 영속 SQLite 제작 큐, 중복 방지, lease/heartbeat, bounded retry, 실패 격리, 스케줄 idempotency. 렌더 worker는 기본 1개, 환경변수로 1–4개까지 제한하며 legacy topics.txt bridge는 단일 worker로 분리.
- 소스별 수집 상태, last-good 데이터 유지, 근거 없는 조회수·성장률·글로벌 순위 미생성.
- ffprobe QA, 사람의 최종 승인, 업로드 결과의 실제 video ID/Private 상태 검증, 불확실한 결과 격리.
- Windows PowerShell 로컬 설정/검증 스크립트.
- 정적 UI 미리보기와 실제 API 연결 모드를 명확히 구분.

## 2. 최신 원격 검증 증거

| 검증 | 결과 | 근거 |
|---|---|---|
| Python 회귀 테스트 | PASS · 82 tests | [Backend Actions run 45947633427](https://github.com/justinhblee-prog/nexus_ai/actions/runs/45947633427) |
| Docker 운영 이미지 빌드 | 진행 중(최신 head) / 이전 head PASS | 위 Actions run |
| 실제 FastAPI Uvicorn 인증 E2E | PASS | 로그인 전 API/미디어 401, 오인증 401, 로그인 쿠키 발급, 인증 후 API 200, 로그아웃 후 401 |
| 실제 세로형 MP4 렌더링 | PASS | 위 Docker integration run; H.264/AAC, 1080×1920, ffprobe QA |
| MoviePy/FFmpeg 리소스 정리 | PASS | 통합 테스트 ResourceWarning 0 |
| PowerShell 스크립트 구문 검사 | PASS | Backend Actions python-checks |
| Chromium UI 브라우저 검사 | PASS | [UI Actions run 45946023351](https://github.com/justinhblee-prog/nexus_ai/actions/runs/45946023351) |
| Vercel 정적 Preview | READY | [NEXUS Preview](https://neural-network-nymvfjc1s-justinhblee-9540.vercel.app/) |

브라우저 검사 범위: 네 테마의 서로 다른 grid 구조, 색상 스킨 독립성, 샘플 넣기/제거, Analytics 이동, 모바일 테마 전환, 로그인 쿠키와 세션 만료 재로그인.

## 3. 단계별 완료 현황

| 단계 | 상태 | 남은 완료 조건 |
|---|---|---|
| Phase 0 — 런타임·보안 기반 | IN PROGRESS | Windows 로컬 Compose 시작/재시작, Streamlit 로그인, 실환경 피드 접근 |
| Phase 1 — 개발 업무 추적 | IN PROGRESS | 작업 ID/담당/상태/PR/CI를 묶는 자동 추적·보고 루프 |
| Phase 2 — Discovery·편성 | CODE + CI PASS | Windows 네트워크에서 실제 피드별 성공률 및 복구 확인 |
| Phase 3 — 제작·QA | CODE + CI PASS | 실제 OpenAI/TTS 설정을 이용한 사용자 환경 렌더링과 재시도 확인 |
| Phase 4 — Human Approval·Private 업로드 | CODE + CI PASS | 사용자 OAuth 동의 후 테스트 채널로 Private 업로드/응답 검증 |
| Phase 5 — Analytics | PARTIAL | YouTube Analytics read-only scope 동의 및 실제 성과 데이터 수집 |

## 4. 남은 작업

1. 최신 PR HEAD에서 Windows 호스트 설정·검증 스크립트 재실행 및 장시간 안정성(soak) 검증.
2. `scripts/verify-local-nexus.ps1`로 API 인증, Streamlit health, 단위·실제 렌더링 테스트 재검증.
3. 실제 Google/YouTube OAuth 클라이언트와 채널 계정 연결.
4. 테스트 채널에 명시적 승인 후 Private 업로드를 수행하고 video ID/privacyStatus를 확인.
5. YouTube Analytics read-only scope 연결 전까지 조회수·시청 지속·수익 데이터는 null로 유지.
6. 로컬 DB/영상/OAuth 토큰 백업 및 재시작 복구 확인.
7. 기능별 완료 기준을 통과한 후에만 BACKEND-01/02/03 이슈를 종료.

## 5. Preview와 배포 제한

- Preview는 정적 HTML/UI 전용입니다. FastAPI, SQLite, 작업 큐와 연결된 운영 서버가 아닙니다.
- 현재 READY Preview는 UI 소스가 마지막 변경된 커밋을 포함합니다.
- Vercel 계정의 일일 배포 한도 초과로 최신 브랜치 커밋의 새 배포가 차단될 수 있습니다. 이는 GitHub Actions 테스트 실패와 별개입니다.
- 실제 운영 API는 Docker Compose의 localhost 포트 28503, Streamlit은 28502를 사용합니다.

## 6. Git 안전 정책

- PR #1, #5, #6 모두 Draft/Open 유지. PR #5 최신 UI head: `b0c68d179717212dc7993c96786f14207b782557`; PR #6 backend head: `a4c3e6b279dee5712f242b81a871e64f7f813701`.
- main 변경, PR 병합, production deploy, force-push, 이력 재작성 금지.
- YouTube 공개 업로드 및 자동 공개 전환 금지.
- 사용자 데이터, DB, 영상, OAuth 토큰, .env를 삭제하거나 초기화하지 않음.

**전체 프로젝트는 아직 완료가 아닙니다.** 원격 코드·통합 테스트가 통과한 범위와 사용자 Windows/Google 계정이 필요한 실환경 범위를 구분합니다.
