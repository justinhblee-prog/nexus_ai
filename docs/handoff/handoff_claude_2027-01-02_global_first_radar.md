# NEXUS 작업 인수인계 — 글로벌 선점(KR 미진입) 레이더 (2027-01-02 KST)

작성자: 미성 (Justin 보조) · 대상 저장소: `justinhblee-prog/nexus_ai`
브랜치: `feat/nexus-global-first-radar-20270102` · 기준 `main`: `fb4ac779f988e91d82b563091df31c09a4da463a`
상태: **Draft PR (머지 금지 — 사용자 승인 전)**

사용자 지시: **"내가 원하는 거였는데, 우리 내부적인 문제였잖아"** — `public_trend_signal_observations`에 해외 여러 국가에서 이미 포착된 화제(`Jumanji` / `The Final Countdown` 계열)가 저장돼 있는데 `public_trend_signals`(현재 스냅샷)에는 0건, `KR` 관측도 없어서 화면에 올라오지 않던 내부 결함을 해외 선점 레이더로 해결한다.

---

## 1. 이번 PR에서 한 일

### 1-1. DB 마이그레이션 (신규 1개, **운영 미적용**, 추가형)

`supabase/migrations/20270103090000_nexus_global_first_radar.sql`

- `public.get_global_first_topics(p_days integer DEFAULT 14, p_min_markets integer DEFAULT 3, p_limit integer DEFAULT 20, p_include_auto_music boolean DEFAULT false, p_home_region text DEFAULT 'KR') RETURNS jsonb`
  - `STABLE`, `SECURITY INVOKER`, `SET search_path = ''`.
  - 읽기 전용 집계: `public_trend_signal_observations`의 `period_type='daily'` 최근 `p_days`일(1~14로 clamp) 관측만 사용.
  - 제목을 소문자 ASCII 토큰(`[^a-z0-9]+` 분리, 4~40자, 숫자만 제외, 내장 불용어 488개 제외)으로 나눠 **같은 고유 키워드를 공유하는 관측을 하나의 화제 묶음(cluster)**으로 집계.
  - 자격 조건: 서로 다른 2자리 국가 코드(`^[A-Z]{2}$`, 홈 지역 제외) **`>= p_min_markets`(기본 3)**, **홈 지역(KR) 관측 0건**, 키워드가 등장한 서로 다른 제목 수 **<= 40**(일반어 제외), 측정 조회수(`max_views`) 1건 이상.
  - 자동 음원(`is_auto_music_topic=true`, `- Topic` 채널/Music 카테고리): **전부 자동 음원인 묶음만 기본 제외**하고 `p_include_auto_music=true`면 포함. 자동 음원 행이 섞인 묶음은 유지하되 `is_auto_music_topic=true`, `auto_music_only=false`로 **명확히 구분**해 반환(예: `jumanji` 묶음은 58행 중 FR 32.7M 영상 1행이 자동 음원 플래그 → 🎵 배지 표시).
  - 대표 행: 묶음 안 최고 조회수 행. **같은 대표 제목에 여러 키워드 묶음이 붙는 중복은 접고**(대표 제목당 최고 조회수 → 국가 수 → 제목 수 → 키워드), 정렬은 `max_views DESC, market_count DESC, topic_count ASC, keyword ASC`, 상한 `p_limit`(1~50).
  - 반환: `available, generated_at, window_days, min_markets, home_region, include_auto_music, total_qualifying, items[]` 각 항목 `keyword, topic, region, regions[], market_count, max_views, max_velocity, first_observed_at, last_observed_at, observation_count, topic_count, is_auto_music_topic, auto_music_only, source_name, source_url`.
- `CREATE INDEX IF NOT EXISTS idx_public_trend_observations_daily_observed_at ON public_trend_signal_observations (observed_at DESC) WHERE period_type = 'daily'` 추가.
- `REVOKE ALL ... FROM PUBLIC, anon` / `GRANT EXECUTE ... TO authenticated, service_role`. 기존 테이블·행·정책·함수 변경 없음(추가형).

### 1-2. 백엔드 (`hosted_global_first.py`, `api_server.py`, `supabase_rest.py`)

- **`GET /api/hosted/workspaces/{workspace_id}/global-first?days=14&min_markets=3&limit=20&include_auto_music=false`** (신규, 읽기 전용)
  - 워크스페이스 멤버십 확인(`_require_workspace_member`, 비멤버 404), `days` 1~14, `min_markets` 2~20, `limit` 1~50 밖이면 422.
  - `read_global_first()`가 `get_global_first_topics` RPC를 호출하고, 결과 항목에 공용 `revenue_taxonomy.classify_revenue_topic()` 분류를 붙여 기존 Discovery 필터(분야/수익형)가 그대로 동작하게 함. `source_url`은 http(s)만 통과, 타임스탬프는 TZ 있는 ISO만 유지.
  - **마이그레이션 미적용 시 fail-closed**: RPC 없음(404 / `PGRST202`·`PGRST203`·`42883`)이면 200 + `available=false, reason="migration_required", items=[]` (데이터를 임의로 만들지 않음). 그 외 5xx는 502로 그대로 노출.
  - 성공 결과만 프로세스 캐시(워크스페이스·파라미터별 300초, 최대 64개). 마이그레이션 미적용 응답은 캐시하지 않음.
- `supabase_rest.py`의 `_ALLOWED_RPCS`에 `get_global_first_topics` 추가(다른 RPC/테이블 권한 변화 없음).

### 1-3. UI (`workspace.html`, `frontend/nexus-global-first.js`, `frontend/global-intelligence.css`, `frontend/i18n.js`)

- Discovery(`#view-discovery`, Country & Trend Discovery) 필터 바에 **`🌍 글로벌 선점 (KR 미진입)` 칩** 추가.
  - 클릭하면 칩 아래 전용 필터 바가 열림: **기간(최근 14일/7일)**, **최소 국가(3/5/10개국+)**, **자동 음원(- Topic) 전용 화제 포함**(기본 꺼짐 = 전용 화제 제외).
  - 목록은 `/global-first` 결과를 카드로 렌더: **`#키워드` 칩 · 대표 제목(원본 링크) · `🌍 해외 N개국 확산 · 🇰🇷 KR 아직 없음` · 국가 배지(앞 8개 + `+N`) · `첫 포착 MM-DD HH:MM` · `최고 조회수 N회` · 출처 · `원본 보기 ↗` 버튼**. 자동 음원 행이 섞인 묶음은 `🎵 자동 음원 신호 포함` 배지.
  - **기존 검색·멀티 필터 호환**: `#trend-search` 검색어(키워드/제목/출처), 국가·데이터소스·분야 멀티 선택, `수익형만` 필터가 같은 의미로 레이더 목록에 즉시 적용됨(국가 필터는 "선택한 국가 중 하나라도 포함" → KR만 고르면 당연히 0건). 칩이 켜진 동안 일반 `/trends` 재조회는 건너뛰고 클라이언트 필터만 다시 그림.
  - 칩을 끄면 기존 목록으로 즉시 복귀. DEMO 미리보기에서는 조회하지 않고 안내 문구만 표시. 마이그레이션 미적용 응답이면 "마이그레이션 적용 후 채워집니다" 안내(가짜 데이터 없음).
- `frontend/nexus-global-first.js`: 순수 헬퍼(`buildQuery`, `matchesFilters`, `filterItems`, `formatViews`, `formatObservedAt`, `countryBadges`, `renderItem`, `renderList`)를 `window.NEXUS_GLOBAL_FIRST_MODEL`로 노출. HTML 이스케이프, `target="_blank" rel="noopener noreferrer"`, http(s) 외 링크 차단.
- `frontend/global-intelligence.css`: `.gf-*` 스타일(칩·필터바·카드·국가 배지·배지·모바일 1열).
- `frontend/i18n.js`: 새 정적 문구 EN/JA 번역 추가.
- `BUILD` 26 → 27, `workspace.html` 표기 `v1.0.1 (빌드 27)`, `CHANGELOG.md` 빌드 27 항목.

### 1-4. 테스트 / CI

- `tests/test_global_first_radar.py` (신규 23건): 파라미터 clamp, 항목 정규화·분류·이상값 차단, RPC 인자·list/dict 응답, 마이그레이션 미적용 fail-closed, 다른 오류 전파, 엔드포인트 멤버십 404·검증 422·캐시·자동 음원 토글 전달·502, 마이그레이션 계약(추가형/권한/invoker/clamp/자격 규칙/반환 키/불용어/대표 제목 중복 제거), UI 배선 계약.
- `tests/test_global_first_ui.js` (신규): 쿼리 빌더, 기존 검색·멀티 필터 의미(국가 교집합·KR 0건·분야·수익형·검색어), 카드 마크업(제목·국가 배지·첫 포착·최고 조회수·원본 링크·자동 음원 배지), XSS/위험 링크 차단, 빈 상태, Discovery 배선 계약.
- `.github/workflows/shorts-runtime-checks.yml`: `node --check frontend/nexus-global-first.js` + `node tests/test_global_first_ui.js` 단계 추가.
- `scripts/check-development-governance.py`: `feat/nexus-global-first-radar-20270102`를 `commissioned_main_head`에 추가(Draft PR 유지).
- 로컬 검증: `python -m unittest tests.test_global_first_radar tests.test_app_version` 26건 OK, 관련 기존 테스트(`test_global_intelligence_ui`, `test_workspace_localization_coverage`, `test_workspace_dynamic_localization`, `test_trend_search_multifilter`) 포함 148건 OK(skip 13), `node tests/test_global_first_ui.js` 통과, `node --check` 통과.

---

## 2. 유지 / 변경 / 한계

- **유지**: `public_trend_signals` 스냅샷·`/trends` 검색·멀티 필터·시뮬레이션·API 키·인텔리전스 대시보드·기존 테이블/RLS/RPC 전부 그대로. 마이그레이션은 함수 1개 + 부분 인덱스 1개만 추가.
- **변경**: Discovery에 `글로벌 선점 (KR 미진입)` 칩과 전용 목록/필터 바, `GET /api/hosted/workspaces/{ws}/global-first` 엔드포인트, BUILD 27.
- **한계**:
  1. **운영 Supabase에 마이그레이션 미적용** — 적용 전까지 이 칩은 "마이그레이션 대기" 안내만 표시(가짜 데이터 없음). 운영 적용은 별도 승인 후 main agent가 `20270103090000_nexus_global_first_radar.sql`을 실행하면 됨.
  2. 키워드 묶음은 **라틴 문자(ASCII) 제목 토큰** 기준 휴리스틱 — 한국어·일본어·힌디어 등 비라틴 제목은 키워드 추출 대상이 아니다. 불용어 488개로 일반어를 걸러도 "khan", "salman", "taapsee" 같은 고유명사 토큰이 대표 라벨이 되므로 카드에는 대표 제목을 함께 크게 표시한다.
  3. `KR` 첫 포착 지연(lag) 조건은 이번 범위에서 "KR 관측 0건"만 구현했다. KR 관측이 있으나 늦은 경우는 자격에서 제외된다.
  4. 자동 음원은 "전부 자동 음원인 묶음"만 기본 제외한다. 자동 음원 행이 일부 섞인 묶음(예: `jumanji`, `khan`)은 유지하고 `🎵 자동 음원 신호 포함`으로 표시한다 — 32.7M FR 영상이 자동 음원 플래그라서 기본 행 단위 제외를 적용하면 정작 사용자가 찾은 사례가 묻히기 때문.
  5. 같은 사건이라도 언어·표현이 다른 제목은 다른 키워드로 남는다("jumanji"와 "쥬만지"는 합쳐지지 않음).

---

## 3. 실측 검증 (운영 DB 읽기 전용 프로브)

- 방법: 운영 Supabase(`lmdhgqfqvfyymfrovaty`)에 **SELECT만**(Supabase Management API `database/query`)으로 `get_global_first_topics` 함수 본문과 동일한 쿼리를 실행. `2027-01-02T03:48:51Z`(KST 12:48) 기준, `days=14, min_markets=3, limit=20, include_auto_music=false, home='KR'`, 자격 묶음 `total_qualifying = 666`.
- 실측 Top 5:

| # | 키워드 | 해외 국가 수 | 최고 조회수 | 첫 포착(UTC) | 대표 제목 | 원본 |
|---|---|---|---|---|---|---|
| 1 | `khan` | 15개국 | 58,925,925 | 2026-12-19 05:15 | Shah Rukh Khan viral dance performance \| Tu Mil Jaaye Song | [youtube.com/watch?v=xLaer69RggM](https://www.youtube.com/watch?v=xLaer69RggM) |
| 2 | `salman` | 12개국 | 35,611,176 | 2026-12-26 13:07 | Monster Title Glimpse - Salman Khan \| Nayanthara \| … | [youtube.com/watch?v=GYgYqnsIUnU](https://www.youtube.com/watch?v=GYgYqnsIUnU) |
| 3 | **`jumanji`** | **17개국** | **32,734,401** | 2026-12-19 05:15 | `@therock asked me for The Final Countdown at Jumanji fan event in Paris! He didn't expect this..🤯` | [youtube.com/watch?v=2rofb0f_-yo](https://www.youtube.com/watch?v=2rofb0f_-yo) |
| 4 | `baawri` | 4개국 | 25,594,548 | 2026-12-28 22:29 | Baawri - Official Trailer \| Taapsee Pannu \| Prime Video India | [youtube.com/watch?v=hJy8XoK2ZBY](https://www.youtube.com/watch?v=hJy8XoK2ZBY) |
| 5 | `vice` | 6개국 | 22,782,466 | 2026-12-19 05:15 | Boom Clap Trend 😱 \| VICE CITY \|GTA 6 GAMEPLAY | [youtube.com/watch?v=KV2GlW28crU](https://www.youtube.com/watch?v=KV2GlW28crU) |

- **`jumanji` 묶음 상세**: 17개국 `AU, BD, BE, CA, DE, EG, FR, GB, HK, IN, IT, MY, NL, NZ, PH, PK, ZA`(KR 없음), 관측 58행 · 제목 14개, 최고 조회수 32,734,401(FR `YouTube shortsSearch FR`), 첫 포착 2026-12-19 05:15 UTC = KST 14:15, `is_auto_music_topic=true`(FR 32.7M 영상 1행이 자동 음원 플래그, 나머지 57행은 일반) · `auto_music_only=false`.
- 참고: `Julien Cohen`은 관측 제목이 아니라 한국어 재가공 영상 설명란의 원본 출처 표기다. DB 제목에는 `Jumanji`/`The Final Countdown`으로만 존재하며(`julien` 검색은 FR `julien courbet` 2행뿐), 위 `jumanji` 묶음이 그 사건(파리 쥬만지 팬 이벤트 · The Final Countdown)을 정확히 잡는다. main agent의 전수 검색(141행·18개국)은 weekly 중복 56,692행과 14일 창 밖(12/19 이전) 행까지 포함한 수치이고, 레이더는 규칙대로 daily·최근 14일만 읽어 58행·17개국으로 집계한다.
- 프로브 원문 JSON: 작업 폴더 `work_global_radar/probe_final_out.json` (필요 시 PR 본문에 첨부). 운영 DB에는 어떤 DDL/DML도 실행하지 않았다.

---

## 4. 다음 단계 (승인 후)

1. PR 리뷰·CI 통과 확인 → Draft 해제/머지(사용자 승인 후).
2. 운영 Supabase에 `20270103090000_nexus_global_first_radar.sql` 적용(별도 승인). additive 함수 + 부분 인덱스라 배포 전후 어느 순서로 적용해도 안전.
3. 배포 후 Discovery에서 `🌍 글로벌 선점 (KR 미진입)` 칩 클릭 → `jumanji`(17개국·32.7M·첫 포착 12-19) 카드 확인, 기간/최소 국가/자동 음원 포함 토글·검색어·멀티 필터 동작 확인.
