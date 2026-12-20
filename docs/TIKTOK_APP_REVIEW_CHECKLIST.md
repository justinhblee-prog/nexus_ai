# TikTok 앱 심사 준비 체크리스트 (Login Kit + Content Posting API `video.upload`)

NEXUS의 TikTok 연동은 이미 구현돼 있습니다: Login Kit OAuth(`/api/hosted/tiktok/callback`), Creator Inbox 업로드(`video.upload`, `PULL_FROM_URL`), 상태 조회, 건별 동의·원장.
실제로 쓰려면 TikTok 개발자 포털에서 **앱 심사 승인**이 필요합니다. 아래는 사용자가 직접 해야 하는 일입니다.

## 1. 심사 전 준비물

- [ ] **공개 웹사이트**: 로그인 페이지나 랜딩만 있는 페이지는 거절됩니다. 서비스가 무엇을 하는지 설명하는 외부 공개 페이지가 필요합니다.
- [ ] **개인정보처리방침·이용약관**: 웹사이트에서 메뉴를 열지 않고 바로 보이는 위치에 활성 링크로 노출.
- [ ] **앱 이름·아이콘**: 웹사이트 이름과 일치, 다른 SNS 브랜드명(TikTok 등) 포함 금지, 유명 브랜드와 혼동되는 아이콘 금지.
- [ ] **앱 설명**: 앱이 무엇을 하고 TikTok 기능이 사용자에게 어떤 가치를 주는지 설명. "개인용/테스트 중" 앱은 승인되지 않으므로 다수 크리에이터용 콘텐츠 제작·관리 도구로 설명.
- [ ] **Redirect URI**: `https://<운영 도메인>/api/hosted/tiktok/callback` (Login Kit 웹 설정)
- [ ] **URL 소유 확인(URL prefix verification)**: Content Posting API → `PULL_FROM_URL`에 쓸 도메인/URL 접두사 등록.
      NEXUS는 Supabase 서명 URL을 쓰므로 `https://<프로젝트>.supabase.co/storage/v1/object/sign/nexus-shorts/` 접두사 확인이 필요합니다
      (도메인 소유 확인이 어렵다면 커스텀 도메인 프록시나 FILE_UPLOAD 방식으로 바꿔야 함 — 필요하면 요청하세요).
- [ ] **Scopes**: `user.info.basic`, `video.upload` 만 신청 (쓰지 않는 scope/제품은 제거해야 심사가 지연되지 않음). Direct Post(`video.publish`)는 신청하지 않음.

## 2. 시연 영상 (가장 중요)

- 1~5개, 각 50MB 이하.
- **처음 심사라면 샌드박스 환경**에서 촬영 (개발자 포털에서 Sandbox 생성 → 본인 TikTok 계정을 Target user로 추가).
- 영상에 보이는 도메인이 제출한 웹사이트 URL과 같아야 함.
- 끝까지 보여줄 흐름:
  1. NEXUS 로그인 → 설정 → `TikTok 계정 연결하기` → TikTok 권한 화면(`user.info.basic`, `video.upload`) → 연결 완료 표시
  2. 스튜디오에서 영상 제작 → 검토·승인
  3. 게시 화면 → TikTok Creator Inbox → 미리보기·제목/설명 수정 → 동의 체크 → 전달
  4. TikTok 앱 받은편지함(알림)에 영상이 도착하고 사용자가 TikTok 앱에서 직접 게시를 마치는 장면
  5. NEXUS에서 상태 새로고침 → 상태 표시
- 신청한 모든 제품·scope가 영상에 나와야 합니다.

## 3. Vercel 환경변수 (승인 후)

| 변수 | 값 |
| --- | --- |
| `NEXUS_TIKTOK_CLIENT_KEY` / `NEXUS_TIKTOK_CLIENT_SECRET` | 개발자 포털의 Client key / secret |
| `NEXUS_TIKTOK_OAUTH_REDIRECT_URI` | `https://<운영 도메인>/api/hosted/tiktok/callback` |
| `NEXUS_TIKTOK_VERIFIED_MEDIA_URL_PREFIX` | `<NEXUS_SUPABASE_URL>/storage/v1/object/sign/nexus-shorts/` (정확히 일치해야 함) |
| `NEXUS_TIKTOK_INBOX_UPLOAD_ENABLED` | 승인 후 `true` |

## 4. 알아둘 점

- 미심사(unaudited) 클라이언트로 올린 콘텐츠는 비공개로만 게시되는 등 제한이 있습니다. 심사 통과 후 제한이 풀립니다.
- 승인 후 기존에 연결한 계정은 `video.upload` 권한을 받기 위해 한 번 다시 연결해야 할 수 있습니다.
- 참고: https://developers.tiktok.com/doc/app-review-guidelines , https://developers.tiktok.com/doc/content-posting-api-get-started-upload-content
