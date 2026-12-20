# Instagram 릴스 게시 설정 가이드 (Instagram API with Instagram Login)

NEXUS는 **최종 승인된 Instagram 파생본**만, 워크스페이스 소유자·관리자의 **건별 동의**(콘텐츠 확인 + "즉시 공개됨" 확인) 후 게시합니다.
Instagram API는 비공개/임시저장 게시를 지원하지 않으므로 게시 = 즉시 공개입니다. 게시 결과가 불확실하면 자동 재시도하지 않고 `outcome_unknown`으로 격리합니다.

## 흐름

1. 설정 → `Instagram 계정 연결하기` → Instagram 로그인(Business Login) → `/api/hosted/instagram/callback`
   - 단기 토큰 → 장기 토큰(약 60일) 교환 후 `token_vault`로 암호화 저장(provider=`instagram`). 남은 기간이 50일 미만이면 사용 시 자동 갱신.
2. 스튜디오 → 검토·승인(사람의 최종 승인) → `shorts_job_platform_variants.status = approved` (platform `instagram`)
3. 게시 화면 → `Instagram 릴스 게시` 패널 → 미리보기(서명 URL) → 캡션·해시태그 확인 → 두 개 체크 → `동의하고 Instagram에 게시`
   - `POST .../instagram/variants/{id}/publish`: 원장 예약(멱등 키) → 릴스 컨테이너 생성(아직 비공개)
   - `POST .../instagram/deliveries/{id}/advance`: 컨테이너 `FINISHED` 확인 → 원자적 `publishing` 전환 후 `media_publish` 1회 → 퍼머링크 기록
   - 화면이 30초 간격으로 최대 10회 자동 확인합니다. 창을 닫았다면 게시 내역의 `게시 마무리`를 누르면 됩니다(컨테이너는 24시간 후 만료).

## 사용자가 직접 해야 하는 일

1. **Instagram 계정을 프로페셔널(비즈니스 또는 크리에이터) 계정으로 전환** (Instagram 앱 → 설정 → 계정 유형). Facebook 페이지 연결은 필요 없습니다.
2. **Meta 개발자 앱 만들기**: https://developers.facebook.com/apps → 앱 만들기 → 사용 사례 "Instagram에서 메시지 및 콘텐츠 관리" → *Instagram API with Instagram Login* 추가.
3. 앱 대시보드 → Instagram → *API setup with Instagram login* → **Business login settings**
   - OAuth 리디렉션 URI: `https://<운영 도메인>/api/hosted/instagram/callback`
   - Instagram app ID / app secret 확인 (Facebook 앱 ID가 아니라 **Instagram app ID**).
4. **권한**: `instagram_business_basic`, `instagram_business_content_publish`.
   - 본인 계정만 쓸 경우(개발 모드): 앱 역할 → Instagram 테스터에 본인 계정을 추가하고, Instagram 앱(설정 → 앱 및 웹사이트 → 테스터 초대)에서 수락하면 **앱 심사 없이** 게시할 수 있습니다.
   - 다른 사람 계정까지 연결하려면 두 권한의 Advanced Access 앱 심사(개인정보처리방침 URL, 데이터 삭제 안내, 시연 영상)가 필요합니다.
5. **Vercel 환경변수** (Production): 값은 채팅에 붙여넣지 말고 Vercel 대시보드에 직접 입력하세요.

| 변수 | 값 |
| --- | --- |
| `NEXUS_INSTAGRAM_APP_ID` | Instagram app ID (숫자) |
| `NEXUS_INSTAGRAM_APP_SECRET` | Instagram app secret |
| `NEXUS_INSTAGRAM_OAUTH_REDIRECT_URI` | `https://<운영 도메인>/api/hosted/instagram/callback` |
| `NEXUS_INSTAGRAM_PUBLISH_ENABLED` | 처음엔 `false`(연결만 확인) → 준비되면 `true` |
| `NEXUS_INSTAGRAM_GRAPH_VERSION` | 선택, 기본 `v25.0` |
| `NEXUS_HOSTED_APP_URL` | 기존 값 재사용 |

6. **Supabase 마이그레이션 적용**: `supabase/migrations/20261220120000_nexus_instagram_reels_publish.sql` (라이브 DB 적용은 별도 승인 후).

## 제한·안전장치

- 원장(`private.instagram_reels_deliveries`): service_role 전용 RPC, 승인된 변형+승인된 작업+연결된 publish 권한 계정+소유자/관리자 동의만 예약 가능.
- 같은 변형은 게시 중/게시 완료/결과 불확실 상태가 있으면 다시 게시 불가(유니크 인덱스).
- NEXUS 자체 예산: 계정당 1분 3건, 24시간 25건. Instagram 자체 한도(24시간 롤링, `content_publishing_limit`)도 게시 전 확인.
- 영상은 Supabase 서명 URL(15분)로 Instagram이 직접 내려받습니다. 릴스 사양: MP4/MOV, H.264, 9:16 권장, 3초~15분.
- 연결 해제 시 저장된 토큰을 삭제합니다. Instagram 쪽 앱 권한은 Instagram 앱 → 설정 → 앱 및 웹사이트에서 제거할 수 있습니다.
