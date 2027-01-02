# NEXUS 작업 인수인계 — API 키 다시 보기·복사 (2027-01-02 KST)

작성자: 미성 (Justin 보조) · 대상 저장소: `justinhblee-prog/nexus_ai`
브랜치: `feat/nexus-api-key-reveal-20270102` · 기준 `main`: `5700ad3129` (PR #401 머지 직후)
상태: **Draft PR (머지 금지 — 사용자 승인 전)**

사용자 요청: **"이것을 넥서스에서 볼 수 있게 만들어"** — 설정 > 외부 워처·비서 API 키에서 만든 `nxk_...` 키를 다시 보고 복사할 수 있게.

---

## 1. 이번 PR에서 한 일

### 1-1. 백엔드 (`api_server.py`, `token_vault.py`)

- **`POST /api/hosted/workspaces/{ws}/api-keys/{id}/reveal`** (신규, owner/admin 전용)
  - 기존 `_require_workspace_api_key_admin`으로 워크스페이스 `owner`/`admin`만 허용(editor·viewer 403, 비멤버 404).
  - `status`/`role`과 무관하게 레포지토리 `workspace_api_keys` 행을 **워크스페이스 ID + 키 ID**로 한정 조회.
  - 폐기(`revoked_at`)된 키 → 409, 암호화 사본이 없는 이전 키 → 409(재발급 안내), 없는 키 → 404, 잘못된 ID → 422.
  - 복호화 실패(변조·키버전 불일치·prefix 불일치) → 409, 서버 암호화 키 미설정 → 503으로 **fail-closed**.
  - 응답은 `JSONResponse`에 `Cache-Control: no-store`, `Pragma: no-cache`, `Vary: Authorization` 헤더. 평문 키는 응답의 `key` 필드에만 있고 로그에 남기지 않는다.
  - `X-Api-Key`(워처) 인증으로는 이 경로에 접근 불가(기존 미들웨어 경로 허용 목록 밖 → 401).
- **키 발급(`POST .../api-keys`)**
  - 기존 SHA-256 `key_hash` + `key_prefix` 인증 흐름은 **그대로**. 발급 시 `token_vault.encrypt_workspace_api_key()`로 AES-256-GCM 암호문(`encrypted_key`)과 키 버전(`encrypted_key_version`)을 함께 저장.
  - 암호화 키는 서버 환경변수 `NEXUS_TOKEN_ENCRYPTION_KEY`(또는 `NEXUS_TOKEN_ENCRYPTION_KEYS_JSON` 키링)만 사용 — **DB·코드·브라우저에 평문 저장 없음**.
  - AAD를 `nexus:workspace_api_key:reveal:<version>`로 분리해 refresh token 암호문과 서로 재사용 불가.
  - **마이그레이션 미적용·암호화 키 미설정 환경에서도 발급이 깨지지 않음**: 컬럼 없음(42703/PGRST204)이면 암호문 없이 기존과 동일하게 해시만 저장하고 키를 한 번 보여줌(이후 `can_reveal=false`).
- **목록(`GET .../api-keys`)**
  - 각 항목에 `can_reveal`(활성 + 암호문 있음) 추가. `encrypted_key`/`encrypted_key_version`/`key_hash`는 응답에서 제거.
  - 마이그레이션 미적용 시 기존 컬럼만으로 폴백 조회(모두 `can_reveal=false`).

### 1-2. DB 마이그레이션 (신규 1개, **운영 미적용**)

`supabase/migrations/20270102200000_nexus_workspace_api_key_reveal.sql`

- `workspace_api_keys`에 `encrypted_key text`, `encrypted_key_version text` **nullable 컬럼 추가**(`ADD COLUMN IF NOT EXISTS`).
- CHECK: 둘 다 NULL이거나, 둘 다 존재(암호문은 `^[0-9a-f]+$` + `length() BETWEEN 58 AND 8192`, 버전 `[A-Za-z0-9_-]{1,32}`). PostgreSQL 정규식 반복 상한이 255라 `{58,8192}`는 평가 시 2201B 오류가 나므로 길이 범위는 `length()`로 검사한다.
- `authenticated` 역할에 두 컬럼의 `SELECT`/`INSERT`만 추가 부여. 기존 RLS 정책(owner/admin 행 제한)과 기존 컬럼 GRANT는 변경 없음. `key_hash`는 계속 insert-only.
- 기존 컬럼·정책·RPC 삭제/변경 없음 → 코드 배포 전후 어느 순서로 적용해도 안전.

### 1-3. UI (`frontend/nexus-api-keys.js`, `frontend/nexus-production-board.css`)

- 활성 키 행에 **`보기` / `복사` / `숨기기`** 버튼.
  - `보기` → reveal 호출 → 행 아래에 원문 표시, 버튼이 `숨기기`로 바뀜. `숨기기` → 화면과 메모리에서 즉시 제거.
  - `복사` → 표시 중이면 그 값, 아니면 reveal 후 클립보드 복사(원문은 화면에 남기지 않음).
  - 원문은 페이지 메모리에만 존재하며 `localStorage`/`sessionStorage` 미사용, 목록 새로고침 시 초기화.
- 암호문 사본이 없는 기존 키는 버튼 대신 **`이전 발급 키 (재발급 시 다시 보기 가능)`** 문구 표시(작동·폐기는 그대로).
- 폐기된 키는 기존처럼 접힌 영역에만 표시되고 보기/복사 버튼 없음.
- 안내 문구를 실제 동작에 맞게 수정(생성 시 1회 표시 → 소유자·관리자는 다시 보기·복사 가능, 이전 키는 재발급 필요).

### 1-4. 테스트 / CI

- `tests/test_workspace_api_key_reveal.py` (신규): 발급 시 암호문 저장·복호화 라운드트립, 해시 인증 유지, 마이그레이션/암호화 키 미설정 폴백, owner/admin 성공+no-store 헤더, editor/viewer 403·비멤버 404, 폐기 409, 이전 키 409, 변조·prefix 불일치 409, 404/422, 마이그레이션 미적용 503, 워처 키 차단, 목록 `can_reveal`, 마이그레이션 계약(SQL), UI 계약.
- `tests/test_token_vault.py`: API 키 암호화 라운드트립·도메인(AAD) 분리·변조·키 회전 후 복호화 테스트 추가.
- `tests/test_api_keys_ui.js`: `_row` 보기/복사/숨기기·이전 키 문구·폐기 키, `_wire` 클릭 흐름(보기→표시→복사→숨기기) 검증으로 확장.
- `.github/workflows/shorts-runtime-checks.yml`(PR→main에서 실행): Node 22 설정 + `node --check frontend/nexus-api-keys.js` + `node tests/test_api_keys_ui.js` 단계 추가(기존에는 이 UI 테스트가 CI에서 실행되지 않았음).
- `scripts/check-development-governance.py`: `feat/nexus-api-key-reveal-20270102`를 `commissioned_main_head`에 추가(Draft PR 유지).

---

## 2. 유지 / 변경 / 한계

- **유지**: `X-Api-Key` 해시 인증·RPC(`resolve_workspace_api_key_context` 등)·발급 1회 표시·폐기 흐름·권한 검사(owner/admin)·기존 `workspace_api_keys` 컬럼/GRANT/RLS.
- **변경**: 발급 시 암호문 사본 저장(가능한 경우), 목록 응답에 `can_reveal`, reveal 엔드포인트 신설, 키 카드 UI 보기/복사/숨기기, 이전 키 문구, CI UI 테스트 단계.
- **한계**:
  1. 이 PR 이전에 발급된 키는 SHA-256 해시만 있어 **원문 복구 불가** → `이전 발급 키 (재발급 시 다시 보기 가능)`으로 표시, 폐기 후 재발급해야 보기·복사 가능.
  2. 마이그레이션은 저장소에만 있고 **운영 DB 미적용**(별도 승인 필요). 운영에 적용하기 전까지는 새로 만든 키도 해시만 저장되어 보기·복사가 불가하고, reveal 호출 시 503(마이그레이션 미적용)을 반환.
  3. 서버에 `NEXUS_TOKEN_ENCRYPTION_KEY`(또는 키링)가 없으면 발급은 되지만 보기·복사는 503(설정 미비) — OAuth 토큰 암호화와 같은 키를 쓰므로 운영에서는 이미 설정되어 있어야 함.
  4. reveal은 세션의 owner/admin 권한만 확인(비밀번호 재입력 등 2차 인증은 없음). 필요하면 후속으로 추가.
  5. DB에 저장된 암호문은 owner/admin이 PostgREST로 직접 읽을 수 있는 컬럼 GRANT가 있으나, 복호화 키는 서버 환경변수에만 있어 암호문만으로 원문 복구는 불가.

---

## 3. 검증 결과 (로컬)

- `python -m unittest discover -s tests`: **2,338 tests OK (skipped 2)**
- `python -m unittest tests.test_token_vault tests.test_workspace_api_key_reveal tests.test_coupang_links_api tests.test_watcher_publish_api_keys`: 50 tests OK
- `node --check frontend/nexus-api-keys.js`: OK
- `node --experimental-default-type=module tests/test_api_keys_ui.js` (Node 20 로컬, CI는 Node 22): `api keys ui tests passed`
- `python -m compileall -q api_server.py token_vault.py`: OK

---

## 4. 다음 단계 (승인 후)

1. PR 리뷰·CI 통과 확인 → Draft 해제/머지(사용자 승인 후).
2. 운영 Supabase에 `20270102200000_nexus_workspace_api_key_reveal.sql` 적용(별도 승인). 적용 전까지 기존과 동일하게 동작하며 보기·복사만 비활성.
3. 배포 후: 설정 > 외부 워처·비서 API 키에서 새 키 생성 → `보기`/`복사`/`숨기기` 동작 확인, 기존 키 문구(`이전 발급 키 ...`) 확인.
4. 기존 키를 다시 보고 싶으면 폐기 후 재발급 (기존 키 사용처의 `X-Api-Key` 교체 필요).
