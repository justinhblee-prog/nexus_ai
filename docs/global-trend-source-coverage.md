# 글로벌 트렌드 데이터 소스 커버리지 및 구현 현황

> 기준 브랜치: integration/nexus-safe-stack-20261206
> 목적: 실제 구현된 수집 소스와 향후 연동 후보를 구분하고 국가별 커버리지를 과장하지 않도록 한다.

## 1. 현재 코드에 구현된 수집기

| 소스 | 수집 방식 | 적용 범위 | 구현 상태 | 주의사항 |
|---|---|---:|---|---|
| Google News RSS | 국가/언어별 RSS | 설정된 46개 시장 | trend_radar.RSS_FEEDS 구성 | 뉴스 RSS 항목 관측이며 전체 뉴스 시장을 대표하지 않음 |
| Google Trends Trending RSS | 국가별 trending RSS | 설정된 46개 시장 | trend_radar.RSS_FEEDS 구성 | 검색 관심도/급상승 RSS 신호. 전체 검색량 또는 완전한 Trends API가 아님 |
| BBC News RSS | 공개 RSS | GB | 구성됨 | 영국 뉴스 보조 피드 |
| Hacker News API | 공개 Firebase API | GLOBAL | 구현됨 | 기술 커뮤니티 편향이 있는 글로벌 신호이며 전 세계 일반 여론 대표값이 아님 |

현재 구현은 Google News 및 Google Trends RSS를 시장별로 구성하고 BBC News와 Hacker News를 보조한다. 이는 여러 국가에서 검색·뉴스 신호를 관측하기 위한 시작점이지 글로벌 인터넷 전체를 대표하는 빅데이터 수집 체계가 아니다.

### 현재 설정된 시장 46개

trend_radar.MARKET_REGIONS 기준:

KR, US, JP, GB, CA, AU, DE, FR, ES, IT, BR, MX, IN, ID, SG, MY, TH, PH, VN, TR, NL, SE, NO, DK, FI, PL, CH, AT, BE, AR, CL, CO, ZA, NG, EG, AE, SA, NZ, IE, PT, IL, HK, TW, PK, BD, KE

- 국가별 Google News RSS 및 Google Trends RSS가 구성되어 있다.
- 구성된 시장은 수집 설정의 범위이지 최근 수집 성공 또는 현재 데이터가 존재한다는 뜻이 아니다.
- 세계지도에 포함된 178개 국가/지역 도형과 설정된 46개 수집 시장은 서로 다른 개념이다.
- 미설정 국가를 수집 완료 또는 데이터 없음으로 오인하지 않는다.

## 2. 추가 연동 후보 — 아직 구현 완료로 간주하지 말 것

| 영역 | 후보 소스 | 지역적 중요성 | 현재 상태 |
|---|---|---|---|
| 검색 | Bing, Naver DataLab/API HUB, Baidu | 글로벌·한국·중국 | NAVER는 별도 opt-in adapter PR에서 구현 중. 이 collector schedule에 연결된 상태가 아님 |
| 소셜/커뮤니티 | Reddit, X, Weibo, Bluesky, Mastodon, WeChat | 북미·유럽·중국·글로벌 | 후보. 자동 수집 활성화 아님 |
| 숏폼/영상 | YouTube, TikTok, Douyin, Bilibili, Kuaishou | 글로벌·중국·동남아 | 후보. 공식 API/정책/쿼터 확인 필요 |
| 커머스 | Amazon, Alibaba, Taobao, Shopee, Lazada, Tokopedia, retaildb | 국가별 상거래 시장 | 후보. 상품/판매 데이터 사용권과 재배포 조건 확인 필요 |
| 리뷰/소비자 | Xiaohongshu, Yelp, Trustpilot | 중국·북미·유럽 | 후보. 접근 조건 및 콘텐츠 이용 조건 확인 필요 |
| 기술 | GitHub, Product Hunt | 글로벌 개발자 시장 | Hacker News 외 별도 connector 후보 |
| 앱/게임 | Google Play, App Store, Steam | 글로벌 | 후보. 공개 API/정책 범위 확인 필요 |
| 음악/엔터테인먼트 | Spotify charts, Apple Music, YouTube Music | 글로벌·지역별 | 후보. 차트 데이터의 이용 허용 범위 확인 필요 |
| 뉴스/공공 데이터 | GDELT DOC 2.0, GDELT 15분 단위 Events/GKG 파일, 국가별 공개 RSS, World Bank, IMF, OECD, UN Comtrade | 글로벌 | GDELT DOC 2.0에는 선택 트렌드 기사 근거 조회용 격리 adapter 코드가 추가됨(PR #143). 예약 collector 연결·자동수집·DB 저장은 아님. Events/GKG 파일과 거시경제 데이터는 후보 |
| 과학/문화 | OpenAlex, Crossref, arXiv, Wikidata | 글로벌 | 후보. 트렌드 신호의 목적에 맞는 지표 설계 필요 |

후보 목록은 제품의 장기 확장 범위를 정리한 것이다. 실제 API 연동, 자동 수집, 데이터 저장 또는 운영 활성화가 끝났다는 의미가 아니다.

GDELT DOC 2.0의 격리된 선택 트렌드 증거 조회 client는 PR #143에서 추가되었다. 공식 DOC API는 무료·무키 접근이지만 요청 간격 제한이 있으므로 client는 최소 5초 간격과 제한된 429 재시도를 적용한다. 이 코드는 사용자가 선택한 주제에 대한 뉴스 기사 근거를 조회할 뿐, 글로벌 키워드 발굴 collector나 예약 수집기가 아니다. GDELT의 기사 관측 국가/언어/seen time은 원천 필드 그대로 보존하며 ISO 국가코드·인기도·감성·전파 인과관계를 추정하지 않는다. 공식 문서: https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/ 및 https://www.gdeltproject.org/.

## 3. NAVER adapter 경계

NAVER DataLab/Search Trend는 기존 글로벌 데이터 소스 계획에 포함되어 있었다. 별도 adapter PR은 신규 소스 선정이 아니라 연동 경로 구현이다.

현재 adapter의 안전 조건:
- opt-in 및 기본 비활성화
- 서버 측 credentials 필요
- 요청 전에 durable monthly budget guard 확인
- 요청량/키워드 그룹 제한
- ephemeral-only 처리
- 자동 cache, persistence, scheduled collection, automatic activation 없음

따라서 adapter 코드가 존재해도 collector worker에서 실제 호출되거나 운영 데이터로 저장된다고 가정하지 않는다. collector 연결과 활성화는 별도 변경 및 명시적 승인 대상이다.

## 4. 수집·저장 파이프라인 상태

현재 구조:

trend_radar.scan_global_trends
→ Google News / Google Trends RSS + BBC + Hacker News 수집
→ SQLite의 trend_recommendations, source_health, radar_scans 기록
→ opt-in hosted_trend_worker
→ Supabase의 현재 public trend signals / scan status / append-only observations
→ hosted_trend_store의 정규화·중복 제거·시장별 집계·시계열
→ /api/hosted/workspaces/{workspace_id}/intelligence
→ Global Intelligence 지도와 분석 UI

데이터 해석 규칙:
- 유효한 빈 RSS 응답은 수집 성공 + 신호 없음이다.
- HTTP/네트워크/XML 파싱 오류는 수집 실패다.
- 실패한 소스의 마지막 정상 신호를 유지할 수 있지만 stale 상태를 표시해야 한다.
- 과거 관측 이력은 append-only observations에서만 계산한다.
- 현재 신호 목록과 과거 관측 시계열은 서로 다른 데이터다.
- 관측 이력이 없으면 시계열을 생성하거나 보간하지 않는다.
- source-local rank/score를 서로 다른 플랫폼의 인기 점수로 합산하지 않는다.
- null은 측정 불가/미제공이며 0으로 치환하지 않는다.

## 5. Collector workflow 운영 게이트

.github/workflows/nexus-public-trend-collector.yml은 아래 조건을 모두 만족하는 명시적 수동 실행에서만 Supabase 쓰기를 허용하도록 설계되어 있다.

1. Repository Actions variable NEXUS_TREND_COLLECTOR_ENABLED=true
2. workflow_dispatch 수동 실행
3. 입력 confirm_live_write=true
4. NEXUS_SUPABASE_URL 및 NEXUS_SUPABASE_SECRET_KEY 또는 NEXUS_SUPABASE_SERVICE_ROLE_KEY secrets 존재

Schedule 및 push 이벤트는 공개 피드 dry-run만 수행하며 Supabase 쓰기는 하지 않는다. 예약 실행도 사용자별 명시 승인 없이 운영 데이터를 변경하지 않도록 dry-run으로 제한한다. 이 문서는 workflow 동작을 설명하는 것이며 현재 repository variable/secrets의 실제 값이나 collector 활성 상태를 주장하지 않는다.

사용자 명시 승인 전에는 workflow를 수동 실행하거나 위 활성화 조건을 변경하지 않는다. 유료 provider, 유료 API, Production DB 쓰기 및 Production 배포도 별도 승인 없이는 금지한다.

## 6. 다음 확장 순서

1. 기존 46개 시장의 RSS source health/freshness/coverage를 실제 데이터로 검증한다.
2. 소스별 라이선스·상업적 이용·저장/재배포·쿼터 정책을 표준 inventory에 기록한다.
3. 무료 공개 API부터 adapter contract를 통일한다: source_id, market, language, observed_at, source_url, metric, coverage_status, error.
4. 소스별 collector를 feature flag와 budget guard 뒤에 둔다.
5. source health, stale status, coverage gap을 Global Intelligence 화면에 노출한다.
6. 국가 간 확산 분석은 canonical topic/entity, 시간 순서, 원천 간 연결 근거가 확보된 뒤 구현한다.
7. 실제 증거가 충분하지 않으면 예측을 보류하고 분석가에게 추가 조사 후보만 제시한다.

## 7. 운영자에게 전달할 정확한 표현

- 정확: “46개 시장에 Google News/Google Trends RSS 수집 설정이 구성되어 있습니다.”
- 부정확: “46개국 글로벌 트렌드 데이터 수집이 완료되었습니다.”
- 정확: “NAVER Search Trend adapter는 opt-in 구현 경로이며 기본 비활성화입니다.”
- 부정확: “NAVER 트렌드가 자동으로 수집되고 있습니다.”
- 정확: “현재 동일 제목이 여러 시장에서 관측되었습니다.”
- 부정확: “해당 트렌드가 한 국가에서 다른 국가로 전파되었습니다.” (시간 순서와 전파 증거가 없으면 금지)
