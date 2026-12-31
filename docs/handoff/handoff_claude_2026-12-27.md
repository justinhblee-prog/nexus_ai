# 전체 작업 인수인계서 (2026-12-27 06:31 KST 기준)

작성자: 미성 (Justin 보조)  
용도: 오후 7시(19:00 KST) Claude Code 재개 시 또는 다른 작업자가 즉시 이어받기 위한 단일 기준 문서

---

## 1. 저장소별 현재 `main` 상태 (2026-12-27 06:31 KST)

| 저장소 | `main` SHA | 최근 완료 PR | 비고 |
| --- | --- | --- | --- |
| `justinhblee-prog/nexus_ai` | `124811980e` | **#288** (2026-12-27 06:25 KST 머지) | PR #282~#287(12/26) + #288(Outlier 점수 + `- Topic`·음악 노이즈 가드) 반영 완료 |
| `justinhblee-prog/ai_studio` | `3631b57379` | **#320** (2026-12-27 06:34 KST 머지) | 아나운서 3단 구조·`0.4초 xfade`·음색 변조 제거 완료 (`main` CI run `52012004097` 진행 중) |
| `justinhblee-prog/guardian` | `f070022056` | **#650** (2026-12-24) | Draft **#668**(12/26 APK 체크섬 개행 수정) 보호 중 |

---

## 2. 방금 완료된 작업 (오늘 새벽~06:30 KST)

1. **`nexus_ai` PR #288 머지 + 라이브 Supabase 마이그레이션 `20261227010000` 적용 완료**
   - `public_trend_signals`, `public_trend_signal_observations` 양쪽에 nullable 컬럼 4개 추가:
     - `subscriber_count` (bigint, `>= 0`)
     - `outlier_ratio` (numeric, `>= 0`)
     - `is_auto_music_topic` (boolean)
     - `outlier_eligible` (boolean)
   - 부분 인덱스 `idx_public_trend_signals_outlier` 생성 (`WHERE outlier_eligible IS TRUE`)
   - `schema_migrations`에 `20261227010000` 기록 완료
   - 실측 검증: KR `--sort outlier` 1위 젤다 공식 예고편 43.69x, `Release - Topic` 10,580x 등 자동 뮤직 노이즈 정상 제외
   - 참고: `Workers Builds: nexus-ai` check failure는 `main`에서도 나는 **기존 실패**

2. **Supabase `public.publish_reports` 기존 발행분 백필 완료 (3 → 78건)**
   - 공개 HTTP 200 검증 완료, 멱등 확인(중복 0):
     - `tistory`: 23건 (기존 3 + 신규 20)
     - `naver_blog`: 22건 (RSS `rss.blog.naver.com/jtrends.xml` 기반)
     - `youtube`: 21건 (쇼츠 19 + 롱폼 2)
     - `tiktok`: 8건
     - `instagram`: 3건
     - `threads`: 1건
   - 산출물: `work/publish_reports_backfill/backfill_result.md`, `insert_backfill.py`
   - **백필 중 확인된 실제 누락**:
     - 네이버 12/25 팩(`naver_jtrends_1225_pack.zip`) 미발행 (RSS 12/25 공개 0건)
     - 티스토리 12/24 2편 미발행 (`musinsa-coupang-muffler-gloves-2026`, `ai-hacking-home-security-essentials-2026` — 네이버엔 발행됨)
     - 기존 12/26 티스토리 3행은 `title`이 슬러그, `published_at`이 자정 그대로 유지됨

3. **글로벌 파일럿 3편 폐기 확정**
   - Justin 피드백: `"별로인데.."`, `"재미가 없어"` → 업로드하지 않음

4. **세컨드 브레인 미니앱 동기화 (`liveSync_1227_0629`) 완료**

---

## 3. 현재 백그라운드 진행 중 (06:31 KST 기준 3건 — 완료 보고 대기)

1. **`ai_studio` PR #320 머지 완료** (`3631b57379ae58a1f51a1284379af260ca60b180`, 2026-12-27 06:34 KST, CI 7/7 success)
   - 내용: 아나운서 3단 고정 구조(`greet` 1회 → 본문 `neutral` 정면 루프 → `closing` 1회) + `0.4초 xfade` 디졸브 + `asetrate` 음색 변조 제거
   - 참고: `site/` 변경 없어 Cloudflare Pages 재배포 불필요. 엔진 서버 `app/tts.py`의 `edge-timbre` 변조와 안내 문구는 별도 후속 필요.
2. **GitHub 오래된 중복 Draft PR 정리 완료** (06:44 KST)
   - 총 172건 전수 조사 → **168건 사유 코멘트 후 close** (브랜치 전부 보존, 머지 0건)
     - `nexus_ai`: **158건 닫음** → 열린 PR **0건** (`#288` 머지 완료)
     - `ai_studio`: **1건 닫음** (`#1`) → 열린 PR **0건** (`#320` 머지 완료)
     - `guardian`: **9건 닫음** → **2건 보존** (`#668` APK 체크섬 개행 수정, **`#275` Windows Pro 자격 회수 버그 수정 — 충돌 없음·미반영**)
   - 상세 표: `work/pr-cleanup/report.md`
3. **NEXUS 최신판 메뉴→생성→발행 전수 E2E 점검 완료** (`06:54 KST`, 운영 `124811980e` 배포 확인)
   - 핵심 정상: 배포 정합성(sha256 일치), 콘솔 에러 0건, 블로그 에디터 저장/새로고침 복원, 영상 1080p 미리보기 재생, `X-Api-Key` RPC 살아 있음(가짜 키 401 `Valid X-Api-Key required`).
   - **발견된 실제 버그 (오후 7시 클로드 일괄 수리 대상)**:
     - **[중] D1 — 제작 시작 승인 목록 403 (`production-approvals?status=pending`)**: `api_server.py` ≈L2246–2270이 사용자 JWT로 `shorts_job_studio_settings` 조회하나, `20261202010000_nexus_studio_settings.sql` L18–19에서 `authenticated` SELECT 권한 회수·RLS 정책 0개.
     - **[중] D2 — 발행 기록 50건 절단(`78` → `50`)**: `api_server.py` `_publish_report_list_response`(L7947–7956)가 `rows[:limit]`로 `summary/by_channel` 계산 + `workspace.html` `refreshPublishReports`(L5053–5055)가 `?limit=50`만 받아 카운트.
     - **[중] D3 — `.publish-report-summary` / `.publish-channel-summary` CSS 누락**: `frontend/publish-status.js` L150–170 요약 줄 글자 전부 붙어 표시됨.
     - **[경] D4~D11**: `threads` 라벨 소문자(`nexus-console-v3.js` L46–54), 게시 화면 옛 제목 `(네이버·티스토리)`, 검토 카드 `[후킹 · 0~2초]` 노출, 미리보기 `제품 1`/어제 쿠팡 오류 잔존, 초기 티스토리 3행 슬러그 제목, Worker `비활성` 오해 문구, `favicon.ico` 404, 첫 로드 20~25초 성능.
   - `Outlier` 컬럼(`20261227010000`)은 DB 적용 확인(다음 cron `17 */6 * * *` 실행 후 채워짐, UI는 미반영).
   - 스크린샷: `work_e2e/key/` (대표 이상: `nexus_e2e_15_publish_reports_panel-2026-12-27-065112.png`).

---

## 4. Supabase 테이블 현황 (06:18 KST 기준)

| 테이블 | 행 수 | 상태 |
| --- | --- | --- |
| `public_trend_signals` | 2,510 | 정상 적재 |
| `public_trend_signal_observations` | 63,553 | 정상 적재 |
| `publish_reports` | **78** | 백필 완료 (06:29 KST) |
| `naver_blog_drafts` | 3 | 12/25·12/26 초안 미반영 가능 |
| `coupang_link_requests` | 2 | 과거 요청분 미반영 가능 |
| `shorts_jobs` | 7 | 외부 직접 업로드 17편+ 미반영 |
| `shorts_analytics_snapshots` | 13 | 부분 적재 |

---

## 5. 오후 7시(19:00 KST) Claude Code 투입 우선순위

0. **운영 원칙 (2026-12-27 사용자 직접 지시)**
   - **모든 발행·콘텐츠 제안은 반드시 NEXUS를 통해서만 진행** (웹 검색으로 따로 주워 와 제안하거나 우회 직접 발행 중단).
   - **방금 확인된 실측 사실 (07:03 KST)**: `PR #288` Outlier 점수가 **06:53 KST 정기 수집에서 처음으로 실제 DB에 859건 적재됨** (`[젤다의 전설] 공식 예고편` 43.75x, `Love Options` 10,584.21x). 단 프론트 UI 연결 전이라 화면엔 미노출.
   - 모든 작업 시작·종료 시 이 최신 `handoff_claude_YYYY-MM-DD.md`를 확인·갱신.

1. **`ai_studio` — 어제 실사용에서 막힌 3건 원인 규명·수리 (최우선 추가!)**
   - ① **3D 엔진 실행 실패** (집 PC `AIS_ENGINE_SWITCH=1` / `run_demo.py` / Docker 경로 포함 재점검)
   - ② **TTS 실패** (엔진 서버 `app/tts.py` `/v1/tts` 및 `edge-tts`·`supertonic` 폴백 + `edge-timbre` 변조 제거 여부)
   - ③ **전체 원클릭 실행 팩(`ai_studio_oneclick_pack_v2.zip`) 미동작** — 실제 `start_ai_studio.ps1` 점검 결과 확인된 결함 4건:
     - `$Repo`가 `C:\dev\ai_studio_wt\local_vton`으로 고정(다른 폴더에서 `git pull` 시 구버전 실행)
     - **3D 엔진용 `8901`(`AIS_LOCAL_I23D_URL`) 기동 코드 아예 누락**
     - Docker 미기동 상태에서도 4782 `run_demo.py`를 그냥 실행해 실패
     - 매번 `cloudflared` 강제 종료·재기동해 기존 터널 URL이 먹통(530)됨 + `.bat` Smart Control 차단

2. **`nexus_ai` — 실시간 바이럴 수집 소스 확장 + Outlier UI 노출 + `Workers Builds` 수리**
   - **사용자 핵심 요구 (2026-12-27 07:05 KST)**: 미성이 웹 검색으로 찾아오는 것과 **같은 수준의 실시간 바이럴·챌린지·AI 단편·틱톡/릴스 화제 영상**이 **NEXUS 수집기(`social_viral_sources.py` / `hosted_trend_worker.py`)에 직접 수집**되어 DB와 화면에 올라와야 함.
     - 오늘 실제로 유효했던 공개 소스 후보 (수집 연동 전 이용약관/robots·실측 검증 필요):
       - `https://cutmarketing.app/ko/trends` (주간/일간 한국 밈·챌린지·패러디·AI 영상 포맷, 하루 3회 갱신)
       - `https://viralshooter.com/ko/trending/kr` (시간당 조회수·채널 평소 대비 배수 기준 한국 떡상 쇼츠/롱폼)
       - `https://endless.app/ko/radar/tiktok/south-korea` (TikTok 한국 트렌드 레이더)
       - `https://yozm.zip/reels` (Instagram 릴스 챌린지)
   - **검증 기준 (2026-12-27 사용자 직접 지시 — Recall Benchmark)**:
     - "직접 검색해서 나오는 실시간 화제 영상이 NEXUS에 안 나오면 알고리즘·수집기 문제다. 검증을 그렇게 해라."
     - 오늘(12/27) 기준 실측 재현율: **2 / 5** (`Love Options`, `Zelda`만 적중 · `나홀로집에 AI 노래`, `숏플래시`, `Maddy MacRae` 누락).
     - 앞으로 수집기 개선 후에는 반드시 **실시간 외부 검색 TOP 5~10과 NEXUS DB 대조표**로 재현율(몇 건 잡았는지·못 잡은 건 왜 못 잡았는지)을 증명할 것.
   - **PR #288 Outlier UI 연결**: DB에 06:53 KST부터 859건 실제 적재 완료. 프론트 화면에서 `outlier_ratio` 정렬 버튼·배지·`- Topic` 제외 토글 노출 필요.
   - `main`에서 계속 실패 중인 `Workers Builds: nexus-ai` (Cloudflare) 원인 규명 및 수리.

3. **`nexus_ai` — 오늘 E2E 점검(`handoffs/🧪-nexus-최신판-메뉴-생성-발행-전수-e2e-점검`) 결과에서 나오는 메뉴·생성 버그 일괄 수리**
   - 필요 시 `naver_blog_drafts`·`shorts_jobs` 누락 정리 및 `12/26 티스토리 3행` 제목/시각 정규화.
   - X(Twitter) 실시간 급상승 연동 검토 (현재 키워드 기반 YouTube + BBC RSS만 동작).

4. **`ai_studio` — `PR #319` 제스처 가짜 모션(유령 잔상) 교체 + `app/tts.py` 수리 + 차세대 PoC**
   - **2026-12-27 07:42 KST 실측 원인 규명 (`cg12_hayeon_question_4s.mp4.b64` 등 25개)**:
     - 실제 팔·고개 움직임(I2V)이 아니라 **정지 사진 2장(`neutral` ↔ 포즈)을 `t=1.0s` 지점에서 알파 디졸브로 투명하게 겹친 가짜 4초 클립**이었음 (`t=2.0s` 가운데 프레임 25개는 전부 깨끗, 전환 프레임에서만 머리 이중 겹침·반투명 팔 유령 현상 발생).
     - `PR #320`은 백엔드 전환 로직과 `asetrate`만 수정했고, `site/assets/announcers/*_4s.mp4.b64` 25개 원본 파일은 그대로 남아 있음.
     - 조치 방향: 알파 디졸브 클립 폐기/교체(실제 I2V 또는 깨끗한 정면 호흡 루프 + 정지 프리뷰 썸네일을 `t=2.0s` 프레임으로 고정) + 엔진 서버 `app/tts.py`의 `edge-timbre` 변조 제거 및 TTS 실패 원인 수리.
   - 후속 PoC: `CosyVoice 3 (0.5B)` 한국어 보이스 클로닝 PoC (RTX 3070 Ti 8GB, Apache-2.0) + `EchoMimic V3 Flash` 8GB 실측 PoC.

5. **`guardian` — Draft PR #668 마감 및 보류 건 점검**
   - `#668`(STABLE APK 체크섬 개행 수정) 마무리, Windows 코드서명/라이선스 비활성화 원인 점검.

---

## 6. 별도 사용자 확인·마감 사항

- **연말 마감 (2026-12-31, D-4)**: 고향사랑기부(10만 원 40% 세액공제), 연금저축 세액공제
- **연결 만료**: 앱 내 `google_workspace.mail` / `google_workspace.drive` (`needs_reauth`)
- **JTRENDS 잔여**: 네이버 12/25 팩 집 PC 실행 여부, 티스토리 12/24 미발행 2편 재발행 여부, `MuseTalk #431` 상업 이용 판단

---

## 7. 작업 기록 (2026-12-27 아침, Claude)

### 수정 완료 (로컬 브랜치 `fix/e2e-d1-d5-20261227`, **미푸시·미머지·미배포**)

| 항목 | 수정 내용 |
| --- | --- |
| D1 제작 승인 목록 403 | 스튜디오 설정을 서버 권한으로 조회. 사용자 권한으로 보이는 작업 ID만 대상. 설정을 못 읽으면 위임 승인자에게 승인 권한을 주지 않음. 마이그레이션 없음 |
| D2 발행 기록 50건 절단 | 합계는 조회한 전체 기록으로 계산하고 목록만 `limit` 적용. 화면은 서버 합계를 표시 |
| D3 요약 줄 CSS 누락 | `workspace.html`에 두 클래스 스타일 추가 |
| D4 `threads` 라벨 | `Threads`로 표시 |
| D5 게시 화면 옛 제목 | `발행 등록 현황 (전 채널)` (영·일 번역 포함) |

### 검증

- Python 테스트 2,168개 통과, `tests/test_*.js` 실패 없음.
- 실제 화면(브라우저)과 운영 환경에서는 확인하지 않음. D1은 서버에 Supabase 관리자 키가 설정되어 있어야 동작.

### 남은 한계와 미착수

- D2: 한 번에 가져오는 기록은 최대 500건. `X-Api-Key` 경로는 DB 함수가 `limit`만큼만 반환하므로 합계도 그 범위.
- 미착수: D6~D11, Outlier UI, 수집 소스 확장·재현율 검증, `Workers Builds` 수리, `ai_studio` 3건, `guardian` #668.
- 참고: `AGENTS.md`의 "Do not use Claude or Codex" 문구가 이 문서의 Claude Code 투입 계획과 충돌함. 확인 후 정리 필요.

---

## 2026-12-27 09:30 KST 업데이트 (합의된 4가지 작업 기준 & 최신 배포 상태)

### 필수 작업 기준 4가지 (모든 에이전트·PR·보고 공통)
1. **완료 보고 3종 세트 고정**: ① 확인할 주소(로컬 vs 외부 구분), ② 집 PC `git pull` / Render 수동 배포 필요 여부, ③ 실제 동작과 UI 문구 일치 여부를 매번 함께 기재한다.
2. **PR 전 `유지 / 변경 / 한계` 3줄 고지**: 머지 후 남는 배지·문구·임시 폴백이 있으면 머지 전에 먼저 명시한다.
3. **원클릭 실행기 완료 기준**: `git pull` 자동 실행 → 포트 체크(실패 시 창 멈추고 로그 표시) → 브라우저 자동 오픈까지 포함돼야 "원클릭"으로 보고한다.
4. **추측 답변 금지**: 화면 불일치 보고 시 `git log` · 실제 접속 URL · 파일 해시부터 확인한다.

### 2026-12-27 오전 완료 내역
- **NEXUS AI (`main` `7e87a39549`)**: PR #289(D1~D5) · PR #290(Outlier UI · `yozm.zip` RSS) · PR #291(D2 발행 합계 78건) 전부 머지·Vercel 운영 반영·실화면 검증 **100% PASS** (`게시` 78 / `성과` 78 / `Outlier 높은 순`).
- **AI Studio (`main` `2cd6029618`)**: PR #321(제스처 25개 알파 디졸브 유령 잔상 0% 정면 호흡 루프 교체 · `app/tts.py` `edge-timbre` 제거/폴백) 머지·Cloudflare Pages 배포(`25/25` 라이브 일치)·Render 수동 배포 완료.
- **진행 중**: `ai_studio` `제스처 5` 배지 숨김(실제 호흡 루프와 UI 표기 일치) PR 착수.

## 2026-12-27 밤 작업 기록 (Claude)

머지된 것: NEXUS #296 #297 #298(지도 크롬 테마 토큰), AI STUDIO #326 #327(네온 골목 배경 재생성 + 공개 사이트 재배포).

열린 PR (스택, 아래 순서대로 머지):
- #299 발견 첫 화면 "화제"(전체/나라별 Top 5·10, 근거 n/4, 다중 선택 제작 요청) + 수집 대시보드 "화제 박스"(조회수·점수 기준 트리맵) + 상단 KPI 버튼이 어느 탭에서든 지도 탭 패널을 연다.
- #300 승인·위임 정책 카드를 운영 → 검토·승인으로 이동(DOM), 게시를 SNS / 블로그 탭으로 분리.
- #301 1차 트렌드 선정 자동 승인 규칙(마이그레이션 `20261227230000` 미적용, API, 규칙 카드).
- #302 제작 시작 자동 승인 옵션(마이그레이션 `20261227233000` 미적용). 최종 검수·게시는 항상 사람.

머지 후 필요: Render 배포(서버 API 변경은 #301·#302), 집 PC `git pull`. 마이그레이션 2건은 스테이징 검토 후 순서대로 적용(운영 DB는 별도 승인).

확인한 사실(추측 아님):
- 수집기는 켜져 있고(`NEXUS_TREND_COLLECTOR_ENABLED=true`) 정기 실행이 성공 중. YouTube 검색 수집(`youtube_shorts_discovery.py`, search.list 14일·조회수순, 시장 4곳/스캔 순환)은 이미 구현돼 있음. Reddit은 HTTP 403으로 건너뜀.
- 승인 구조상 자동 게시는 DB 제약(`allow_auto_publish=false`)으로 막혀 있음. 자동 업로드는 비활성.
- 무료 한도 사용량 알림은 아직 없음(NAVER만 월 카운터 테이블 있음, DataLab은 휴면). YouTube는 사용량 조회 API가 없어 수집기가 호출 횟수를 기록해야 함 → 미구현.

테스트 환경 주의: 이 PC에 fastapi/cryptography/requests를 설치했음. 관련 테스트 일부(`test_atomic_studio_job_create_migration` 등)는 cp949 인코딩 때문에 Windows에서 실패(변경 전부터).


## 2026-12-28 작업 기록 (Claude)

### 병합된 PR (모두 main, 홈 PC `git pull` 불필요 · Vercel 자동 배포)
- #304~#318: 화제 탭 재설계(나라별 Top 10), 번역 segments, 연결 패널/화살표(관측 순서이며 인과 아님), 수집 대시보드 히스토리 API, 상태 배지, "Studio로 이어가기", `_ALLOWED_TABLES` 버그 수정, 한자/가나 자막용 Noto CJK 폰트(`video_maker.get_caption_font`).
- #319: 트렌드 근거 대본(`script_templates.trend_grounded_script`). `job.script`가 비어 있고 `_studio_settings.trend_context`가 있으면 사실 기반 4~8문장 대본 생성. `api_server`의 `allowed_context`에 `title_original`/`title_ko`/`summary` 추가.
- #320: 분류 "unclassified/미분류/기타" 문장 제외, 한국어 제목 전달(`global-intelligence.js`).
- #321: 제작 요청 시 렌더 워커 즉시 실행(`render_dispatch.py`). 큐 진입 시 GitHub `workflow_dispatch` 호출(inputs: `confirm_live_write=true`, `workspace_id`, `max_jobs=4`). 환경변수 `NEXUS_RENDER_DISPATCH_TOKEN`(Vercel Production, Secret) 필요. **환경변수 추가/변경 후에는 반드시 재배포해야 적용됨.** 토큰은 사용자가 직접 입력(내가 입력 금지). 워크플로/스케줄/DB/Actions 변수 변경 없음.
- #322: 반려 버튼을 `confirm()` 대신 인라인 2번 클릭 확인으로 교체(내장 브라우저는 `confirm()` 미표시).
- #323: 검토·승인 목록 "전체 선택 / 선택 반려" 바(영상 카드 대상), 블로그 반려 확인창 제거, 최종 승인 버튼 글자색 흰색 고정(CSS). 블로그 카드는 `#review-list` 밖이라 일괄 반려 대상에서 빠짐(후속 과제).

### 운영 상태/발견
- GitHub cron `*/10` 워커는 실제로 4~7시간 간격으로만 실행됨 → 제작 요청 시 dispatch(#321)로 보완.
- 자동 승인 규칙은 `wsp_d32a2b5b-2feb-4324-9c4e-4e2ea8c235f5`에만 적용(country_top, top_n 10, min_evidence 2, daily_cap 20, auto_production_start true). 근거 부족(예: Google Trends 2/4)은 자동 승인되지 않고 "트렌드 1차 승인 대기"에 등록됨.
- 화면은 snapshot을 `sessionStorage`에 5분 캐시. 새 탭에서는 최신 데이터. 반려 후 목록 갱신이 10~20초 늦을 수 있음.
- 11:00 요청분 검증: 요청 → 11:00:05 dispatch 자동 실행 → ~100초 후 `review_pending`. 대본에 한국어 제목/원제/출처 포함, "unclassified" 없음.
- 11:03 사용자 요청으로 기존 대기 항목 전부 앱 반려(DB 삭제 아님): 트렌드 요청 3건, 영상 11건, 블로그 2건. 04 게시의 발행 이력 78건은 그대로(이미 발행된 기록).

### 환경/절차 메모
- CI: `python-checks`(경량 의존성, PIL/openai/moviepy import 금지), `render-integration`. Cloudflare "Workers Builds"는 항상 실패(무시). Draft PR은 `gh pr ready N` 후 `gh pr merge N --merge --admin`.
- UI 계약 테스트(`tests/test_hosted_review_ui_contract.py`)는 반려 확인 문자열(`armConfirm`)을 검사함.
- Windows: 콘솔 cp949 → `PYTHONIOENCODING=utf-8`, 스크립트는 `C:\dev\ais_local\*.py`로 작성 후 실행. Desktop Commander는 `mcp__remote-devices__desktop-commander__*` 경로가 정상(기존 경로는 멈춤).
- 읽기 전용 DB 조회: `supabase db query --remote=lmdhgqfqvfyymfrovaty --read-only "<sql>"`. 운영 DB 마이그레이션/Actions 설정 변경은 별도 승인 필요. 자동 게시는 DB에서 차단(`allow_auto_publish=false`, YouTube 비공개 고정) — 완화 금지.
- 최종 승인은 사람만 클릭. 이 세션에서 최종 승인 클릭 없음.

### 미결/후속
1. 블로그 카드도 일괄 반려 대상에 포함(컨테이너가 `#review-list` 밖).
2. 최종 승인 버튼 글자색 수정은 대기 영상이 없어 화면 검증 못 함 → 다음 영상에서 확인.
3. Studio에서 만든 작업이 제작 시작 승인 게이트를 건너뛰는 이유 조사(`workspace_production_approvals` 행 없음).
4. 캐시로 인한 목록 지연 완화(요청/렌더 후 서버 강제 새로고침).
5. "렌더 → 재생 → 문제 없으면 최종 승인 요청" 자동 점검(제안만 함, 요청 아님).
6. 기타: "오늘의 브리핑"/분석하기 버튼, 아티스트·키워드 단위 묶음, 대시보드 부제 수정, 트렌드 요청 반려 정리 기능, 시간별 차트 스캔 PR(스케줄 변경 없음), 전결(위임 게시) DB 변경은 PR까지만·명시 승인 후.

### 2026-12-28 오후 추가 (Claude)
- PR #325 블로그 일괄 반려, #326 요청 직후 진행·재생 패널(우하단, 렌더 완료 시 그 자리에서 재생; 승인/반려는 검토·승인에서만), #327·#328 제작 의뢰 보드 전체 선택·카드 체크박스·칸반 열 최소 폭, #329 보드에서 반려·취소 항목 제외 + 저장 주제 일괄 삭제(2단계 확인).
- 정합성 원인: 주제·영상·블로그·트렌드 승인이 연결 키 없이 제목 문자열로만 이어지고 화면마다 상태 해석이 달랐음. 반려(stage=cancelled)가 보드에서 '수정 필요'로 집계됨 → #329로 화면 쪽 임시 수정.
- 구조 해결안: docs/DB_REQUEST_MODEL_DESIGN.md + supabase/migrations/20261228130000_nexus_production_requests.sql (PR #330, Draft 유지, **운영 미적용**). 로컬 마이그레이션 재생·lint는 workflow_dispatch로 통과. 적용은 별도 승인 후.
- 미확인: 내장 브라우저 세션에서는 저장 주제 16건이 보드에 안 보임(사용자 PC 화면에서는 보였음). 세션 계정(주제는 user_id 단위 조회) 차이 가능성. 저장 주제 삭제 실행은 미완료.
- 거버넌스: main 대상 PR은 migration 검사 가드에서 거부됨(문서 PR 제외). 마이그레이션 PR은 Draft 유지.

### 2026-12-28 13:50 운영 DB 적용 기록 (사용자 승인 후)
- 적용: `20261228130000_nexus_production_requests` (통합 의뢰 테이블 + 4개 테이블 request_id). 단일 트랜잭션, `SUPABASE_YES=1`, `supabase db query --remote` 로 실행, `supabase_migrations.schema_migrations`에 기록.
- 프리플라이트: topics 3, jobs 13, blogs 3, trend_approvals 12, 테이블 없음.
- 포스트플라이트: topics 3, blogs 3, trend 12 불변(jobs는 그 사이 새 작업 1건 생겨 14), production_requests 9행, RLS on, authenticated DELETE 권한 없음, anon 접근 없음, 고아 링크 0, 활성 중복 0, jobs/topics 전부 연결, trend 4/12 연결.
- 복구: docs/DB_REQUEST_MODEL_DESIGN.md의 DROP COLUMN / DROP TABLE (추가만 했으므로 데이터 유실 없음).
- PR #330은 거버넌스(Draft 유지) 때문에 미병합. 코드는 아직 request_id를 읽지 않음 → 다음 단계: 새 의뢰·작업 생성 시 request_id 기록, 보드가 production_requests를 읽고 숨기기를 archive로 전환(별도 PR).

### 2026-12-28 14:30 화제 원본 재생 / 번지는 순서 재생
- PR #335: 화제·수집 카드의 유튜브 링크 옆 '▶ 원본 재생' 버튼(공식 youtube-nocookie 임베드만, 영상 저장/복사 없음). 프론트 전용 `frontend/nexus-embed-preview.js`.
- PR #336/#337/#338: '번지는 순서 재생' 패널 `frontend/nexus-spread-replay.js`. 서버 cross_market_topics(market_evidence.recorded_at)와 topicFocus를 나라별 최초 관측 시각 순으로 지도에서 재생. 시각 없는 나라는 '시각 미상'(0 아님)으로 점선 표시, '관측 순서이며 인과 아님' 문구 유지. 수집이 배치라 같은 시각(+0분)인 나라가 많음.
- 결정: 제3자 유튜브 영상을 내려받아 가공하는 기능은 만들지 않음(유튜브 약관, docs/NEXUS_TREND_SOURCE_COMPLIANCE.md). 임베드, 사용자가 올린/허락받은 영상 편집·해설 합성은 진행.
- 남은 일: 직접 올린 영상 구간 자르기+해설 합성(권리 확인 체크 필수), 튜토리얼/단계 안내 UI, request_id 코드 전환(PR #330 Draft 유지).

### 2026-12-28 저녁 추가 (Claude)

**병합된 PR**
- #339 인수인계 문서, #340 영상 업로드 권리 확인창(`frontend/nexus-source-rights-gate.js`), #341/#342 "? 사용 순서" 안내.
- **#346 화제 "확산 조회"** (main `3902995`): 번지는 순서 패널의 "확산 조회" 버튼을 누를 때만 나라별(최대 6) 가장 이른 업로드를 YouTube `search.list`(최근 72시간, 나라당 100유닛)로 조회. 정기 수집 일정은 바꾸지 않음. 결과는 "관측 순서이며 인과 아님".
  - 같은 화제는 대기시간(기본 6시간) 안에 다시 누르면 새로 조회하지 않고 안내 + 지난 결과 표시. 하루 유닛 상한(기본 3,000)에 닿으면 안내. 환경변수 `NEXUS_SPREAD_LOOKUP_COOLDOWN_MIN`, `NEXUS_SPREAD_LOOKUP_DAILY_UNITS`.
  - 서버 메모리 상태만 사용(서버 재시작 시 초기화), DB 쓰기·마이그레이션 없음. 키는 `NEXUS_YOUTUBE_DATA_API_KEY`(없으면 화면에 "조회 기능이 꺼져 있습니다").
  - 코드: `topic_spread_lookup.py`, `api_server.py`의 `POST /api/hosted/workspaces/{id}/topic-spread-lookup`(멤버십은 `_require_workspace_member` 사용), `frontend/nexus-spread-replay.js`, `workspace.html` 이벤트 연결(`nexus:spread-lookup` → `nexus:spread-lookup-result`). 테스트 12개.
- 폐기: #343/#344(시간별 수집)는 병합 없이 닫음. 수집 일정 변경은 없었음(변경하려면 별도 승인).

**운영 상태 (중요)**
- **Vercel 무료 배포 한도에 걸림**: 12/28 16:45 이후 `Deployment rate limited — retry in 24 hours`. #346은 main에 병합됐지만 **배포 화면에는 아직 반영되지 않음**(배포본 `workspace.html`에 `nexus:spread-lookup` 없음). 한도가 풀리면 자동 배포되거나, 사용자가 Vercel 대시보드에서 재배포하거나 플랜을 올려야 함. 풀린 뒤 반드시 "확산 조회" 버튼 표시·동작을 화면에서 확인할 것.
- #340 확인: 배포본 `nexus-source-rights-gate.js`가 저장소 파일과 해시 일치, 루트 페이지가 이 스크립트를 로드함. **로그인 화면에서 실제 확인창이 뜨는지는 미확인.**
- 미확인: 실제 YouTube 호출, 호스티드 API의 `NEXUS_YOUTUBE_DATA_API_KEY` 설정 여부.

**ai_studio (참고)**
- 사용자가 보는 사이트는 Cloudflare Pages `https://ai-studio-site-853.pages.dev/ko/`이며 **수동 배포**. `site/`가 바뀌는 PR을 병합한 뒤에는 `tools/deploy_pages.ps1`(또는 `npx wrangler pages deploy site --project-name ai-studio-site --branch main`)로 직접 배포하고 파일 해시로 확인할 것. 로컬 데모 서버(`run_demo.py`, 4782)는 `C:\dev\ai_studio_wt\local_vton` 워크트리를 읽으므로 거기서 `git merge --ff-only origin/main` 해야 최신이 보임.
- #336 정면 5인 풀 배경(다인·유진·하연·단아·유림) 병합·pages.dev 배포 완료. 대비가 낮은 하연(약 2.5:1)·유림(약 1.6:1) 배경 재생성 요청을 디자인 창에 전달함 — 새 PR이 오면 검토·병합·pages.dev 재배포.
- #338 `tools/deploy_pages.ps1`, #339 Video Studio 완성 영상 브라우저 보관(IndexedDB `ais_vid_done_v1`, 최근 5개) 병합·배포. 실제 MuseTalk 생성→메뉴 이동→유지 확인은 사용자 확인 대기.

**미결**
1. Vercel 한도 해소 후 #346 화면 확인(버튼, 대기시간 메시지, 키 설정).
2. 하연·유림 배경 재생성 PR 대기.
3. 저장 주제 3건 삭제는 보류. PR #330(request_id 코드 전환) Draft 유지.
4. 숨기기→서버 보관(archive) 전환, Studio 작업의 제작 시작 승인 게이트 우회 조사, 화제 탭 지표 재설계(`HOT_TAB_METRICS_REVIEW_20261228.md`).

### 2026-12-29 오전 추가 — 트렌드 수집 감사 후속 PR-1 (Draft, 머지 금지)
- 감사 보고 `handoffs/🧭-nexus-트렌드-수집-선정-로직-감사-및-개선-설계안/report.md` 기준 PR-1 (DB 마이그레이션 0).
- 워크플로 `.github/workflows/nexus-public-trend-collector.yml`: cron `5 21 * * *`(06:05 KST)·`35 21 * * *`(06:35 KST) 추가 + `NEXUS_TREND_RUNS_PER_DAY: "6"`. push dry-run 스텝에 `NEXUS_YOUTUBE_SHORTS_DISCOVERY_ENABLED: "false"`·`NEXUS_YOUTUBE_DATA_API_KEY: ""` 고정(푸시 1회 ≈436유닛 소진 차단). schedule 실행은 Supabase 최신 daily `created_at`이 75분 이내면 수집 생략(`fresh=true`).
- `youtube_shorts_discovery.py`: `SEARCH_PUBLISHED_DAYS` 14→3, KR 쿼리 5버킷 교체(자취/리빙·직장/부부 공감·AI/테크·연말/화제·반려동물/힐링), `KR_CHART_CATEGORIES`(23/24/28/15/26)+`fetch_market_category_chart`(videoCategoryId, 1유닛), 실패 reason에 HTTP 상태코드(`HTTPError_403`).
- `trend_radar.py`: `_youtube_viral_search_plan` `% 4` 제거 — 매 daily 스캔 KR 3쿼리 고정 + 해외 2개국 회전(총 5 search.list). KR 카테고리 차트 5종은 daily 스캔·온디맨드 스냅샷에만 추가.
- `hosted_trend_worker.py`: `run_once()`가 실패 소스를 `::warning title=NEXUS collector source failures::`로 출력, `is_daily_collection_fresh()` 신선도 가드. `supabase_admin.py`: `latest_public_trend_signal_created_at()`.
- 쿼터 예산(1회 576유닛, 6슬롯 환산 3,456/10,000 = 34.6%, 화제 확산 상한 3,000 포함 최악 64.6%).
- 거버넌스 허용목록에 `feat/nexus-trend-collector-pr1-20261229` 추가(Draft 전용). PR-2(채널 적합 점수)·PR-3(채널 메타)는 미착수.

## 2026-12-31 작업 기록 (쿠팡 파트너스 1·2차 반려 대응 + NEXUS 필수 규칙 반영)

### 오늘 실측 완료 결과
- **네이버 쿠팡 26편 전부**: 본문 최상단 대표 이미지보다 위에 확정형 대가성 문구(`이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.`, `#C0392B` 19px 볼드) 반영 26/26 확인.
- **AI 가상인물 4편**: `224524798322`(시어링 봄버), `224523628929`(패딩 시우 2컷), `224528819275`(손난로), `224535124823`(문풍지) - 글 최상단 `광고, 인공지능(AI)을 기반으로 생성된 가상인물이 포함된 게시물입니다.` 4/4 반영 + 사진 5컷 좌상단 `광고, 가상 인물` 라벨 교체 5/5 라이브 확인.
- **티스토리 쿠팡 3종 공개 완료** (`39→42편`, 3편 모두 비로그인 HTTP 200 · 최상단 빨간 볼드 19px 확인):
  - `https://jtrends.tistory.com/entry/electrolux-500-efc52611-corded-vacuum-20261231`
  - `https://jtrends.tistory.com/entry/yeosu-dolsan-gatmul-kimchi-myeongdong-2kg-20261231`
  - `https://jtrends.tistory.com/entry/esodang-misugaru-365-60g-10bottle-20261231`
- **문장부호**: 제목·본문에서 긴 대시(`—`, em dash)를 쓰지 않고 하이픈(`-`)으로 쓴다(2026-12-30 지시).

### NEXUS 반영 (규칙 문서 + 코드 + 테스트, DB 마이그레이션 없음)
- 규칙 원문: `docs/BLOG_AFFILIATE_AI_DISCLOSURE_RULES.md`
- `frontend/nexus-blog-blocks.js`: 대가성 고지 블록을 본문 최상단(대표 이미지 위)으로 자동 배치하고, 쿠팡 CTA가 있는데 고지 블록이 없으면 자동 삽입. AI 가상인물 이미지가 있으면 그 바로 뒤에 AI 고지를 배치하고 발행 게이트(`jtrends`)에 `AI 가상인물 고지` 추가. `hero`/`look` 블록 `virtual_person` 체크로 사진 좌상단 `광고, 가상 인물` 라벨 + Naver 이미지 `label` 표시. 옛 문구·조건부 문구는 확정형 표준 문구로 자동 교체.
- `frontend/naver-blog-package.js`: 쿠팡 확정형 문구(상단 `#C0392B` 19px 볼드), AI 가상인물 고지/라벨, `tryon`/`lookbook`/`model` 등 가상인물 이미지 판별을 Markdown·HTML·평문 내보내기에 반영. 제목·소제목의 `—`를 `-`로 교체.
- `frontend/approval-preview.js`: 승인 미리보기 상단에 대가성 고지(빨간 19px 볼드)·AI 가상인물 고지·이미지 라벨 표시, 옛 쿠팡 문구 정규화.
- `scripts/naver_blog_auto_poster.py`: `blog_compliance_issues()` / `assert_blog_compliance()` 발행 가드 추가(누락·조건부 표현·최상단 아님·AI 고지/라벨 누락 검출).
- `api_server.py`: 초안 저장 시 이미지의 `label`·`ai_virtual_person` 메타를 보존.
- 테스트: `tests/test_blog_blocks.js`, `tests/test_naver_blog_package.js`, `tests/test_approval_preview.js`, `tests/test_blog_disclosure_compliance.py` 갱신·추가.
- 반영 브랜치: `feat/coupang-disclosure-and-ai-person-rules` (PR은 사용자/CI 확인 후 머지, 자동 머지 금지).
