# AI Studio 결과 회수 (이미지 전용)

## 현재 상태 (2026-12-26 점검 기준)

- AI Studio 연동은 **이미지 시착 PNG 전용**이다. 생성 요청은
  `POST /v1/generation-jobs` (`output_format: "png"`) 한 가지뿐이다.
- **동영상 생성 제공자는 없다.** 저장소 전체에서 Veo·Runway·Kling·Pika·Sora
  클라이언트 코드가 확인되지 않았다 (테마 이름 `runwayml`만 존재). 동영상
  생성이 필요하면 제공자 선정·키·비용 승인이 먼저 필요하며, 이 문서는 없는
  기능을 있는 것처럼 기술하지 않는다.

## 이번 변경으로 연결된 흐름

1. 생성 요청 후 `pollGenerationJob`이 작업 상태를 폴링한다
   (`GET /v1/generation-jobs/{job_id}?workspace_id=`, 404면 작업 목록
   `GET /v1/generation-jobs?workspace_id=&limit=50`에서 해당 작업을 찾음).
   성공/실패/시간초과를 구분하며, 시간초과를 성공으로 보고하지 않는다.
2. 완료된 작업에서 결과 자산 참조를 추출한다
   (`result_asset_id`·`output_asset_id`·`assets[]`·`output_url` 등).
3. `downloadAsset`이 PNG/JPEG 바이트를 회수한다. 서버가 준 `download_url`이
   https(또는 로컬 http)면 그 주소를, 아니면
   `GET /v1/assets/{asset_id}/download?workspace_id=`를 사용한다.
   토큰은 설정된 AI Studio 오리진에만 보낸다. 빈 파일·비이미지·50MB 초과는
   거부한다 (스튜디오 자산 업로드 상한과 동일).
4. 렌더 큐 연결: 편집 가능한 Studio 작업이 열려 있으면 회수한 이미지를
   기존 `POST /api/hosted/workspaces/{id}/jobs/{job_id}/studio-assets`로
   그 작업의 미디어 보관함에 저장한다. 타임라인에 삽입하면 승인 후 렌더
   큐가 렌더링한다. 열린 작업이 없거나 잠겨 있으면 브라우저 다운로드로
   저장하고 그 사실을 화면에 표시한다. 자산 카드의 "회수·저장" 버튼으로
   기존 자산도 같은 경로로 회수할 수 있다.

## 연결 판정·보안 수정

- `/health`가 HTTP 200이어도 본문이 `ok: false`면 연결됨으로 판정하지 않는다.
- 액세스 토큰은 https 서버(로컬 개발 서버만 http 허용)에만 저장·전송한다.
  모델/착장 이미지 URL도 같은 규칙을 적용한다.
- 토큰은 여전히 `sessionStorage`에만 보관한다 (localStorage 금지 유지).
  잔여 위험: 같은 오리진에서 XSS가 발생하면 세션 토큰을 읽을 수 있다.
  근본 해결은 서버 측 프록시/쿠키 세션이며 이번 범위 밖이다.

## 실측 불가 범위 (미검증)

- AI Studio 액세스 토큰이 없어 라이브 서버
  (`https://ai-studio-api-qokk.onrender.com`)에 실제 생성·폴링·다운로드를
  실행하지 못했다. 검증은 목 fetch 기반 계약 테스트
  (`tests/test_ai_studio_bridge.js`)까지다.
- 작업 상세/자산 다운로드 엔드포인트 경로와 완료 작업의 자산 필드명은
  기존 코드가 문서화한 API 형태에서 추론한 계약이다. 실제 서버가 다른
  경로/필드를 쓰면 폴링은 목록 폴백으로, 자산 추출은 여러 필드명으로
  흡수하지만, 토큰을 받은 뒤 실측으로 확정해야 한다.
