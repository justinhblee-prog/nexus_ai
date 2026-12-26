# 전 채널 발행 기록 (publish_reports)

채널: 티스토리 · 네이버 블로그 · YouTube · TikTok · Instagram · Threads

## 기록 API

`POST /api/publish/report` (Supabase Bearer 또는 `X-Api-Key: nxk_...`)

```json
{
  "post_id": "고유 ID",
  "platform": "tistory | naver_blog | youtube | tiktok | instagram | threads",
  "title": "제목",
  "url": "https://...",
  "status": "published | uploaded_private | inbox_delivered | failed | draft_saved",
  "category": "카테고리",
  "coupang_links": ["링크 코드 또는 URL"],
  "published_at": "2026-12-26T00:00:00+09:00",
  "error": "실패 시 사유"
}
```

기존 필드 `channel`/`editor_url`/`saved_at`도 그대로 동작합니다(platform/url이 우선).

`GET /api/publish/report?limit=50` 응답: `items`, `summary`(누적), `by_channel`(채널별 누적·오늘), `today`(오늘 발행/실패, KST 기준).

## X-Api-Key E2E 검증 절차

비밀값은 출력하지 않습니다. 키는 환경변수로만 전달합니다.

```bash
export NEXUS_BASE_URL="https://<배포 도메인>"
export NEXUS_API_KEY="nxk_..."   # 설정 화면에서 발급, 채팅/로그에 남기지 않음
curl -s -o /dev/null -w "%{http_code}\n" -H "X-Api-Key: $NEXUS_API_KEY" \
  "$NEXUS_BASE_URL/api/naver-blog/manifest?channel=naver_blog&limit=1"
curl -s -o /dev/null -w "%{http_code}\n" -H "X-Api-Key: $NEXUS_API_KEY" \
  "$NEXUS_BASE_URL/api/publish/report?limit=1"
```

기대 결과: 둘 다 `200`. Bearer 토큰 없이 통과해야 합니다.
실측 기록(2026-12-26): 이 작업 환경에는 운영 `nxk_` 키가 없어 라이브 실측은 수행하지 못했습니다.
키를 가진 집 PC에서 위 절차로 확인하고 결과를 이 문서에 날짜와 함께 추가하세요.
단위 테스트 `tests/test_publish_reports_all_channels.py`가 API 키 경로의 필드 전달을 검증합니다.

## 백필

```bash
python3 scripts/backfill_publish_reports.py            # dry-run (2026-12-26 티스토리 3편 포함)
NEXUS_API_KEY=nxk_... python3 scripts/backfill_publish_reports.py \
  --base-url https://<배포 도메인> --apply              # 기존 기록은 건너뜀
```

## 네이버 실행기

- `scripts/start_naver_poster.bat` → `-ExecutionPolicy Bypass`로 ps1 실행
- Chrome 9222가 안 열리면 죽은 `nexus_naver_chrome` 프로세스와 `Singleton*` 잠금을 정리하고
  Chrome을 직접 기동한 뒤 45초 CDP 폴링, 실패 시 원인 출력
- 포스터 v5 자리표시자 검사: `{{LINK_n}}`과 `{{COUPANG_LINK_n}}` 모두 차단

CI 재실행 메모(2026-12-26): Draft 전환 후 Supabase 마이그레이션 replay/lint와 Workers Builds를 다시 확인합니다.

## 실행기 자동 기록 (생산자 연결)

대시보드가 0으로 남지 않도록 각 실행기가 완료/실패 시 직접 기록합니다.
기록 실패는 발행을 막지 않고 로그만 남깁니다.

| 실행기 | 성공 상태 | 실패 |
|---|---|---|
| YouTube 호스티드 워커·로컬 승인 업로드 | `uploaded_private` (비공개, URL 필수) | `failed` |
| TikTok 인박스 전달 | `inbox_delivered` (공개 아님) | `failed` |
| TikTok 상태 조회 | 공개 확인 시 `published`+URL, 인박스면 `inbox_delivered` | `failed` |
| Instagram Reels | `published`+permalink | `failed` |

- `published`/`uploaded_private`는 URL 없이는 서버·DB·RPC 모두 거부합니다.
- 채널은 6개 화이트리스트만 허용합니다.
- 결과 불확실(업로드됐을 수 있음)은 `failed` + `error: outcome_unknown: ...`로 남겨 운영자가 대조합니다.
- 쿠팡: `done` 링크가 기록 `coupang_links`로 자동 전파되고, 설명문의
  `{{LINK_n}}`/`{{COUPANG_LINK_n}}`은 발급 링크로 치환됩니다. 미해결 자리표시자가
  남으면 발행을 차단합니다(동의로 고정된 TikTok/Instagram 문구는 치환 대신 차단·재검토).
