# NEXUS 작업 인수인계 — 검색·멀티필터·수집기 보완 (2027-01-02 KST)

작성자: 미성 (Justin 보조) · 대상 저장소: `justinhblee-prog/nexus_ai`
브랜치: `feat/nexus-search-multifilter-collector-20270102` · 기준 `main`: `eab10ed82f` (빌드 25, PR #399)
상태: **Draft PR (머지 금지 — 사용자 승인 전)**

---

## 1. 이번 PR에서 한 일

### 1-1. 내용(키워드) 직접 검색 + 필터 멀티 선택 (핵심 요청)

- **백엔드 `GET /api/hosted/workspaces/{id}/trends`** (`hosted_trend_store.read_shared_trends`, `api_server.hosted_workspace_trends`)
  - `q`: `topic`, `ai_reason`, `canonical_topic_label`, `source_name` 대소문자 무관 부분일치. PostgREST `or=(…ilike.*q*…)`로 **해당 기간 전체 저장 행**을 조회하므로(최대 1,000행) 화면에 실려 있던 상위 100행 밖의 낮은 순위 신호도 찾는다.
  - `region` / `source` / `category`: **여러 값 동시 선택**. `?region=KR`(기존 단일 호출 그대로), `?region=KR,US`, `?region=KR&region=US`, `region=["KR","US"]` 모두 같은 하나의 선택으로 정규화한다(`normalize_multi_values`). `ALL`/`전체`/`*`는 "제한 없음".
  - `opportunity=monetizable`, `freshness=24h|48h|7d`, `min_views=N` 조건도 서버에서 같은 규칙으로 필터.
  - 필터가 없으면 응답은 이전과 동일(`filtered:false`). 필터가 있으면 `filters`, `matched_count`, `unfiltered_count`를 함께 돌려주고, **집계(시장·출처·커버리지)는 전체 스냅샷 기준 유지**한다(검색 중 지도 숫자가 흔들리지 않게).
  - 필터·검색이 있는 요청에서는 on-demand 폴백 스냅샷을 섞지 않는다(섞으면 필터가 조용히 풀림).
- **Discovery 화면 (`workspace.html`)**
  - `국가·지역`, `데이터 소스`, `분야`를 체크박스 드롭다운(요약 라벨 "전체 / N개 선택", **전체 선택 / 전체 해제** 버튼)으로 바꿨다. 기존 `select#trend-region-filter`/`#trend-source-filter` 자리와 id를 유지.
  - 새 `분야` 필터는 수익 분류(`revenue_category`: 패션·뷰티/리빙·꿀템/AI·테크/코미디·밈/펫·키즈/시사·뉴스/기타) 기준.
  - 키워드 입력창에 **검색 버튼, Enter 조회, 초기화 버튼**을 추가. 입력 중에는 기존처럼 즉시 로컬 필터, Enter/검색 시 서버 조회(`/trends?q=…`).
  - 상단 상태줄에 `검색·필터 결과 N건 / 전체 M건` 표시. 지도 마켓 카드 클릭은 그 국가 하나만 선택되도록 유지.
  - `기간(일간/주간)`·`수익형만`은 성격상 단일 값 유지(기간은 저장 파티션, 수익형은 이진 토글).
- **대시보드 전역 인텔리전스 (`frontend/global-intelligence.js`, `global-intelligence.css`, `i18n.js`)**
  - `국가`, `카테고리`, `관심 분야`, `Shorts 검증` 네 필터를 `<select>` → 체크박스 멀티 선택(전체 선택/해제)으로 확장. 아무것도/전부 선택 = 전체, 하나만 선택하면 예전 단일 값과 동일.
  - `게시 시간(24h/48h/7d)`, `최소 조회수`, `정렬`은 서로 배타적인 창/정렬이라 단일 유지.
  - 새 라벨(전체 선택/전체 해제/검색/초기화)의 en·ja 번역 추가.

### 1-2. 시뮬레이션 메뉴 (`frontend/nexus-simulation.js`, `nexus-simulation.css`)

- **키워드(내용) 검색**: 규칙(`S.rule.q`)에 "영상 제목 키워드"를 추가. 스트립의 `제목 검색` 입력에 넣고 Enter(또는 포커스 아웃) 시 조건으로 적용된다. 조건 판정(`fits`)에 들어가므로 적중률·분포·"지금 이 조건에 맞는 영상"이 모두 같은 규칙으로 계산된다.
- **필터 멀티 선택**: `분야`·`나라`를 체크박스 멀티 선택(전체 선택/해제)으로 바꿨다. 국소 OR(선택한 분야 중 하나 / 선택한 나라 중 하나), 필터 간 AND. 기존 localStorage(`nexus-simulation-v2`)의 문자열 `cat`/`country`는 자동으로 배열로 이전.
- 시뮬레이션은 네트워크를 부르지 않는다는 원칙 유지(검색도 로드된 기록에만 적용).

### 1-3. 수집기: 중복 저장 제거

- **원인(실측, 2027-01-02 Supabase `lmdhgqfqvfyymfrovaty`)**:
  - 최근 48시간 `public_trend_signals` 2,581행 = daily 1,475 + weekly 1,106. 이 중 **weekly 1,106행 중 1,081행이 daily와 `(region, source_name, topic)`까지 동일**.
  - `YouTube mostPopular`는 국가마다 정확히 2벌(IN 32+32=64, KR 26+26=52, US 27+27=54, JP 27+27=54 …) — weekly 패스가 같은 live 피드를 그대로 다시 받아 `period_type='weekly'`로 한 벌 더 저장했기 때문(`scan_global_trends("weekly")`는 YouTube 검색 확장만 빼고 동일하게 수집).
  - `(region, source_url)` 기준 고유 1,040건이라는 수치는 일부 과장: Google Trends는 지역당 URL 1개(46 URL에 453개 주제), `KR 검색·쇼핑 큐레이션`은 URL 1개에 26개 주제라 원래 URL이 겹친다. **진짜 중복은 daily/weekly 2벌(1,081행)**.
- **수정**:
  - `hosted_trend_worker.run_once`: daily만 수집·저장(`for period in ("daily",)`). weekly 패스 제거.
  - `hosted_trend_store.read_shared_trends(period_type="weekly")`: 주간 보기는 **현재 daily 스냅샷**을 읽는다(`stored_period = "daily"`). 기존 weekly 행이 남아 있어도 무시하므로 즉시 중복 노출이 사라진다.
  - 운영 DB에 이미 쌓인 `period_type='weekly'` 행 정리는 **별도 승인 후 1회 SQL**(아래 4-2).

### 1-4. 수집기: 누락 보완 (안전하게 검증한 범위)

- **요즘.zip 밈 RSS**: `parse_rss_items` 기본 상한 12건이 앞의 월간 정리 3건을 먼저 세어 밈 9건만 남겼고, 11/13 등록된 **`체포하겠어` 밈 페이지(제목 "아일릿 노래가 '취뽀하겠어'로, 칼퇴 다짐까지 번진 밈", https://yozm.zip/meme/3793h5)가 36번째 항목이라 잘렸다**. 실시간 RSS 확인: 36항목 중 33항목이 `/meme/`. → `fetch_yozm_source`가 `YOZM_RSS_ITEM_LIMIT=80`으로 전부 읽은 뒤 `/meme/`만 남기도록 수정(추가 요청·추가 쿼터 없음, 같은 1회 요청).
- **KR 쇼츠 검색 질의 확대**: 기존 KR 바이럴 질의 9개에는 댄스·챌린지 계열이 없어 `체포하겠어` 챌린지를 한 번도 못 잡았다. 실시간 YouTube `search.list`(KR, videoDuration=short, 3일, order=viewCount)로 확인: `체포하겠어` → 10건(조회수 95만~883만, 12/26~12/31 업로드), `아이돌 챌린지` → 10건(8~871만, 12/30~31), `유행 챌린지` → 10건(2.4만~97만, 12/30~1/1). → KR `viral_entertainment` 질의 맨 앞에 `아이돌 챌린지`, `유행 챌린지` 추가(호출 수 증가 없음 — 로테이션 풀만 확장).
- **뉴스 오분류 수정 (`revenue_taxonomy.py`)**: `_NEWS_TERMS`의 "체포" 때문에 제목 `체포하겠어`가 범죄 뉴스(`revenue_excluded`)로 분류되어, 대시보드 기본 응답(`include_news=False`)에서 **아예 숨겨졌다**. 오탐 가드 `("체포", "체포하겠어")` 추가(실제 "경찰 체포" 기사는 그대로 뉴스).
- **차트 시뮬레이션 중복 계측 수정 (새 마이그레이션 `20270102180000_nexus_simulation_chart_hour.sql`)**: `get_public_trend_simulation`의 `chart` 소스가 `observed_at` 원시값으로 GROUP BY 해 daily/weekly 2분 차이 관측을 별개 "수집"으로 셌다(14일 관측 23,301행 → 원시 16,720 → 시간 단위 9,390, 약 44% 유령 중복). `get_public_trend_expert_points`가 이미 쓰는 `date_trunc('hour', observed_at)` 묶음을 시뮬레이션에도 적용. **운영 DB 미적용(PR 검증만)**.

---

## 2. 실측 진단 (PR 본문과 같은 수치)

| 항목 | 실측(2027-01-02, Supabase) | 판정 |
| --- | --- | --- |
| 48h `public_trend_signals` | 2,581행 = daily 1,475 + weekly 1,106, 고유 `(region, source_url)` 1,040 | weekly 1,081행이 daily와 동일 → **이번 PR에서 수정** |
| `YouTube mostPopular` | 국가별 daily+weekly 2벌 (IN 32+32, KR 26+26, US 27+27, JP 27+27) | weekly 패스 제거로 해소 |
| 신선도(fresh_24h) | KR 402행 중 `published_at` 24h 이내 = 소수(YouTube KR차트 Entertainment 48행 0건) | **지표 성격 주의**: 발행시각 기준이라 차트 상주곡·역주행·비영상(Google Trends/News/큐레이션 `published_at` NULL)은 구조적으로 0. 수집 신선도(최근 스캔 시각)와 다른 축 |
| KR Null | KR 402행 중 `published_at` NULL 94(23.4%), `views` 0/NULL 112(27.9%), `category_id` NULL 112(27.9%) | 전부 비영상(Google Trends 20·KR 검색큐레이션 26·KR 쇼핑뉴스 20·Google Trends KR검색 20·Google News 8) + 요즘.zip(views/category 없음, 18) — 영상 소스는 NULL 0 |
| 수집 주기 | 실제 스캔: 1/1 01:18·03:09·04:21(수동 dispatch) · 06:57 · 19:53 UTC, 12/31 16:13·19:52·23:43 등 **하루 2~5회** | 스티어링의 "하루 1회"는 `public_trend_scans`가 period별 1행 upsert라 최신 1건만 보여 생긴 오해. 스케줄 지연은 있음(6h cron이 1.5h 늦게 도는 경우) |
| 숏폼 플랫폼 | TikTok 0 · Instagram 0 · X 0 · Reddit 0 | Reddit은 `HTTP 403`(probe 실패로 전 피드 skipped), TikTok/IG/X는 **수집기 자체가 없음**(외부 앱 키/OAuth 필요) |
| `YouTube KR차트` | Comedy·Entertainment·Science & Technology·Pets & Animals·Howto & Style 5개 | Music(10)은 자동 음원 노이즈·시뮬레이션 제외 대상이라 넣지 않음(대신 챌린지 검색 질의로 보완) |
| `shortsSearch` | 최신 스캔 KR 9·GB 25 (KR 질의 1회/런) | 질의 풀에 챌린지 2종 추가(호출 수 동일) |
| `요즘.zip 밈 RSS` | 최신 스캔 9건(12건 상한) | 전량(33밈) 읽도록 수정 |
| 차트 시뮬레이션 관측 중복 | 14일 chart 관측 23,301행 → 원시 16,720 → 시간 묶음 9,390 | 마이그레이션으로 수정(미적용) |
| wide 수집 나이 컷 | 46개국 차트에서 `video_age_hours > 168`(7일) 폐기, 시뮬레이션도 `published_at ≥ found−7일` | **역주행(11/13 업로드) 밈은 wide/시뮬레이션 데이터에 구조적으로 안 들어옴** — 이번 범위 밖, 한계로 기록 |

---

## 3. 유지 / 변경 / 한계

- **유지**: 기존 단일 값 API 호출(`?region=KR`, `?period=daily`)·응답 형태(필터 없을 때 그대로), 시뮬레이션 통계 원칙(확인 기간 분리·다중 시도 보정·미측정은 unknown), 승인/게시 게이트 없음(시뮬레이션은 네트워크·승인 없음), `#trend-*` id, `[data-filter="country"]` 등 기존 선택자.
- **변경**: `/trends`에 검색·멀티필터 파라미터, Discovery 멀티 체크박스+검색/초기화 버튼, 대시보드 4개 필터 멀티 선택, 시뮬레이션 제목 검색+분야/나라 멀티, weekly 수집 제거·주간 보기=daily 스냅샷, 요즘.zip 상한 확대, KR 챌린지 질의 2개, `체포하겠어` 뉴스 오분류 가드, 차트 시뮬레이션 시간 묶음 마이그레이션(신규 파일).
- **한계**:
  1. TikTok·Instagram·X 수집은 외부 앱 키/OAuth가 없어 미구현. Reddit은 클라우드 IP 403 → 프록시/키 필요.
  2. Music(10) 차트·"쇼츠 인기곡" 전용 차트는 YouTube Data API에 없고, Music은 자동 음원 노이즈·시뮬레이션 제외 설계와 충돌해 넣지 않음.
  3. `체포하겠어` 밈의 요즘.zip 제목은 `취뽀하겠어` 문구라 제목만 저장하는 현 스키마에서는 `체포하겠어` 키워드로 안 잡힘(RSS description은 저장 안 함 → 컬럼 추가 필요).
  4. wide 46개국 차트/시뮬레이션은 업로드 7일 이내만 유지 → 오래된 영상의 역주행은 빠짐.
  5. 차트 시뮬레이션 마이그레이션은 운영 DB 미적용(승인 필요). 기존 weekly 중복 행 정리 SQL도 별도 승인.
  6. 스케줄 지연(6h cron이 1.5h 늦게 실행)·`Workers Builds: nexus-ai` 실패는 기존 main 상태(이번 PR과 무관).
  7. 유튜브 쿼터: `NEXUS_TREND_RUNS_PER_DAY=6` 가정 시 호출 수는 늘리지 않았으나(질의 풀만 확장), 검색 질의 확대(호출 수 증가)는 쿼터 여유 확인 후 다음 단계.

---

## 4. 다음 단계 (승인 후)

1. PR 머지 → Vercel 자동 배포. `git pull`은 집 PC에서.
2. 운영 DB에 새 마이그레이션 `20270102180000_nexus_simulation_chart_hour.sql` 적용(별도 승인).
3. 기존 weekly 중복 정리(선택, 별도 승인): `DELETE FROM public.public_trend_signals WHERE period_type='weekly';` (주간 보기는 daily를 읽으므로 화면 영향 없음). 스캔 행은 유지 가능.
4. Reddit 수집 복구(프록시/키) 및 TikTok·Instagram·X 키 확보.
5. 요즘.zip RSS `description` 저장(컬럼 추가) 시 밈 검색 정확도 개선.
6. (지표) 대시보드 "24h 이내" 필터는 `published_at` 기준임을 UI에 더 분명히 표기 — 수집 신선도와 구분.

## 5. PR #400(빌드 26, `feat/ai-topic-orders`)과의 관계

- 이 PR은 `main`(`eab10ed82f`) 위에 있다. #400이 바꾸는 파일: `BUILD`, `CHANGELOG.md`(빌드 26 한 줄, 38행 부근), `workspace.html`(3441행 버전 라벨), `api_server.py`(auto-make·lipsync 구간), `hosted_trend_worker.py`(run_once 끝 auto_orders 블록), `scripts/check-development-governance.py`(231행 긴 allowlist 한 줄).
- 이 PR은 그 라인들을 건드리지 않는다: `BUILD` 미변경, CHANGELOG는 `## 1.0.1` 제목 바로 아래(13행 부근)에 추가, `api_server.py`는 `/trends`(≈3448행)·`/intelligence`는 미변경, `hosted_trend_worker.py`는 `run_once`의 for 루프 첫 줄만 수정, 거버넌스 allowlist는 긴 한 줄을 건드리지 않고 **별도 `if head_ref == …: commissioned_main_head = True` 블록**으로 추가.
- 예상: 두 PR 모두 머지 가능(충돌 0). 단 #400이 먼저 머지되면 빌드 번호 26 위에 이 PR의 CHANGELOG 줄이 함께 남는다.
