# 제작 의뢰 데이터 모델 정합성 설계 (2026-12-28)

상태: **설계 + 마이그레이션 초안(운영 미적용)**. 운영 DB 적용은 별도 승인 필요.
파일: `supabase/migrations/20261228130000_nexus_production_requests.sql`

## 1. 문제 (운영 DB를 읽기 전용으로 조사한 사실)

| 저장소 | 테이블 | 의뢰와의 연결 키 |
|---|---|---|
| 저장 주제 | `shorts_topic_queue` (topic_id, topic, normalized_topic…) | 없음 |
| 영상 작업 | `shorts_jobs` (job_id, topic, stage, approval_status…) | 없음 (텍스트 `topic`만) |
| 블로그 초안 | `naver_blog_drafts` (draft_id, post_id, title, status…) | 없음 |
| 트렌드 승인 | `workspace_trend_approvals` (topic, status…) | 없음 |
| 제작 승인 | `workspace_production_approvals` (job_id) | job만 |

- 주제·영상·블로그·트렌드 승인이 **제목 문자열**로만 이어진다. 화면(제작 의뢰 보드, 검토·승인, 게시)이 각자 브라우저에서 제목으로 다시 합치고, 상태 어휘도 다르다(`stage`, `approval_status`, 블로그 `status`, 트렌드 `status`).
- 그래서 같은 사실이 화면마다 다르게 보였다. 예: 반려된 영상(stage=cancelled)이 검토·승인에서는 0건인데 보드에서는 "수정 필요"로 계산됨(#329에서 화면 쪽 임시 수정).
- "목록에서 빼기"는 브라우저 localStorage에만 저장된다. 기기·브라우저마다 다르다.
- 스튜디오에서 만든 작업은 `workspace_production_approvals`가 0행이라 제작 승인 단계를 지나가지 않는다(별도 이슈).
- 2026-12-28 조회 시점 행 수: 주제 16, 영상 13(취소 12), 블로그 3, 트렌드 승인 12.

## 2. 설계

`production_requests` 한 테이블이 "의뢰"를 대표한다. 기존 4개 테이블에 `request_id`(nullable FK)를 추가한다.

- `status` 하나의 어휘: `new / scripting / producing / editing / review / approved / published / rejected / archived`.
- 보드에서 숨기기 = 서버의 `status='archived'` (기기와 무관). 하드 삭제 권한은 주지 않는다(DELETE grant 없음).
- 같은 워크스페이스·종류·정규화 제목의 **활성** 의뢰는 1개만(부분 유니크 인덱스).
- RLS: 읽기=멤버(viewer 포함), 쓰기=owner/admin/editor. 기존 `private.has_workspace_role` 사용.
- **추가만 한다**: 기존 컬럼·행·정책·함수는 변경/삭제하지 않는다. 코드가 `request_id`를 읽기 시작하기 전까지 앱 동작은 그대로다.
- 승인 정책 불변: 자동 게시 차단(`allow_auto_publish=false`), 유튜브 private 고정, 최종 승인은 사람.

## 3. 적용 단계 (승인 후)

1. 프리플라이트: 아래 카운트 기록.
2. 마이그레이션 적용(타임스탬프 순서, 승인된 Supabase 워크플로, 앱 런타임에서 실행 금지).
3. 포스트플라이트 단언(아래).
4. 코드 전환 PR(별도): 새 의뢰·작업 생성 시 `request_id` 기록, 보드는 `production_requests`를 읽기, 숨기기는 archive.
5. 안정화 후 localStorage 제외 목록 제거.

### 프리플라이트

```sql
select (select count(*) from shorts_topic_queue) topics,
       (select count(*) from shorts_jobs) jobs,
       (select count(*) from naver_blog_drafts) blogs,
       (select count(*) from workspace_trend_approvals) trend_approvals;
```

### 포스트플라이트 단언

```sql
-- 1) 기존 행 수 불변
-- 2) 고아 링크 없음
select count(*) from shorts_jobs j where j.request_id is not null
  and not exists (select 1 from production_requests r where r.request_id = j.request_id);   -- 0
-- 3) 활성 중복 없음
select workspace_id, kind, normalized_title, count(*) from production_requests
 where status <> 'archived' group by 1,2,3 having count(*) > 1;                              -- 0행
-- 4) RLS 켜짐, DELETE 권한 없음
select relrowsecurity from pg_class where oid = 'public.production_requests'::regclass;      -- true
```

### 복구 계획 (추가만 했으므로 역순 제거)

```sql
ALTER TABLE public.shorts_topic_queue DROP COLUMN IF EXISTS request_id;
ALTER TABLE public.shorts_jobs DROP COLUMN IF EXISTS request_id;
ALTER TABLE public.naver_blog_drafts DROP COLUMN IF EXISTS request_id;
ALTER TABLE public.workspace_trend_approvals DROP COLUMN IF EXISTS request_id;
DROP TABLE IF EXISTS public.production_requests;
```

기존 테이블의 데이터는 건드리지 않으므로 복구 시 유실이 없다.

## 4. 알려진 한계

- 백필은 정규화 제목(소문자·trim) 일치 기준이라 제목이 다른 같은 주제는 별도 의뢰가 된다. 새 데이터는 `request_id`로 연결되므로 이후 문제가 줄어든다.
- 같은 제목의 반려 영상과 신규 주제가 있으면 백필된 의뢰 하나의 상태가 근사값이다(코드 전환 시 연결된 작업에서 다시 계산).
- 블로그 초안(`naver_blog_drafts`)은 제목 기준 백필을 하지 않는다(`post_id`·채널별 초안이라 1:N 매핑을 코드 전환 때 결정).
